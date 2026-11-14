import numpy as np
import pytest

from phone2vio.camera import R_IMU_CAM_REAR, intrinsics_from_metadata
from phone2vio.checks import ERROR, run_checks, worst_level
from phone2vio.importers import load_recording
from phone2vio.selfcalib.gyro_visual import calibrate, extract_visual_motion
from phone2vio.simulate import SimConfig, simulate


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    d = tmp_path_factory.mktemp("sim")
    cfg = SimConfig(duration_s=15.0, td_s=0.035, readout_s=0.024)
    simulate(d, cfg)
    return d, cfg


def test_import_and_checks(sim):
    d, cfg = sim
    rec = load_recording(d)
    assert rec.source == "mars-android"
    assert rec.n_frames == int(cfg.duration_s * cfg.fps)
    findings, info = run_checks(rec)
    assert (info.width, info.height) == (cfg.width, cfg.height)
    assert worst_level(findings) != ERROR, [f.message for f in findings if f.level == ERROR]


def test_selfcalib_recovers_truth(sim):
    d, cfg = sim
    rec = load_recording(d)
    _, info = run_checks(rec, decode=False)
    cam = intrinsics_from_metadata(rec, info)
    vm = extract_visual_motion(rec, cam)
    res = calibrate(rec, vm)
    print(res)
    assert abs(res.td_s - (cfg.td_s + cfg.readout_s / 2)) < 0.002
    assert np.allclose(res.R_imu_cam_snapped, R_IMU_CAM_REAR)
    assert res.snap_angle_deg < 2.0
    assert np.allclose(res.gyro_bias, cfg.gyro_bias, atol=0.015)
    assert res.readout_observable and res.readout_axis == "+v"
    assert abs(res.readout_s - cfg.readout_s) < 0.004
    assert abs(res.td_first_row_s - cfg.td_s) < 0.003
