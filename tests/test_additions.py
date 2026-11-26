"""Rotation-only model, IMU noise at rest, image-motion checks, loop-closure setting."""

from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from phone2vio.calib import default_calibration
from phone2vio.checks import WARN, check_image_motion, run_checks
from phone2vio.configs.orbslam3 import write_orbslam3_yaml
from phone2vio.importers import load_recording
from phone2vio.imu_noise import estimate_static
from phone2vio.recording import Recording
from phone2vio.selfcalib.gyro_visual import _rotation_ransac, extract_visual_motion
from phone2vio.simulate import SimConfig, simulate


def test_rotation_ransac_with_outliers():
    rng = np.random.default_rng(3)
    n = 300
    f1 = rng.normal(size=(n, 3)) * [0.4, 0.3, 0] + [0, 0, 1]
    f1 /= np.linalg.norm(f1, axis=1, keepdims=True)
    R = Rotation.from_rotvec([0.02, -0.03, 0.01]).as_matrix()
    f2 = f1 @ R.T + rng.normal(scale=2e-4, size=(n, 3))
    out = rng.random(n) < 0.3  # 30 % outliers
    f2[out] += rng.normal(scale=0.05, size=(out.sum(), 3))
    f2 /= np.linalg.norm(f2, axis=1, keepdims=True)
    R_est, inl = _rotation_ransac(f1, f2, 1.5 / 500, rng)
    ang = np.degrees(Rotation.from_matrix(R_est @ R.T).magnitude())
    assert ang < 0.05
    assert inl[~out].mean() > 0.95 and inl[out].mean() < 0.05


def test_static_segment_noise():
    rate, sg, sa = 200.0, 0.004, 0.03
    t = np.arange(0, 8, 1 / rate)
    rng = np.random.default_rng(0)
    gyro = rng.normal(scale=sg, size=(len(t), 3)) + [0.01, -0.02, 0.003]
    accel = rng.normal(scale=sa, size=(len(t), 3)) + [0, 9.81, 0]
    moving = t > 3.0  # still for the first 3 s, then hand-held motion
    gyro[moving] += np.sin(t[moving, None] * [3, 5, 7]) * 0.8
    accel[moving] += np.sin(t[moving, None] * [2, 4, 6]) * 1.5
    rec = Recording(source="test", root=Path("."), video=Path("x.mp4"),
                    frame_t_ns=np.arange(0, 8e9, 33e6).astype(np.int64),
                    imu_t_ns=(t * 1e9).astype(np.int64), gyro=gyro, accel=accel)
    st = estimate_static(rec)
    assert st is not None and 2.0 < st.duration_s < 3.1
    assert np.allclose(st.gyro_bias, [0.01, -0.02, 0.003], atol=0.002)
    assert abs(st.gyro_noise - sg / np.sqrt(rate)) / (sg / np.sqrt(rate)) < 0.15
    assert abs(st.accel_noise - sa / np.sqrt(rate)) / (sa / np.sqrt(rate)) < 0.15


def test_image_motion_flags_pure_rotation(tmp_path):
    # The simulator only rotates the camera: overlap and static scene are fine, but there is
    # no parallax, which monocular initialisation needs.
    simulate(tmp_path, SimConfig(duration_s=12.0))
    rec = load_recording(tmp_path)
    _, info = run_checks(rec, decode=False)
    calib = default_calibration(rec, info)
    vm = extract_visual_motion(rec, calib.camera)
    # Mostly rotation-only; rolling-shutter skew sends some fast pairs to the essential matrix.
    assert vm.n_rotation_model > 0.75 * len(vm.t_a)
    codes = {f.code: f.level for f in check_image_motion(vm)}
    assert codes["overlap"] != WARN and codes["static_scene"] != WARN
    assert codes["low_parallax"] == WARN


def test_yaml_loop_closing(tmp_path):
    simulate(tmp_path / "s", SimConfig(duration_s=3.0))
    rec = load_recording(tmp_path / "s")
    _, info = run_checks(rec, decode=False)
    calib = default_calibration(rec, info)
    write_orbslam3_yaml(calib, 30.0, tmp_path / "a.yaml", loop_closing=False)
    write_orbslam3_yaml(calib, 30.0, tmp_path / "b.yaml")
    assert "loopClosing: 0" in (tmp_path / "a.yaml").read_text()
    assert "loopClosing: 1" in (tmp_path / "b.yaml").read_text()


def test_distortion_recovered_from_gyro(tmp_path):
    from phone2vio.selfcalib.distortion import estimate_for
    from phone2vio.selfcalib.gyro_visual import calibrate
    simulate(tmp_path, SimConfig(duration_s=15.0, td_s=0.035, readout_s=0.024, k1=0.08))
    rec = load_recording(tmp_path)
    _, info = run_checks(rec, decode=False)
    vm = extract_visual_motion(rec, default_calibration(rec, info).camera)
    d = estimate_for(rec, vm, calibrate(rec, vm))
    assert d is not None and d.significant
    assert abs(d.k1 - 0.08) < 0.01


def _write_synthetic_mono(d: Path, scale_true: float) -> np.ndarray:
    """Hand-held-like motion with known metric trajectory; the 'monocular' file stores the
    positions divided by scale_true. Returns R_imu_cam."""
    from phone2vio.camera import R_IMU_CAM_REAR
    rate, T = 200.0, 30.0
    t = np.arange(0, T, 1 / rate)
    p = np.stack([0.4 * np.sin(1.3 * t), 0.3 * np.sin(0.9 * t + 1), 0.15 * np.sin(2.1 * t)], 1)
    a = np.stack([-0.4 * 1.3**2 * np.sin(1.3 * t), -0.3 * 0.9**2 * np.sin(0.9 * t + 1),
                  -0.15 * 2.1**2 * np.sin(2.1 * t)], 1)
    R_wc = Rotation.from_rotvec(np.stack([0.3 * np.sin(0.7 * t), 0.4 * np.sin(0.5 * t),
                                          0.2 * np.sin(0.3 * t)], 1))
    R_wi = R_wc * Rotation.from_matrix(R_IMU_CAM_REAR.T)
    g = np.array([0.0, 0.0, -9.81])
    f = R_wi.inv().apply(a - g) + np.random.default_rng(0).normal(0, 0.02, a.shape)
    (d / "euroc" / "mav0" / "imu0").mkdir(parents=True)
    ns = (1e9 + t * 1e9).astype(np.int64)
    with open(d / "euroc" / "mav0" / "imu0" / "data.csv", "w") as fh:
        fh.write("#t,wx,wy,wz,ax,ay,az\n")
        fh.writelines(f"{n},0,0,0,{x[0]},{x[1]},{x[2]}\n" for n, x in zip(ns, f))
    q = R_wc.as_quat()
    sel = slice(0, None, int(rate / 30))  # 30 Hz camera poses
    rows = [f"{n} {x[0] / scale_true} {x[1] / scale_true} {x[2] / scale_true} "
            f"{qq[0]} {qq[1]} {qq[2]} {qq[3]}" for n, x, qq in zip(ns[sel], p[sel], q[sel])]
    (d / "f_mono.txt").write_text("\n".join(rows) + "\n")
    return R_IMU_CAM_REAR


def test_monocular_scale_from_accelerometer(tmp_path):
    from phone2vio.monoscale import estimate_scale
    R = _write_synthetic_mono(tmp_path, scale_true=2.5)
    est = estimate_scale(tmp_path / "f_mono.txt", tmp_path / "euroc", R)
    assert est is not None and est.trustworthy, est
    assert abs(est.scale - 2.5) / 2.5 < 0.03
    assert abs(est.gravity_free_norm - 9.81) < 0.3


def test_viewer_is_self_contained(tmp_path):
    from phone2vio.viewer import build_viewer
    _write_synthetic_mono(tmp_path, scale_true=1.0)
    cam = tmp_path / "euroc" / "mav0" / "cam0" / "data"
    cam.mkdir(parents=True)
    img = (np.random.default_rng(0).random((120, 160)) * 255).astype(np.uint8)
    import cv2
    for n in (1_000_000_000, 15_000_000_000, 29_000_000_000):
        cv2.imwrite(str(cam / f"{n}.png"), img)
    html = build_viewer(tmp_path, tmp_path / "f_mono.txt", tmp_path / "euroc").read_text()
    assert "data:image/jpeg;base64" in html and "http" not in html.split("<script>")[1]


def test_image_measures():
    import cv2

    from phone2vio.checks import (
        NOISE_MAX,
        REPETITIVE_MAX,
        SHARPNESS_MIN,
        noise_sigma,
        repetitive_share,
        sharpness,
    )
    rng = np.random.default_rng(0)
    flat = np.clip(128 + rng.normal(0, 5, (480, 640)), 0, 255).astype(np.uint8)
    assert abs(noise_sigma(flat) - 5.0) < 0.5
    assert noise_sigma(flat) > NOISE_MAX
    # Pure noise must not count as sharp (it did with the raw Laplacian).
    assert sharpness(flat) < SHARPNESS_MIN
    scene = cv2.GaussianBlur((rng.random((480, 640)) * 255).astype(np.uint8), (0, 0), 1.5)
    scene = cv2.resize(cv2.resize(scene, (80, 60)), (640, 480), interpolation=cv2.INTER_CUBIC)
    tiles = np.tile(scene[200:260, 300:360], (8, 11))[:480, :640]
    assert repetitive_share(tiles) > REPETITIVE_MAX
    assert repetitive_share(scene) < 0.2


def test_periodic_motion_makes_time_offset_ambiguous():
    from phone2vio.selfcalib.gyro_visual import GyroIntegral, _fit_td_rotation
    t = np.arange(0, 30, 0.005)
    w = np.stack([0.5 * np.sin(2 * np.pi * 2 * t), 0.3 * np.cos(2 * np.pi * 2 * t),
                  0.1 * np.sin(2 * np.pi * 2 * t)], 1)  # one frequency only
    gi = GyroIntegral(t, w)
    ta = np.arange(1, 28, 0.066)
    tb = ta + 0.066
    w_cam = gi.mean_rate(ta, tb)  # camera = IMU, no offset
    *_, peak_ratio = _fit_td_rotation(ta, tb, w_cam, gi, 0.5)
    assert peak_ratio > 0.9


def test_gyro_predicted_blur_and_skew():
    from phone2vio.camera import R_IMU_CAM_REAR
    from phone2vio.checks import check_motion_px, predicted_motion_px
    from phone2vio.video import VideoInfo
    rate = 200.0
    t = np.arange(0, 10, 1 / rate)
    w_cam = np.zeros((len(t), 3))
    fast = (t > 3) & (t < 7)
    w_cam[fast, 0] = 2.0  # 4 s of a 2 rad/s pan, still otherwise
    rec = Recording(source="test", root=Path("."), video=Path("x.mp4"),
                    frame_t_ns=np.arange(0, 10e9, 33e6).astype(np.int64),
                    imu_t_ns=(t * 1e9).astype(np.int64), gyro=w_cam @ R_IMU_CAM_REAR.T,
                    accel=np.tile([0, 9.81, 0], (len(t), 1)),
                    fx=np.full(303, 500.0), fy=np.full(303, 500.0),
                    exposure_ns=np.full(303, 8e6), readout_ns=np.full(303, 20e6))
    _, blur, skew = predicted_motion_px(rec, 500.0, 400.0, 0.008, 0.020)
    mid = (t > 4) & (t < 6)
    assert np.allclose(blur[mid], 0.008 * 500 * 2.0) and np.allclose(skew[mid], 0.020 * 500 * 2.0)
    info = VideoInfo(width=640, height=480, n_frames=303, fps=30.0, rotation_tag=0, codec="h264",
                     frame_count_exact=True)
    f = check_motion_px(rec, info)[0]
    assert f.level == WARN and "3." in f.message and "7.0 s" in f.message
