"""Write a recording as a EuRoC/ASL dataset folder (mav0/cam0, mav0/imu0).

Because the common open VIO systems model neither a camera-IMU time offset nor rolling
shutter, both are handled here: image timestamps are shifted onto the IMU clock, and with
rs_correction every image is warped to a global shutter at its centre row (rolling_shutter.py).
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np

from ..calib import Calibration
from ..recording import Recording
from ..video import VideoInfo, iter_frames


def export_euroc(rec: Recording, info: VideoInfo, calib: Calibration, out: Path,
                 min_side: int = 480, max_fps: float = 30.0, progress=None,
                 rs_correction: bool = False) -> Calibration:
    """Returns the calibration that matches the exported (resized) images."""
    out = Path(out)
    cam_dir, imu_dir = out / "mav0" / "cam0" / "data", out / "mav0" / "imu0"
    cam_dir.mkdir(parents=True, exist_ok=True)
    imu_dir.mkdir(parents=True, exist_ok=True)
    for old in cam_dir.glob("*.png"):
        old.unlink()

    # IMU: strictly increasing timestamps only. With the pieces from before the recording.
    all_t = np.concatenate([p["imu_t_ns"] for p in rec.preroll] + [rec.imu_t_ns])
    all_g = np.concatenate([p["gyro"] for p in rec.preroll] + [rec.gyro])
    all_a = np.concatenate([p["accel"] for p in rec.preroll] + [rec.accel])
    order = np.argsort(all_t, kind="stable")
    t_imu, gyro, accel = all_t[order], all_g[order], all_a[order]
    keep = np.r_[True, np.diff(t_imu) > 0]
    t_imu, gyro, accel = t_imu[keep], gyro[keep], accel[keep]

    n = min(rec.n_frames, info.n_frames)
    t_cam = rec.frame_t_ns[:n] + int(round(calib.td_s * 1e9))
    fps = 1e9 / float(np.median(np.diff(t_cam)))
    stride = max(1, int(round(fps / max_fps)))
    # Frames need IMU data on both sides for preintegration.
    usable = (t_cam > t_imu[0] + 5_000_000) & (t_cam < t_imu[-1] - 5_000_000)
    usable &= np.r_[True, np.diff(t_cam) > 0]

    scale = min(1.0, min_side / min(info.width, info.height))
    cam = calib.camera.scaled(scale)
    corrector, shifts = None, []
    if rs_correction:
        if calib.readout_axis is None:
            raise ValueError("Rolling-shutter correction needs the readout direction, which "
                             "neither the metadata nor the self-calibration provided.")
        from ..rolling_shutter import RollingShutterCorrector
        k = calib.distortion
        corrector = RollingShutterCorrector(
            cam, calib.readout_s, calib.readout_axis, (t_imu - t_imu[0]) * 1e-9, gyro,
            np.array(calib.R_imu_cam), np.array(calib.gyro_bias), k1=k[0], k2=k[1])
    stamps: list[int] = []

    def write(img, ts: int) -> bool:
        if img.shape[1] != cam.width or img.shape[0] != cam.height:
            img = cv2.resize(img, (cam.width, cam.height), interpolation=cv2.INTER_AREA)
        if corrector is not None:
            t_c = (ts - t_imu[0]) * 1e-9
            if not corrector.covered(t_c):
                return False
            if len(stamps) % 30 == 0:
                shifts.append(corrector.max_shift_px(t_c))
            img = corrector.correct(img, t_c)
        cv2.imwrite(str(cam_dir / f"{ts}.png"), img, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        stamps.append(ts)
        return True

    # The pieces from before the recording first, chosen by time (their frames are not
    # evenly spaced where the phone dropped some), none closer than that to the recording.
    td_ns = int(round(calib.td_s * 1e9))
    spacing = int(0.8e9 / max_fps)
    first_rec = t_cam[np.argmax(usable)] if usable.any() else t_cam[0]
    last = None
    for piece in rec.preroll:
        pt = piece["frame_t_ns"] + td_ns
        for idx, img in iter_frames(piece["video"], stop=len(pt)):
            ts = int(pt[idx])
            if (last is not None and ts - last < spacing) or ts > first_rec - spacing:
                continue
            if not (t_imu[0] + 5_000_000 < ts < t_imu[-1] - 5_000_000):
                continue
            if write(img, ts):
                last = ts
    n_preroll = len(stamps)

    for idx, img in iter_frames(rec.video, stride=stride, stop=n):
        if progress is not None:
            progress(idx, n)
        if not usable[idx]:
            continue
        write(img, int(t_cam[idx]))
    if len(stamps) - n_preroll < 30:
        raise RuntimeError(f"Only {len(stamps)} frames could be exported (no IMU coverage?).")

    with open(out / "mav0" / "cam0" / "data.csv", "w") as fh:
        fh.write("#timestamp [ns],filename\n")
        fh.writelines(f"{ts},{ts}.png\n" for ts in stamps)
    with open(imu_dir / "data.csv", "w") as fh:
        fh.write("#timestamp [ns],w_RS_S_x [rad s^-1],w_RS_S_y [rad s^-1],w_RS_S_z [rad s^-1],"
                 "a_RS_S_x [m s^-2],a_RS_S_y [m s^-2],a_RS_S_z [m s^-2]\n")
        for ts, g, a in zip(t_imu, gyro, accel):
            fh.write(f"{ts},{g[0]:.9f},{g[1]:.9f},{g[2]:.9f},{a[0]:.9f},{a[1]:.9f},{a[2]:.9f}\n")
    (out / "timestamps.txt").write_text("".join(f"{ts}\n" for ts in stamps))

    if rec.ref_poses is not None:  # TUM format, on the same (IMU) clock as the images
        ref = rec.ref_poses[np.isfinite(rec.ref_poses).all(axis=1)]
        with open(out / "reference_tum.txt", "w") as fh:
            for row in ref:
                t = row[0] * 1e-9 + (calib.td_s if rec.ref_on_camera_clock else 0.0)
                fh.write(f"{t:.9f} " + " ".join(f"{v:.7f}" for v in row[1:]) + "\n")

    exported = replace(calib, camera=cam)
    exported.to_json(out / "calibration.json")
    (out / "export_info.json").write_text(json.dumps({
        "source": rec.source, "session": str(rec.root), "frames": len(stamps),
        "frame_stride": stride, "fps": fps / stride, "image_scale": scale,
        "preroll_frames": n_preroll,
        "recording_from_ns": int(stamps[n_preroll]),
        "td_applied_s": calib.td_s, "imu_samples": len(t_imu),
        "rs_corrected": corrector is not None,
        "rs_readout_s": calib.readout_s if corrector is not None else None,
        "rs_readout_axis": calib.readout_axis if corrector is not None else None,
        "rs_max_shift_px_median": float(np.median(shifts)) if shifts else None,
    }, indent=2))
    return exported
