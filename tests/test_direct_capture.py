"""Recordings the PhoneVIO app made with the camera alone (no ARKit, since 5 Dec 2026):
capture.json with "source": "direct" and an odometry.csv without pose columns. The importer must take them
like any other recording and never make up a reference trajectory; an ARKit recording keeps its
poses. The folders are built here from a simulated session (docs/RECORDING_FORMAT.md), no phone
needed."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from phonevio.importers import load_recording
from phonevio.importers.stray import POSE_COLUMNS
from phonevio.recording import Recording
from phonevio.simulate import SimConfig, simulate

G0 = 9.80665
DIRECT_HEADER = ("timestamp, frame, fx, fy, cx, cy, distortion_center_x, distortion_center_y, "
                 "exposure_s, iso, lens_position")
ARKIT_HEADER = ("timestamp, frame, x, y, z, qx, qy, qz, qw, fx, fy, cx, cy, "
                "distortion_center_x, distortion_center_y")


@pytest.fixture(scope="module")
def reference(tmp_path_factory) -> tuple[Path, Recording]:
    d = tmp_path_factory.mktemp("sim")
    simulate(d, SimConfig(duration_s=4.0))
    return d, load_recording(d)


def _capture(dropped_by_camera: int = 0) -> dict:
    """A capture.json as small as RECORDING_FORMAT.md allows, with the keys the importer reads."""
    return {
        "format_version": 1,
        "source": "direct",
        "clock": "host",
        "device": {"type": "AVCaptureDeviceTypeBuiltInWideAngleCamera", "position": "back",
                   "lidar": False},
        "format": {"width": 640, "height": 480, "pixel_format": "420f", "frame_rate": 30,
                   "depth_format": None},
        "settings": {"focus": "manual", "lens_position": 0.8, "exposure": "manual",
                     "max_exposure_s": None, "exposure_duration_s": 0.004, "iso": 400,
                     "exposure_bias_ev": 0, "white_balance": "auto", "width": 0, "height": 0,
                     "frame_rate": 0, "depth": False},
        "applied": {"focus_mode": "locked", "exposure_mode": "custom",
                    "white_balance_mode": "continuous_auto"},
        "per_frame": {"intrinsics": "attachment", "exposure": "exif"},
        "counts": {"frames_delivered": 125, "frames_dropped_by_camera": dropped_by_camera,
                   "frames_dropped_main_busy": 0},
        "notes": [],
        "recording": {"fps_divider": 1, "video_width": 640, "video_height": 480,
                      "frames_saved": 120},
    }


def _build(root: Path, ref_dir: Path, ref: Recording, poses: bool, capture: dict | None,
           lens: list[float] | None = None, empty_rows: tuple[int, ...] = ()) -> Path:
    """A PhoneVIO recording folder: rgb.mp4, odometry.csv (direct header, or ARKit's with
    `poses`), imu.csv in the app's layout, capture.json if given. `lens`: lens position per
    row (default 0.8); `empty_rows`: rows whose exposure, ISO and lens position are unknown."""
    root.mkdir(parents=True, exist_ok=True)
    shutil.copy(ref_dir / "movie.mp4", root / "rgb.mp4")
    cx, cy = 319.5, 239.5   # the simulated metadata has no principal point: the image centre
    lines = [ARKIT_HEADER if poses else DIRECT_HEADER]
    for k, t in enumerate(ref.frame_t_ns):
        cells = [repr(float(t) / 1e9), f"{k:06d}"]
        if poses:
            cells += [repr(0.01 * k), "0.0", "0.0", "0.0", "0.0", "0.0", "1.0"]
        cells += [repr(float(ref.fx[k])), repr(float(ref.fy[k])), repr(cx), repr(cy), "", ""]
        if not poses:
            unknown = k in empty_rows
            cells += ["" if unknown else "0.004", "" if unknown else "400.0",
                      "" if unknown else repr(float(lens[k]) if lens else 0.8)]
        lines.append(", ".join(cells))
    (root / "odometry.csv").write_text("\n".join(lines) + "\n")
    # Core Motion's accelerometer: g, minus the specific force.
    imu = ["timestamp, a_x, a_y, a_z, alpha_x, alpha_y, alpha_z"]
    for t, g, a in zip(ref.imu_t_ns, ref.gyro, ref.accel):
        a_g = -a / G0
        imu.append(", ".join(repr(float(v)) for v in (t / 1e9, *a_g, *g)))
    (root / "imu.csv").write_text("\n".join(imu) + "\n")
    if capture is not None:
        (root / "capture.json").write_text(json.dumps(capture, indent=2, sort_keys=True))
    return root


def test_direct_recording_imports_without_reference(reference, tmp_path):
    ref_dir, ref = reference
    root = _build(tmp_path / "direct", ref_dir, ref, poses=False,
                  capture=_capture(dropped_by_camera=3))
    rec = load_recording(root)
    assert rec.source == "phonevio-direct"   # the Stray importer, named for the direct mode
    assert rec.ref_poses is None
    assert rec.n_frames == ref.n_frames
    assert np.abs(rec.frame_t_ns - ref.frame_t_ns).max() <= 1
    assert np.abs(rec.imu_t_ns - ref.imu_t_ns).max() <= 1
    assert np.allclose(rec.gyro, ref.gyro) and np.allclose(rec.accel, ref.accel)
    assert np.allclose(rec.fx, ref.fx) and np.allclose(rec.fy, ref.fy)
    assert np.all(rec.cx == 319.5) and np.all(rec.cy == 239.5)
    assert np.all(rec.exposure_ns == 4e6)
    assert np.all(rec.iso == 400)
    assert rec.focus_distance is None   # the lens position is not a distance
    assert any("without ARKit" in n and "no reference trajectory" in n for n in rec.notes)
    assert not any("ARKit poses available" in n for n in rec.notes)
    assert any("640x480@30 fps" in n and "depth off" in n for n in rec.notes)
    assert any("focus manual (lens position 0.8)" in n for n in rec.notes)
    assert any("camera dropped 3 frame" in w for w in rec.import_warnings)
    assert not any("lens position moved" in n for n in rec.notes)


def test_unknown_cells_and_moving_focus(reference, tmp_path):
    ref_dir, ref = reference
    n = ref.n_frames
    lens = list(np.linspace(0.70, 0.75, n))
    root = _build(tmp_path / "direct", ref_dir, ref, poses=False, capture=_capture(),
                  lens=lens, empty_rows=(0, 5))
    rec = load_recording(root)
    assert np.isnan(rec.exposure_ns[[0, 5]]).all() and np.isnan(rec.iso[[0, 5]]).all()
    assert np.isfinite(rec.exposure_ns).sum() == n - 2
    assert any("lens position moved" in note for note in rec.notes)
    assert not rec.import_warnings


def test_arkit_recording_keeps_its_poses(reference, tmp_path):
    ref_dir, ref = reference
    rec = load_recording(_build(tmp_path / "arkit", ref_dir, ref, poses=True, capture=None))
    assert rec.source == "stray"
    assert rec.ref_poses is not None and rec.ref_poses.shape == (ref.n_frames, 8)
    assert np.array_equal(rec.ref_poses[:, 0], rec.frame_t_ns.astype(np.float64))
    assert np.allclose(rec.ref_poses[5, 1:], [0.05, 0, 0, 0, 0, 0, 1])
    assert rec.exposure_ns is None and rec.iso is None
    assert rec.notes[-1] == "Stray Scanner: ARKit poses available as reference trajectory"


def test_pose_columns_do_not_count_in_a_direct_recording(reference, tmp_path):
    ref_dir, ref = reference
    rec = load_recording(_build(tmp_path / "both", ref_dir, ref, poses=True, capture=_capture()))
    assert rec.source == "phonevio-direct"
    assert rec.ref_poses is None


def test_no_pose_columns_without_capture_json(reference, tmp_path):
    ref_dir, ref = reference
    rec = load_recording(_build(tmp_path / "plain", ref_dir, ref, poses=False, capture=None))
    assert rec.source == "stray" and rec.ref_poses is None
    assert any("odometry.csv has no ARKit poses" in n for n in rec.notes)
    assert set(POSE_COLUMNS).isdisjoint(DIRECT_HEADER.replace(" ", "").split(","))


def test_euroc_export_writes_no_reference(reference, tmp_path):
    from phonevio.calib import default_calibration
    from phonevio.export.euroc import export_euroc
    from phonevio.video import probe

    ref_dir, ref = reference
    for name, poses, capture in (("direct", False, _capture()), ("arkit", True, None)):
        rec = load_recording(_build(tmp_path / name, ref_dir, ref, poses=poses, capture=capture))
        info = probe(rec.video)
        out = tmp_path / f"{name}_euroc"
        export_euroc(rec, info, default_calibration(rec, info), out)   # as `phonevio run` does
        meta = json.loads((out / "export_info.json").read_text())
        assert meta["source"] == rec.source and meta["frames"] >= 30
        assert (out / "reference_tum.txt").exists() == poses
