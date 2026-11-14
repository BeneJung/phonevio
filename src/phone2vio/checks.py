"""Health checks on a recording: find what would make VIO fail before running it.

Every check returns Findings with a level, a plain-language message and, for problems, a hint
on what to do about it.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .recording import Recording
from .video import VideoInfo, iter_frames, probe

OK, INFO, WARN, ERROR = "ok", "info", "warn", "error"
GRAVITY = 9.81


@dataclass
class Finding:
    level: str
    code: str
    message: str
    hint: str = ""


def _rate_stats(t_ns: np.ndarray) -> tuple[float, float, int, int]:
    """Median rate [Hz], largest gap [s], number of gaps > 1.8x median, non-increasing steps."""
    dt = np.diff(t_ns).astype(np.float64) * 1e-9
    med = float(np.median(dt))
    return 1.0 / med, float(dt.max()), int((dt > 1.8 * med).sum()), int((dt <= 0).sum())


def check_video(rec: Recording, info: VideoInfo) -> list[Finding]:
    out: list[Finding] = []
    n_ts = rec.n_frames
    out.append(Finding(INFO, "video", f"{info.width}x{info.height} {info.codec}, "
                       f"{info.n_frames} frames, {info.fps:.2f} fps nominal"))
    if info.n_frames != n_ts:
        diff = info.n_frames - n_ts
        level = WARN if abs(diff) <= 2 else ERROR
        out.append(Finding(
            level, "frame_count",
            f"Video has {info.n_frames} frames but there are {n_ts} frame timestamps.",
            "Frames cannot be assigned timestamps reliably. On iOS make sure the video is the "
            "*unmodified original* from Photos and belongs to this session; re-encoded or "
            "trimmed copies drop frames." if level == ERROR else
            "Off by a frame or two at the end of the file; the extra entries are dropped.",
        ))
    else:
        out.append(Finding(OK, "frame_count", "Every video frame has a timestamp."))
    if info.rotation_tag:
        out.append(Finding(
            INFO, "rotation_tag",
            f"Video carries a {info.rotation_tag} deg rotation tag. Frames are processed in "
            "sensor orientation (tag ignored) so that intrinsics and extrinsics stay valid.",
        ))
    if info.height > info.width:
        out.append(Finding(
            WARN, "portrait_stream",
            "The encoded frames are taller than wide, so the app rotated the image itself.",
            "The nominal camera-IMU rotation assumes sensor (landscape) orientation. Run "
            "`phone2vio selfcalib` and use its rotation instead of the nominal one.",
        ))
    return out


def check_timestamps(rec: Recording) -> list[Finding]:
    out: list[Finding] = []
    if rec.n_frames < 30:
        return [Finding(ERROR, "too_few_frames", f"Only {rec.n_frames} frames.",
                        "Record at least 30 s.")]
    fps, gap, n_gaps, n_bad = _rate_stats(rec.frame_t_ns)
    if n_bad:
        out.append(Finding(ERROR, "cam_time_order",
                           f"{n_bad} camera timestamps are not strictly increasing.",
                           "The timestamp file is corrupt or belongs to another video."))
    drop_pct = 100.0 * n_gaps / rec.n_frames
    msg = f"Camera {fps:.1f} Hz over {rec.duration_s:.1f} s, largest gap {gap * 1e3:.0f} ms"
    if drop_pct > 2.0 or gap > 0.5:
        out.append(Finding(WARN, "cam_drops", msg + f", {n_gaps} dropped-frame gaps "
                           f"({drop_pct:.1f} %).",
                           "Close other apps, lower the resolution, and let the phone cool down."))
    else:
        out.append(Finding(OK, "cam_rate", msg + "."))
    if rec.duration_s < 20:
        out.append(Finding(WARN, "short", f"Recording is only {rec.duration_s:.0f} s long.",
                           "VIO needs a few seconds to initialise; aim for 30-120 s."))

    rate, gap, n_gaps, n_bad = _rate_stats(rec.imu_t_ns)
    if n_bad:
        out.append(Finding(ERROR, "imu_time_order",
                           f"{n_bad} IMU timestamps are not strictly increasing.",
                           "Duplicates are removed on export, but check the logger."))
    msg = f"IMU {rate:.0f} Hz, largest gap {gap * 1e3:.0f} ms"
    if rate < 90:
        out.append(Finding(WARN, "imu_rate", msg + ". That is low for VIO.",
                           "Most systems expect >= 100 Hz; 200 Hz is better."))
    elif gap > 0.05:
        out.append(Finding(WARN, "imu_gaps", msg + f" ({n_gaps} gaps).",
                           "IMU gaps break preintegration. Avoid backgrounding the app."))
    else:
        out.append(Finding(OK, "imu_rate", msg + "."))

    # Shared clock: the IMU stream must bracket the camera stream.
    c0, c1 = int(rec.frame_t_ns[0]), int(rec.frame_t_ns[-1])
    i0, i1 = int(rec.imu_t_ns[0]), int(rec.imu_t_ns[-1])
    overlap = (min(c1, i1) - max(c0, i0)) * 1e-9
    if overlap <= 0:
        out.append(Finding(
            ERROR, "clock_mismatch",
            f"Camera and IMU time ranges do not overlap (apart by {abs(overlap):.1f} s): "
            "the two streams are on different clocks.",
            "On Android this happens when the camera timestamp source is not REALTIME. "
            "`phone2vio selfcalib --search 0` cannot fix seconds-level offsets; align the "
            "streams with edge_epochs.txt or record with another phone.",
        ))
    else:
        lead, tail = (c0 - i0) * 1e-9, (i1 - c1) * 1e-9
        if overlap < 0.9 * rec.duration_s:
            out.append(Finding(WARN, "partial_overlap",
                               f"IMU covers only {overlap:.1f} s of the {rec.duration_s:.1f} s "
                               "video.", "Frames without IMU coverage are dropped on export."))
        else:
            out.append(Finding(OK, "clock", "Camera and IMU share a time range "
                               f"(IMU starts {lead * 1e3:+.0f} ms before the first frame, ends "
                               f"{tail * 1e3:+.0f} ms after the last)."))
    return out


def check_imu_values(rec: Recording) -> list[Finding]:
    out: list[Finding] = []
    if not (np.isfinite(rec.gyro).all() and np.isfinite(rec.accel).all()):
        out.append(Finding(ERROR, "imu_nan", "IMU data contains NaN/inf values."))
        return out
    g = float(np.median(np.linalg.norm(rec.accel, axis=1)))
    if abs(g - GRAVITY) < 0.6:
        out.append(Finding(OK, "accel_units", f"Accelerometer magnitude {g:.2f} m/s^2 "
                           "(includes gravity, metric units)."))
    elif abs(g - 1.0) < 0.15:
        out.append(Finding(ERROR, "accel_units", f"Accelerometer magnitude {g:.2f}: values are "
                           "in g, not m/s^2.", "Multiply by 9.81 (use --accel-scale 9.81)."))
    elif g < 1.5:
        out.append(Finding(ERROR, "accel_no_gravity", f"Accelerometer magnitude {g:.2f} m/s^2: "
                           "gravity has been removed (user acceleration).",
                           "VIO needs raw acceleration including gravity. Use a logger that "
                           "records raw accelerometer data."))
    else:
        out.append(Finding(WARN, "accel_units", f"Accelerometer magnitude {g:.2f} m/s^2 is not "
                           "close to 9.81.", "Check units and that the phone was hand-held."))

    gyro_rms = float(np.sqrt(np.mean(np.sum(rec.gyro**2, axis=1))))
    if gyro_rms > 6.0:
        out.append(Finding(WARN, "gyro_units", f"Gyro RMS {gyro_rms:.1f} rad/s is implausibly "
                           "high; values may be in deg/s."))
    # Excitation: visual-inertial initialisation needs rotation and acceleration changes.
    acc_dyn = float(np.std(np.linalg.norm(rec.accel, axis=1)))
    cov = np.cov((rec.gyro - rec.gyro.mean(0)).T)
    ev = np.sort(np.linalg.eigvalsh(cov))[::-1]
    axis2 = float(np.sqrt(max(ev[1], 0.0)))
    msg = (f"Motion: gyro RMS {gyro_rms:.2f} rad/s (second axis {axis2:.2f}), "
           f"acceleration variation {acc_dyn:.2f} m/s^2")
    if gyro_rms < 0.05 and acc_dyn < 0.15:
        out.append(Finding(ERROR, "no_motion", msg + ": the phone barely moved.",
                           "Walk around and move the phone; a tripod shot cannot be tracked."))
    elif acc_dyn < 0.3 or axis2 < 0.05:
        out.append(Finding(WARN, "low_excitation", msg + ": little excitation.",
                           "Start with 3-5 s of figure-eight motion (rotate about two axes and "
                           "move sideways) so scale and gravity become observable."))
    elif gyro_rms > 2.0:
        out.append(Finding(WARN, "fast_rotation", msg + ": very fast rotation.",
                           "Expect motion blur and rolling-shutter distortion; move more slowly."))
    else:
        out.append(Finding(OK, "excitation", msg + "."))
    return out


def check_camera_metadata(rec: Recording, info: VideoInfo) -> list[Finding]:
    out: list[Finding] = []
    if rec.fx is None:
        out.append(Finding(WARN, "no_intrinsics", "The app did not record camera intrinsics.",
                           "Calibrate with Kalibr (`phone2vio kalibr`) or supply --fx/--fy."))
    else:
        fx = rec.fx[np.isfinite(rec.fx)]
        spread = float((fx.max() - fx.min()) / np.median(fx)) if fx.size else 0.0
        msg = f"Focal length from metadata {np.median(fx):.1f} px"
        if spread > 0.004:
            out.append(Finding(
                WARN, "focus_not_locked",
                msg + f", varying by {spread * 100:.1f} % during the recording (autofocus).",
                "Tap the screen in MARS Logger before recording to lock focus and exposure. "
                "A changing focal length is not modelled by the VIO.",
            ))
        else:
            out.append(Finding(OK, "focus", msg + ", constant (focus locked)."))
        if rec.cx is None:
            out.append(Finding(INFO, "no_principal_point",
                               "No principal point in metadata; the image centre is used."))
    exp = rec.median_or_none("exposure_ns")
    if exp is not None:
        e = rec.exposure_ns[np.isfinite(rec.exposure_ns)]
        var = float((e.max() - e.min()) / max(np.median(e), 1.0))
        msg = f"Exposure {exp * 1e-6:.1f} ms"
        if exp > 15e6:
            out.append(Finding(WARN, "long_exposure", msg + ": long, expect motion blur.",
                               "Record in a brighter place or lock a shorter exposure."))
        elif var > 0.2:
            out.append(Finding(INFO, "exposure_varies", msg + " median, auto-exposure active "
                               f"(range {e.min() * 1e-6:.1f}-{e.max() * 1e-6:.1f} ms)."))
        else:
            out.append(Finding(OK, "exposure", msg + ", constant."))
    ro = rec.median_or_none("readout_ns")
    if ro is not None and ro > 0:
        out.append(Finding(INFO, "rolling_shutter", f"Rolling-shutter readout {ro * 1e-6:.1f} ms "
                           "per frame (reported by the camera)."))
    else:
        out.append(Finding(INFO, "rolling_shutter", "Rolling-shutter readout time not reported "
                           "by this platform; a default is assumed and can be estimated with "
                           "`phone2vio selfcalib`."))
    return out


def check_image_content(rec: Recording, info: VideoInfo, n_samples: int = 24) -> list[Finding]:
    """Decode a few frames spread over the video: brightness, sharpness, trackable texture."""
    stride = max(1, info.n_frames // n_samples)
    bright, sharp, feats = [], [], []
    for _, img in iter_frames(rec.video, stride=stride):
        scale = 480.0 / min(img.shape[:2])
        if scale < 1.0:
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        bright.append(float(img.mean()))
        sharp.append(float(cv2.Laplacian(img, cv2.CV_64F).var()))
        pts = cv2.goodFeaturesToTrack(img, 500, 0.01, 12)
        feats.append(0 if pts is None else len(pts))
    if not bright:
        return [Finding(ERROR, "decode", "Could not decode any video frame.",
                        "Install ffmpeg-enabled OpenCV or re-export the video as H.264.")]
    out: list[Finding] = []
    b, s, f = float(np.median(bright)), float(np.median(sharp)), float(np.median(feats))
    low_tex = float(np.mean(np.array(feats) < 80))
    msg = f"Image content: brightness {b:.0f}/255, sharpness {s:.0f}, ~{f:.0f} corners per frame"
    if b < 35:
        out.append(Finding(WARN, "dark", msg + ": too dark.", "Record in better light."))
    elif low_tex > 0.3:
        out.append(Finding(WARN, "low_texture", msg + f"; {low_tex * 100:.0f} % of sampled frames "
                           "have little texture.", "Avoid blank walls, floors and the sky."))
    elif s < 40:
        out.append(Finding(WARN, "blurry", msg + ": frames look blurred or out of focus.",
                           "Lock focus on the scene and move more slowly."))
    else:
        out.append(Finding(OK, "content", msg + "."))
    return out


def run_checks(rec: Recording, decode: bool = True) -> tuple[list[Finding], VideoInfo]:
    info = probe(rec.video)
    findings = [Finding(INFO, "source", f"{rec.source} session at {rec.root}")]
    findings += [Finding(INFO, "import", n) for n in rec.notes]
    findings += [Finding(WARN, "import", w) for w in rec.import_warnings]
    findings += check_video(rec, info)
    findings += check_timestamps(rec)
    findings += check_imu_values(rec)
    findings += check_camera_metadata(rec, info)
    if decode:
        findings += check_image_content(rec, info)
    return findings, info


def worst_level(findings: list[Finding]) -> str:
    for level in (ERROR, WARN):
        if any(f.level == level for f in findings):
            return level
    return OK
