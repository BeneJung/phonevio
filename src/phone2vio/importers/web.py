"""Importer for sessions recorded in the phone's browser (`phone2vio receive`, /record page).

Folder layout written by the receiver:
    frames/000000.jpg ...   one JPEG per captured frame
    frames.csv              index,t_ms            (browser performance clock)
    imu.csv                 t_ms,ax,ay,az,alpha,beta,gamma   (devicemotion, as delivered)
    orientation.csv         t_ms,alpha,beta,gamma (deviceorientation, sparse; optional)
    meta.json               user agent, sizes, counts
    video.mkv               the JPEGs wrapped into one file (built on first import)

Browsers give no intrinsics, no exposure and no raw sensor clock. Camera and motion events
are both stamped on the page's performance clock, but with unknown latency, so the time
offset must come from self-calibration.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np

from ..recording import Recording

G0 = 9.80665


def looks_like_web(root: Path) -> bool:
    return all((root / n).is_file() for n in ("meta.json", "frames.csv", "imu.csv")) and (
        (root / "frames").is_dir() or (root / "video.mkv").is_file())


def build_video(root: Path, fps: float) -> Path:
    """Wrap frames/*.jpg into video.mkv so the rest of the pipeline sees an ordinary video."""
    out = root / "video.mkv"
    if out.is_file() and out.stat().st_size > 0:
        return out
    files = sorted((root / "frames").glob("*.jpg"))
    if not files:
        raise ValueError(f"{root / 'frames'} contains no frames; the recording is empty.")
    if shutil.which("ffmpeg"):
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-framerate", f"{fps:.3f}", "-start_number",
               "0", "-i", str(root / "frames" / "%06d.jpg"), "-c", "copy", str(out)]
        if subprocess.run(cmd, capture_output=True).returncode == 0 and out.is_file():
            return out
    first = cv2.imread(str(files[0]))
    h, w = first.shape[:2]
    vw = cv2.VideoWriter(str(out.with_suffix(".avi")), cv2.VideoWriter_fourcc(*"MJPG"), fps,
                         (w, h))
    for f in files:
        img = cv2.imread(str(f))
        if img is None or img.shape[:2] != (h, w):
            vw.release()
            raise ValueError(f"{f} is unreadable or has a different size than the first frame.")
        vw.write(img)
    vw.release()
    out.with_suffix(".avi").rename(out)
    return out


def _up_in_device(beta_deg: np.ndarray, gamma_deg: np.ndarray) -> np.ndarray:
    """World 'up' in device coordinates from deviceorientation angles (W3C: Z-X'-Y'')."""
    b, g = np.radians(beta_deg), np.radians(gamma_deg)
    return np.stack([-np.cos(b) * np.sin(g), np.sin(b), np.cos(b) * np.cos(g)], axis=1)


def load_web(root: Path) -> Recording:
    root = Path(root)
    meta = json.loads((root / "meta.json").read_text())
    fr = np.atleast_2d(np.loadtxt(root / "frames.csv", delimiter=",", skiprows=1))
    imu = np.atleast_2d(np.loadtxt(root / "imu.csv", delimiter=",", skiprows=1))
    if fr.size == 0 or fr.shape[0] < 2:
        raise ValueError("The browser recording contains fewer than two frames.")
    if imu.size == 0 or imu.shape[0] < 2:
        raise ValueError(
            "The browser recording contains no motion sensor data. On iPhone allow 'Motion & "
            "Orientation Access' when the page asks; on Android use Chrome.")
    warnings: list[str] = []
    notes = [f"browser recording ({meta.get('userAgent', 'unknown browser')[:80]})",
             f"frame time source: {meta.get('timeSource', 'unknown')}"]

    frame_t = fr[:, 1]
    fps = (len(frame_t) - 1) / max((frame_t[-1] - frame_t[0]) * 1e-3, 1e-3)
    video = build_video(root, fps)

    order = np.argsort(imu[:, 0], kind="stable")
    imu = imu[order]
    keep = np.r_[True, np.diff(imu[:, 0]) > 0]
    if (~keep).sum() > 0.02 * len(keep):
        warnings.append(f"{int((~keep).sum())} motion events share a timestamp with their "
                        "predecessor (coarse browser clock); they were dropped.")
    imu = imu[keep]
    accel = imu[:, 1:4].copy()
    # devicemotion: rotationRate.alpha is about z, beta about x, gamma about y, in deg/s.
    gyro = np.radians(np.stack([imu[:, 5], imu[:, 6], imu[:, 4]], axis=1))

    # Sign of accelerationIncludingGravity differs between platforms (Android/Chrome reports
    # specific force, +g when lying face up; iOS/Safari the opposite). Decide from the
    # orientation events when there are any, otherwise from the user agent.
    ori_file = root / "orientation.csv"
    ori = (np.atleast_2d(np.loadtxt(ori_file, delimiter=",", skiprows=1))
           if ori_file.is_file() and ori_file.stat().st_size > 40 else np.zeros((0, 4)))
    if ori.shape[0] >= 3 and ori.shape[1] == 4:
        up = _up_in_device(ori[:, 2], ori[:, 3])
        a_at = np.stack([np.interp(ori[:, 0], imu[:, 0], accel[:, k]) for k in range(3)], axis=1)
        agree = float(np.mean(np.sum(up * a_at, axis=1))) / G0
        if agree < 0:
            accel = -accel
        notes.append(f"accelerometer sign from orientation events (agreement {agree:+.2f}; "
                     f"{'flipped' if agree < 0 else 'kept'})")
        if abs(agree) < 0.5:
            warnings.append("Accelerometer and orientation sensor disagree about the direction "
                            "of gravity; the accelerometer sign may be wrong.")
    else:
        ios = any(k in meta.get("userAgent", "") for k in ("iPhone", "iPad", "Macintosh"))
        if ios:
            accel = -accel
        notes.append(f"accelerometer sign from the user agent ({'iOS: flipped' if ios else 'kept'})")

    if meta.get("frames") is not None and int(meta["frames"]) != len(frame_t):
        warnings.append(f"The phone captured {meta['frames']} frames but {len(frame_t)} arrived; "
                        "the upload lost data.")
    if meta.get("dropped"):
        notes.append(f"{meta['dropped']} frames skipped on the phone (JPEG encoder too slow)")

    to_ns = lambda ms: np.round(ms * 1e6).astype(np.int64)
    return Recording(
        source="web", root=root, video=video, frame_t_ns=to_ns(frame_t),
        imu_t_ns=to_ns(imu[:, 0]), gyro=gyro, accel=accel, notes=notes,
        import_warnings=warnings,
    )
