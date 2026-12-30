"""A EuRoC sequence (ASL folder) as an export our Swift checks read, with its ground truth.

Our own method is judged against real ground truth (user's criterion, 4 Dec 2026), not ARKit.
The Swift checks (`live_check`, `vio_check`) read our export: `mav0/cam0/data/<ns>.png`,
`mav0/imu0/data.csv`, `calibration.json`. EuRoC is nearly that already; this writes:

- the images as links, renamed to times counted from the first IMU sample (EuRoC stamps are
  about 1.4e18 ns; the checks turn them into seconds in doubles);
- the IMU with the same shift (EuRoC's IMU and cam0 share the body frame of `T_BS`);
- `calibration.json`: cam0's pinhole intrinsics and radial-tangential lens, and `R_imu_cam`
  from cam0's `T_BS` (the checks need `lens=1` to use the lens);
- `reference_tum.txt`: the ground truth (`state_groundtruth_estimate0`, the body = IMU) moved
  to the camera centre, p_cam = p_body + R_wb t_bc, so that it is comparable with our
  camera path; time in s on the shifted clock. Since 21 Dec 2026 also the camera's
  orientation (R_wc = R_wb R_bc, quaternion x y z w), for the relative error of
  `phonevio bench`; files with positions only still score the rest.

usage: uv run python -I eval/ground_truth/make_export.py <ASL sequence folder> <out folder>
       [<ORB-SLAM3 settings, for TUM-VI>]
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


def _yaml_matrix(text: str, key: str) -> np.ndarray:
    part = text.split(key)[1].split("data:")[1].split("]")[0].replace("[", "")
    return np.array([float(v) for v in part.replace("\n", " ").split(",")])


def _yaml_list(text: str, key: str) -> list[float]:
    part = text.split(key + ":")[1].split("]")[0].split("[")[1]
    return [float(v) for v in part.split(",")]


def _quat_to_R(w: float, x: float, y: float, z: float) -> np.ndarray:
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def _settings_value(text: str, key: str) -> float:
    return float(text.split(key + ":")[1].split("\n")[0].split("#")[0])


def make_export(seq: Path, out: Path, settings: Path | None = None) -> None:
    """`settings`: ORB-SLAM3's settings of the sequence, for datasets without `sensor.yaml`
    (TUM-VI: `Examples/Monocular-Inertial/TUM-VI.yaml`, KannalaBrandt8 and `IMU.T_b_c1`).
    The fisheye goes to `calibration.json` as `fisheye` (k1..k4); `distortion` stays zero."""
    mav = seq / "mav0"
    fisheye = None
    if (mav / "cam0" / "sensor.yaml").is_file():
        text = (mav / "cam0" / "sensor.yaml").read_text()
        T_bc = _yaml_matrix(text, "T_BS").reshape(4, 4)
        fu, fv, cu, cv = _yaml_list(text, "intrinsics")
        dist = _yaml_list(text, "distortion_coefficients")
        width, height = (int(v) for v in _yaml_list(text, "resolution"))
    else:
        if settings is None:
            raise SystemExit(f"{seq} has no cam0/sensor.yaml: give ORB-SLAM3's settings file")
        text = settings.read_text()
        T_bc = _yaml_matrix(text, "IMU.T_b_c1").reshape(4, 4)
        fu, fv, cu, cv = (_settings_value(text, f"Camera1.{n}") for n in ("fx", "fy", "cx", "cy"))
        fisheye = [_settings_value(text, f"Camera1.k{i}") for i in (1, 2, 3, 4)]
        dist = [0.0, 0.0, 0.0, 0.0]
        width, height = (int(_settings_value(text, f"Camera.{n}")) for n in ("width", "height"))

    imu = np.loadtxt(mav / "imu0" / "data.csv", delimiter=",", comments="#", ndmin=2)
    t0 = int(imu[0, 0]) // 1_000_000_000 * 1_000_000_000  # whole seconds, so the shift is exact
    cams = np.loadtxt(mav / "cam0" / "data.csv", delimiter=",", comments="#", dtype=str, ndmin=2)

    (out / "mav0" / "cam0" / "data").mkdir(parents=True, exist_ok=True)
    (out / "mav0" / "imu0").mkdir(parents=True, exist_ok=True)
    lines = ["#timestamp [ns],filename"]
    for stamp, name in cams:
        ns = int(stamp) - t0
        link = out / "mav0" / "cam0" / "data" / f"{ns}.png"
        if not link.exists():
            os.symlink(mav / "cam0" / "data" / name.strip(), link)
        lines.append(f"{ns},{ns}.png")
    (out / "mav0" / "cam0" / "data.csv").write_text("\n".join(lines) + "\n")
    (out / "timestamps.txt").write_text("\n".join(str(int(s) - t0) for s, _ in cams) + "\n")

    with open(mav / "imu0" / "data.csv") as f:
        head = f.readline().rstrip("\n")
        rows = [ln.rstrip("\n").split(",", 1) for ln in f if ln.strip()]
    (out / "mav0" / "imu0" / "data.csv").write_text(
        head + "\n" + "".join(f"{int(a) - t0},{b}\n" for a, b in rows))

    gt_file = mav / "state_groundtruth_estimate0" / "data.csv"
    if not gt_file.is_file():
        gt_file = mav / "mocap0" / "data.csv"  # TUM-VI
    gt = np.loadtxt(gt_file, delimiter=",", comments="#", ndmin=2)
    ref = []
    for row in gt:
        R_wb = _quat_to_R(*row[4:8])
        p = row[1:4] + R_wb @ T_bc[:3, 3]
        q = Rotation.from_matrix(R_wb @ T_bc[:3, :3]).as_quat()  # camera, x y z w
        ref.append(((int(row[0]) - t0) * 1e-9, *p, *q))
    np.savetxt(out / "reference_tum.txt", np.array(ref),
               fmt="%.9f %.6f %.6f %.6f %.7f %.7f %.7f %.7f")

    calib = {
        "camera": {"width": width, "height": height, "fx": fu, "fy": fv, "cx": cu, "cy": cv,
                   "source": f"EuRoC {seq.name} cam0 sensor.yaml"},
        "distortion": dist,
        "R_imu_cam": T_bc[:3, :3].tolist(),
        "t_imu_cam": T_bc[:3, 3].tolist(),
        "td_s": 0.0,
        "readout_s": 0.0,
        "imu_rate_hz": 200.0,
        # EuRoC's ADIS16448 (imu0/sensor.yaml)
        "imu_noise": {"gyro_noise": 1.6968e-04, "accel_noise": 2.0e-3,
                      "gyro_walk": 1.9393e-05, "accel_walk": 3.0e-3},
        "provenance": {"all": f"EuRoC {seq.name} (ASL format), shifted by {t0} ns"},
    }
    if fisheye is not None:
        calib["fisheye"] = fisheye
        calib["camera"]["source"] = f"{settings.name} (ORB-SLAM3 settings) for {seq.name}"
        calib["imu_noise"] = {k: _settings_value(text, f"IMU.{n}") for k, n in (
            ("gyro_noise", "NoiseGyro"), ("accel_noise", "NoiseAcc"),
            ("gyro_walk", "GyroWalk"), ("accel_walk", "AccWalk"))}
        calib["provenance"] = {"all": f"TUM-VI {seq.name} (ASL format), shifted by {t0} ns"}
    (out / "calibration.json").write_text(json.dumps(calib, indent=2) + "\n")
    print(f"{seq.name}: {len(cams)} images, {len(rows)} IMU samples, {len(ref)} ground-truth "
          f"poses, shift {t0} ns -> {out}")


if __name__ == "__main__":
    make_export(Path(sys.argv[1]), Path(sys.argv[2]),
                Path(sys.argv[3]) if len(sys.argv) > 3 else None)
