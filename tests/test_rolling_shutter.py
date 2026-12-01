"""Rolling-shutter correction and feature switches."""

import json

import cv2
import numpy as np
import pytest

from phone2vio.camera import R_IMU_CAM_REAR, Pinhole
from phone2vio.features import changed, defaults, resolve
from phone2vio.importers import load_recording
from phone2vio.rolling_shutter import RollingShutterCorrector
from phone2vio.simulate import SimConfig, simulate
from phone2vio.video import iter_frames

RO, TD = 0.030, 0.012


def test_feature_switches():
    f = resolve("rs-correction", "distortion,readout", loop_closure=False)
    assert f["rs_correction"] and not f["distortion"] and not f["readout"]
    assert not f["loop_closure"] and f["td"]
    assert set(changed(f)) == {"rs_correction", "distortion", "readout", "loop_closure"}
    assert changed(defaults()) == {}
    with pytest.raises(ValueError):
        resolve("nonsense")
    with pytest.raises(ValueError):
        resolve("td", "td")


def _median_shift(a: np.ndarray, b: np.ndarray) -> float:
    p = cv2.goodFeaturesToTrack(b, 200, 0.01, 10)
    q, st, _ = cv2.calcOpticalFlowPyrLK(b, a, p, None, winSize=(21, 21), maxLevel=3)
    return float(np.median(np.linalg.norm((q - p).reshape(-1, 2), axis=1)[st.ravel() == 1]))


@pytest.fixture(scope="module")
def rs_gs(tmp_path_factory):
    d = tmp_path_factory.mktemp("rs")
    kw = dict(duration_s=2.0, gyro_noise=0.0, gyro_bias=(0, 0, 0), amplitude_rad=0.25)
    simulate(d / "rs", SimConfig(readout_s=RO, td_s=TD, **kw))
    # Global shutter, same images times as the first rows of the rolling-shutter frames.
    simulate(d / "gs", SimConfig(readout_s=0.0, td_s=TD + RO / 2, **kw))
    return load_recording(d / "rs"), load_recording(d / "gs")


def test_correction_matches_global_shutter(rs_gs):
    rs, gs = rs_gs
    cam = Pinhole(640, 480, 500, 500, 319.5, 239.5, "sim")
    t0 = rs.imu_t_ns[0]
    c = RollingShutterCorrector(cam, RO, "+v", (rs.imu_t_ns - t0) * 1e-9, rs.gyro,
                                R_IMU_CAM_REAR)
    wrong = RollingShutterCorrector(cam, RO, "-v", (rs.imu_t_ns - t0) * 1e-9, rs.gyro,
                                    R_IMU_CAM_REAR)
    raw, cor, bad = [], [], []
    for (i, a), (_, b) in zip(iter_frames(rs.video, stride=6), iter_frames(gs.video, stride=6)):
        t_c = (rs.frame_t_ns[i] - t0) * 1e-9 + TD + RO / 2
        if not c.covered(t_c):
            continue
        t_ref = t_c - RO / 2  # the global-shutter frame shows the first-row time
        raw.append(_median_shift(a, b))
        cor.append(_median_shift(c.correct(a, t_c, t_ref), b))
        bad.append(_median_shift(wrong.correct(a, t_c, t_ref), b))
    assert np.mean(raw) > 3.0
    assert np.mean(cor) < 0.3
    assert np.mean(bad) > np.mean(cor) + 2.0


def test_export_with_rs_correction(rs_gs, tmp_path):
    from phone2vio.calib import default_calibration
    from phone2vio.export.euroc import export_euroc
    from phone2vio.video import probe
    rs, _ = rs_gs
    info = probe(rs.video)
    calib = default_calibration(rs, info)
    assert calib.readout_axis == "+v"  # readout is in the (Android-style) metadata
    export_euroc(rs, info, calib, tmp_path, rs_correction=True)
    meta = json.loads((tmp_path / "export_info.json").read_text())
    assert meta["rs_corrected"] and meta["rs_max_shift_px_median"] > 1.0
    assert len(list((tmp_path / "mav0" / "cam0" / "data").glob("*.png"))) >= 30
