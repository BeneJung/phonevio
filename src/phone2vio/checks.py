"""Health checks on a recording: find what would make VIO fail before running it.

Every check returns Findings with a level, a plain-language message and, for problems, a hint
on what to do about it. Image checks are grouped by the four assumptions visual odometry rests
on (VAMR L01, "Assumptions"): sufficient illumination, a dominantly static scene, enough
texture, and sufficient overlap between consecutive frames.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .recording import Recording
from .video import VideoInfo, iter_frames, probe

OK, INFO, WARN, ERROR = "ok", "info", "warn", "error"
GRAVITY = 9.81

# Which finding codes speak to which VO assumption (VAMR L01). Used for the summary line.
ASSUMPTIONS: dict[str, tuple[str, ...]] = {
    "illumination": ("brightness", "dark", "noisy", "long_exposure", "exposure",
                     "exposure_varies"),
    "static scene": ("static_scene",),
    "texture": ("texture", "low_texture", "texture_coverage", "blurry", "repetitive"),
    "overlap": ("overlap", "fast_rotation", "motion_px", "cam_drops", "cam_rate"),
}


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
                           "Start with a slow sideways move of 30-50 cm, then 3-5 s of "
                           "figure-eight motion (rotate about two axes), so scale and gravity "
                           "become observable."))
    elif gyro_rms > 2.0:
        out.append(Finding(WARN, "fast_rotation", msg + ": very fast rotation.",
                           "Expect motion blur and rolling-shutter distortion; move more slowly."))
    else:
        out.append(Finding(OK, "excitation", msg + "."))

    from .imu_noise import estimate_static
    st = estimate_static(rec)
    if st is None:
        out.append(Finding(INFO, "imu_static", "No segment of >= 2 s with the phone at rest, so "
                           "IMU noise stays at generic phone values.",
                           "Optional: put the phone down for 3 s before picking it up."))
    else:
        out.append(Finding(OK, "imu_static", f"Phone at rest for {st.duration_s:.1f} s (from "
                           f"{st.t0_s:.1f} s): gyro bias "
                           f"{np.round(st.gyro_bias, 4).tolist()} rad/s, white noise gyro "
                           f"{st.gyro_noise:.1e} rad/s/sqrt(Hz), accel {st.accel_noise:.1e} "
                           "m/s^2/sqrt(Hz)."))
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
        out += check_intrinsics(rec, info)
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


def check_intrinsics(rec: Recording, info: VideoInfo) -> list[Finding]:
    """Plausibility of the pinhole intrinsics (VAMR L02): square pixels (fx = fy), principal
    point near the image centre, and a field of view that a pinhole model can describe."""
    from .camera import intrinsics_from_metadata
    cam = intrinsics_from_metadata(rec, info)
    out: list[Finding] = []
    problems = []
    if abs(cam.fx - cam.fy) / cam.fx > 0.02:
        problems.append(f"fx {cam.fx:.1f} and fy {cam.fy:.1f} differ by more than 2 % (phone "
                        "pixels are square)")
    off = max(abs(cam.cx - (cam.width - 1) / 2) / cam.width,
              abs(cam.cy - (cam.height - 1) / 2) / cam.height)
    if off > 0.08:
        problems.append(f"principal point ({cam.cx:.0f}, {cam.cy:.0f}) is {off * 100:.0f} % of "
                        "the image size away from the centre")
    hfov = float(np.degrees(2 * np.arctan(cam.width / (2 * cam.fx))))
    if problems:
        out.append(Finding(WARN, "intrinsics", "Intrinsics look implausible: "
                           + "; ".join(problems) + ".",
                           "The intrinsics may refer to another image size or orientation. "
                           "Calibrate the camera or pass a calibration.json."))
    if hfov > 100:
        out.append(Finding(WARN, "wide_fov", f"Horizontal field of view {hfov:.0f} deg: this is "
                           "an ultra-wide lens, which a pinhole model without distortion cannot "
                           "describe.", "Record with the main (1x) camera."))
    elif hfov < 35:
        out.append(Finding(WARN, "narrow_fov", f"Horizontal field of view {hfov:.0f} deg: this "
                           "looks like a telephoto lens; tracking needs a wide view.",
                           "Record with the main (1x) camera."))
    elif not problems:
        out.append(Finding(OK, "intrinsics", f"Intrinsics plausible: square pixels, principal "
                           f"point near the centre, {hfov:.0f} deg horizontal field of view."))
    return out


_NOISE_KERNEL = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], np.float64)


def noise_sigma(img: np.ndarray) -> float:
    """Image noise std in grey levels (Immerkaer 1996): the kernel is the difference of two
    Laplacians, which cancels image structure and keeps white noise. Edges leak in a little,
    so only the flatter half of the image is used."""
    r = np.abs(cv2.filter2D(img.astype(np.float64), -1, _NOISE_KERNEL)[1:-1, 1:-1])
    flat = r[r <= np.median(r)]
    # |N * I| is half-normal with scale 6 sigma (the kernel's norm is 6); below its median its
    # mean is 0.3245 of that scale.
    return float(np.mean(flat) / (0.3245 * 6.0)) if flat.size else 0.0


def sharpness(img: np.ndarray) -> float:
    """Variance of the Laplacian after a small Gaussian (VAMR L04: noise makes derivatives
    unreliable, smooth first). Without smoothing, sensor noise makes dark frames look sharp."""
    return float(cv2.Laplacian(cv2.GaussianBlur(img, (0, 0), 1.0), cv2.CV_64F).var())


def repetitive_share(img: np.ndarray, n: int = 400) -> float:
    """Share of SIFT features with a near-identical twin elsewhere in the same image.

    Repetitive patterns (tiles, blinds, carpets, VAMR L01 and L07) give many such twins, and a
    matcher cannot tell them apart (Lowe's ratio test rejects them, L06), so tracking jumps
    between copies."""
    kps, des = cv2.SIFT_create(n).detectAndCompute(img, None)
    if des is None or len(des) < 20:
        return 0.0
    pairs = cv2.BFMatcher(cv2.NORM_L2).knnMatch(des, des, k=2)
    pts = np.array([k.pt for k in kps])
    twin = 0
    for m in pairs:
        if len(m) < 2:
            continue
        other = m[1]  # m[0] is the feature itself
        far = np.linalg.norm(pts[other.queryIdx] - pts[other.trainIdx]) > 10
        twin += int(far and other.distance < REPETITIVE_DESC_DIST)
    return twin / len(des)


REPETITIVE_DESC_DIST = 200.0  # SIFT descriptor distance below which two features look alike
# Thresholds, set on frames from five phones (iPhone 6s, iPhone 15 Pro, Pixel 5, Galaxy S20) and
# on degraded copies: real recordings have noise 0.2-0.8 grey levels, smoothed sharpness 18-45 and
# a repetitive share of 0.04-0.31; dark + noisy 5.5, blurred (sigma 2.5 px) 2.9, tiled 0.96.
NOISE_MAX = 3.0
SHARPNESS_MIN = 8.0
REPETITIVE_MAX = 0.5


def check_image_content(rec: Recording, info: VideoInfo, n_samples: int = 24) -> list[Finding]:
    """Decode a few frames spread over the video: brightness, sharpness, trackable texture.

    Texture is measured with the Shi-Tomasi corner response min(l1, l2) (VAMR L05), both as a
    count and as coverage of a 4x4 grid ("bucketing", L06): corners clustered in one corner of
    the image constrain motion and rolling shutter poorly.
    """
    stride = max(1, info.n_frames // n_samples)
    bright, sharp, feats, cover, noise, repet = [], [], [], [], [], []
    for k, (_, img) in enumerate(iter_frames(rec.video, stride=stride)):
        scale = 480.0 / min(img.shape[:2])
        if scale < 1.0:
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        bright.append(float(img.mean()))
        sharp.append(sharpness(img))
        noise.append(noise_sigma(img))
        if k % 3 == 0:  # SIFT is the slow part; every third sampled frame is enough
            repet.append(repetitive_share(img))
        pts = cv2.goodFeaturesToTrack(img, 500, 0.01, 12)
        feats.append(0 if pts is None else len(pts))
        if pts is None:
            cover.append(0.0)
        else:
            p = pts.reshape(-1, 2)
            cells = (np.minimum(p[:, 0] * 4 // img.shape[1], 3) * 4
                     + np.minimum(p[:, 1] * 4 // img.shape[0], 3)).astype(int)
            cover.append(float(np.mean(np.bincount(cells, minlength=16) >= 3)))
    if not bright:
        return [Finding(ERROR, "decode", "Could not decode any video frame.",
                        "Install ffmpeg-enabled OpenCV or re-export the video as H.264.")]
    out: list[Finding] = []
    b, s, f = float(np.median(bright)), float(np.median(sharp)), float(np.median(feats))
    cov = float(np.median(cover))
    low_tex = float(np.mean(np.array(feats) < 80))
    nz = float(np.median(noise))
    if b < 35:
        out.append(Finding(WARN, "dark", f"Brightness {b:.0f}/255: too dark.",
                           "Record in better light."))
    else:
        out.append(Finding(OK, "brightness", f"Brightness {b:.0f}/255."))
    if nz > NOISE_MAX:
        out.append(Finding(WARN, "noisy", f"Image noise {nz:.1f} grey levels (signal-to-noise "
                           f"{b / max(nz, 1e-6):.0f}): the camera is amplifying a dark scene.",
                           "FAST/ORB corners are very sensitive to noise. Record in more light."))
    else:
        out.append(Finding(OK, "noise", f"Image noise {nz:.1f} grey levels."))
    tex = f"~{f:.0f} corners per frame, {cov * 100:.0f} % of a 4x4 grid covered"
    if low_tex > 0.3:
        out.append(Finding(WARN, "low_texture", f"Texture: {tex}; {low_tex * 100:.0f} % of "
                           "sampled frames have little texture.",
                           "Avoid blank walls, floors and the sky."))
    elif cov < 0.5:
        out.append(Finding(WARN, "texture_coverage", f"Texture: {tex}: corners are clustered "
                           "in part of the image.", "Keep a textured scene across the whole "
                           "view, not one object against a blank background."))
    else:
        out.append(Finding(OK, "texture", f"Texture: {tex}."))
    if s < SHARPNESS_MIN:
        out.append(Finding(WARN, "blurry", f"Sharpness {s:.0f}: frames look blurred or out of "
                           "focus.", "Lock focus on the scene and move more slowly."))
    rp = float(np.median(repet)) if repet else 0.0
    if rp > REPETITIVE_MAX:
        out.append(Finding(WARN, "repetitive", f"Repetitive texture: {rp * 100:.0f} % of the "
                           "features have a look-alike elsewhere in the image.",
                           "Tiles, blinds, carpets and facades confuse feature matching. Keep "
                           "irregular things in view."))
    return out


def check_image_motion(vm) -> list[Finding]:
    """Checks on the frame-to-frame tracking done by the self-calibration (a VisualMotion).

    * Overlap: share of corners KLT tracks forward and back to the next frame.
    * Static scene: share of tracks that one rigid camera motion explains (RANSAC inliers);
      moving people, reflections and repetitive texture lower it (VAMR L09 outliers).
    * Parallax for initialisation: image motion left after removing the camera rotation.
      Monocular initialisation needs a baseline (keyframe distance about 10-20 % of the scene
      depth, VAMR L10); pure rotation followed by translation makes monocular VO fail.
    """
    out: list[Finding] = []
    n = len(vm.st_t)
    if n == 0:
        return out
    det = np.maximum(vm.st_detected, 1)
    surv = vm.st_tracked / det
    tried_ok = vm.st_tracked >= 30
    med_surv = float(np.median(surv))
    failed = float(np.mean(~tried_ok))
    msg = (f"Overlap: {med_surv * 100:.0f} % of corners tracked to the next frame "
           f"({n} frame pairs, {failed * 100:.0f} % failed)")
    if med_surv < 0.5 or failed > 0.2:
        out.append(Finding(WARN, "overlap", msg + ".", "Move and turn more slowly; avoid "
                           "covering the lens and pointing at blank surfaces."))
    else:
        out.append(Finding(OK, "overlap", msg + "."))

    ok = tried_ok & (vm.st_inliers > 0)
    if ok.any():
        inl = float(np.median(vm.st_inliers[ok] / vm.st_tracked[ok]))
        msg = f"Static scene: one camera motion explains {inl * 100:.0f} % of the tracks"
        if inl < 0.7:
            out.append(Finding(WARN, "static_scene", msg + ".", "Moving people or objects, "
                               "screens, mirrors or repetitive patterns in view. Record a scene "
                               "that stays still."))
        else:
            out.append(Finding(OK, "static_scene", msg + "."))

    par = vm.st_parallax_px
    early = (vm.st_t - vm.st_t[0] < 10.0) & np.isfinite(par)
    if early.sum() >= 10:
        # Best 2 s window in the first 10 s: is there any stretch with real translation?
        t, p = vm.st_t[early], par[early]
        best = max(float(np.median(p[(t >= t0) & (t < t0 + 2.0)])) for t0 in t)
        msg = (f"Parallax in the first 10 s: up to {best:.1f} px per pair (median over the best "
               "2 s)")
        if best < 1.0:
            out.append(Finding(WARN, "low_parallax", msg + ": the phone mostly rotated.",
                               "Start with a slow sideways move of 30-50 cm (about 10-20 % of "
                               "the distance to the scene) before turning or walking."))
        else:
            out.append(Finding(OK, "parallax", msg + "."))
    return out


TYPICAL_EXPOSURE_S = 0.010  # used when the app logs no exposure time (indoor phone video)
BLUR_MAX_PX = 5.0  # predicted motion blur above this counts as too fast
SKEW_MAX_PX = 10.0  # predicted rolling-shutter skew above this counts as too fast


def predicted_motion_px(rec: Recording, f_px: float, corner_px: float, exposure_s: float,
                        readout_s: float, smooth_s: float = 0.1):
    """Image motion the gyro predicts, in pixels, over time.

    A rotating camera moves the image by f * |w_perp| per second (pan and tilt) plus r * |w_z|
    at radius r (roll about the optical axis, largest at the corner). During the exposure this
    smears each point (blur circle, VAMR L02); during the readout the rows see different
    moments, which skews the image (rolling shutter, L02). Returns (t [s], blur px, skew px).
    """
    from .camera import R_IMU_CAM_REAR
    t = (rec.imu_t_ns - rec.imu_t_ns[0]) * 1e-9
    w = rec.gyro @ R_IMU_CAM_REAR  # camera frame: w_cam = R_cam_imu w_imu
    rate = 1.0 / float(np.median(np.diff(t)))
    k = max(1, round(smooth_s * rate))
    w = np.stack([np.convolve(w[:, i], np.ones(k) / k, mode="same") for i in range(3)], axis=1)
    speed_px = f_px * np.hypot(w[:, 0], w[:, 1]) + corner_px * np.abs(w[:, 2])
    return t, speed_px * exposure_s, speed_px * readout_s


def _spans(t: np.ndarray, bad: np.ndarray, min_s: float = 0.3) -> list[tuple[float, float]]:
    out, start = [], None
    for ti, b in zip(np.r_[t, t[-1]], np.r_[bad, False]):
        if b and start is None:
            start = ti
        elif not b and start is not None:
            if ti - start >= min_s:
                out.append((float(start), float(ti)))
            start = None
    return out


def check_motion_px(rec: Recording, info: VideoInfo, work_side: int = 480) -> list[Finding]:
    """Gyro-predicted motion blur and rolling-shutter skew, at the resolution the VIO sees.

    Needs no image processing, so it costs almost nothing and could run live on the phone.
    """
    from .camera import DEFAULT_READOUT_S, intrinsics_from_metadata
    cam = intrinsics_from_metadata(rec, info)
    s = min(1.0, work_side / min(cam.width, cam.height))
    f = float(np.sqrt(cam.fx * cam.fy)) * s
    corner = float(np.hypot(cam.width, cam.height)) / 2 * s
    exp_ns, ro_ns = rec.median_or_none("exposure_ns"), rec.median_or_none("readout_ns")
    exposure = exp_ns * 1e-9 if exp_ns else TYPICAL_EXPOSURE_S
    readout = ro_ns * 1e-9 if ro_ns and ro_ns > 0 else DEFAULT_READOUT_S
    t, blur, skew = predicted_motion_px(rec, f, corner, exposure, readout)
    src = (f"exposure {exposure * 1e3:.1f} ms {'logged' if exp_ns else 'typical, not logged'}, "
           f"readout {readout * 1e3:.0f} ms {'logged' if ro_ns and ro_ns > 0 else 'assumed'}")
    msg = (f"Predicted from the gyro at {work_side} px: motion blur median "
           f"{np.median(blur):.1f} px (95 % {np.percentile(blur, 95):.1f}), rolling-shutter skew "
           f"median {np.median(skew):.1f} px (95 % {np.percentile(skew, 95):.1f}); {src}")
    bad = (blur > BLUR_MAX_PX) | (skew > SKEW_MAX_PX)
    spans = _spans(t, bad)  # only stretches of >= 0.3 s; single spikes do not matter
    share = sum(b - a for a, b in spans) / max(float(t[-1] - t[0]), 1e-9)
    if spans and share > 0.05:
        where = ", ".join(f"{a:.1f}-{b:.1f} s" for a, b in spans[:4])
        more = f" and {len(spans) - 4} more" if len(spans) > 4 else ""
        return [Finding(WARN, "motion_px", msg + f". Too fast for {share * 100:.0f} % of the "
                        f"recording: {where}{more}.",
                        "Turn more slowly (corners over two seconds); both blur and rolling-"
                        "shutter skew grow with the rotation speed.")]
    return [Finding(OK, "motion_px", msg + ".")]


def run_checks(rec: Recording, decode: bool = True) -> tuple[list[Finding], VideoInfo]:
    info = probe(rec.video)
    findings = [Finding(INFO, "source", f"{rec.source} session at {rec.root}")]
    findings += [Finding(INFO, "import", n) for n in rec.notes]
    findings += [Finding(WARN, "import", w) for w in rec.import_warnings]
    findings += check_video(rec, info)
    findings += check_timestamps(rec)
    findings += check_imu_values(rec)
    findings += check_camera_metadata(rec, info)
    findings += check_motion_px(rec, info)
    if decode:
        findings += check_image_content(rec, info)
    return findings, info


def worst_level(findings: list[Finding]) -> str:
    for level in (ERROR, WARN):
        if any(f.level == level for f in findings):
            return level
    return OK
