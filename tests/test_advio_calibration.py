"""ADVIO's own calibration (lens distortion, camera-IMU transform) reaches the configs."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from phonevio.calib import default_calibration
from phonevio.camera import R_IMU_CAM_REAR
from phonevio.configs.orbslam3 import write_orbslam3_yaml
from phonevio.importers.advio import (
    imu_from_camera,
    load_advio,
    sequence_number,
    to_sensor_orientation,
)
from phonevio.video import VideoInfo


def _distort(x, y, k1, k2, p1, p2):
    r2 = x * x + y * y
    s = 1 + k1 * r2 + k2 * r2 * r2
    return (x * s + 2 * p1 * x * y + p2 * (r2 + 2 * x * x),
            y * s + p1 * (r2 + 2 * y * y) + 2 * p2 * x * y)


def test_turned_distortion_moves_the_same_pixels():
    # A point distorted in the upright image, then turned into sensor orientation, lands where
    # the turned model puts the turned point.
    intr_up, dist_up = (1082.4, 1084.4, 364.6778, 643.3080), (0.0366, 0.0803, 0.0123, -0.0201)
    (fx, fy, cx, cy), dist = to_sensor_orientation(intr_up, dist_up)
    rng = np.random.default_rng(0)
    for u_up, v_up in rng.uniform([0, 0], [719, 1279], size=(20, 2)):
        x_up, y_up = (u_up - intr_up[2]) / intr_up[0], (v_up - intr_up[3]) / intr_up[1]
        xd, yd = _distort(x_up, y_up, *dist_up)
        ud_up, vd_up = intr_up[0] * xd + intr_up[2], intr_up[1] * yd + intr_up[3]
        # the same pixels in sensor orientation: u = v_up, v = 719 - u_up
        u, v = v_up, 719.0 - u_up
        x, y = (u - cx) / fx, (v - cy) / fy
        xd2, yd2 = _distort(x, y, *dist)
        assert np.allclose([fx * xd2 + cx, fy * yd2 + cy], [vd_up, 719.0 - ud_up], atol=1e-6)


def test_mounting_matches_the_nominal_one_and_has_a_lever_arm():
    R, t = imu_from_camera()
    angle = np.degrees(np.arccos(np.clip((np.trace(R_IMU_CAM_REAR.T @ R) - 1) / 2, -1, 1)))
    assert angle < 1.0
    assert np.allclose(R @ R.T, np.eye(3), atol=1e-6)
    assert 0.07 < np.linalg.norm(t) < 0.08  # the camera sits 7.6 cm from the IMU


def test_sequence_number_from_folder_name():
    assert sequence_number(Path("/data/advio-15")) == 15
    assert sequence_number(Path("/data/ADVIO_03/x")) == 3
    assert sequence_number(Path("/data/something")) is None


def _fake_advio(root: Path) -> Path:
    ip = root / "iphone"
    ip.mkdir(parents=True)
    (ip / "frames.mov").write_bytes(b"")
    t = np.arange(0, 2, 1 / 30)
    ti = np.arange(0, 2, 0.01)
    np.savetxt(ip / "frames.csv", np.c_[t, np.arange(len(t))], delimiter=",")
    np.savetxt(ip / "gyro.csv", np.c_[ti, np.zeros((len(ti), 3))], delimiter=",")
    np.savetxt(ip / "accelerometer.csv", np.c_[ti, np.tile([0, 9.81, 0], (len(ti), 1))],
               delimiter=",")
    return root


def test_import_writes_the_batch_calibration_into_the_orbslam3_config(tmp_path):
    rec = load_advio(_fake_advio(tmp_path / "advio-15"))
    assert rec.lens_distortion[:2] == [0.0366, 0.0803]
    assert not rec.import_warnings
    calib = default_calibration(rec, VideoInfo(width=1280, height=720, n_frames=60, fps=30.0,
                                               rotation_tag=0, codec="h264",
                                               frame_count_exact=True))
    assert calib.distortion[:2] == [0.0366, 0.0803]
    assert calib.provenance["distortion"].startswith("ADVIO dataset calibration")
    assert abs(np.linalg.norm(calib.t_imu_cam) - 0.0761) < 0.001
    out = tmp_path / "orbslam3.yaml"
    write_orbslam3_yaml(calib, 30.0, out)
    text = out.read_text()
    assert "Camera1.k1: 0.036600" in text and "Camera1.k2: 0.080300" in text
    data = text.split("IMU.T_b_c1")[1].split("data: [")[1].split("]")[0]
    T = np.array([float(v) for v in data.replace("\n", " ").split(",")]).reshape(4, 4)
    assert np.allclose(T[:3, 3], calib.t_imu_cam, atol=1e-7)
    assert abs(np.linalg.norm(T[:3, 3]) - 0.0761) < 0.001


def test_unknown_sequence_keeps_the_old_values_and_warns(tmp_path):
    rec = load_advio(_fake_advio(tmp_path / "some-name"))
    assert rec.lens_distortion is None and rec.t_imu_cam is None
    assert rec.import_warnings
    assert rec.fx[0] == 1083.4 and rec.cx[0] == 643.31
