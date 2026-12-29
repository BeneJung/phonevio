"""A EuRoC sequence as a recording in the app's format, for the full pass (`final_check`).

The full pass (`RecordingPass.swift`: whole-recording fit, loop closing) reads what the app
stores: `rgb.mp4`, `odometry.csv` (frame times and intrinsics), `imu.csv` (accelerometer in g
with Core Motion's sign, gyro in rad/s, device axes). This writes:

- `rgb.mp4`: cam0's images in order, H.264 at near-lossless quality (crf 10), 20 fps, without
  B-frames (22 Dec 2026): with them the file's edit list starts two frames into the track,
  which the app takes for an old recording whose first frame cannot be read
  (`firstVideoFrameLost`), so it paired every picture with the next row, one frame late;
- `odometry.csv`: one row per video frame, time and cam0's intrinsics, and no pose columns,
  so that the pass cannot read the ground truth as ARKit's path;
- `imu.csv`: EuRoC's IMU turned into the axes of a phone whose camera is mounted as the pass
  assumes (`RecordingPassConfig.mounting`): v_dev = M R_imu_cam^T v_imu, and the
  accelerometer as -f / 9.80665. The camera-IMU lever arm (6.5 cm on EuRoC) is left out, as
  our model has none;
- `reference_tum.txt`: as `make_export.py` (ground truth at the camera centre, s).

Times on the same shifted clock as `make_export.py`. Lens: the options in `lens.txt`, for
EuRoC `k1 k2` (its tangential terms, about 2e-4, are left out). Lever arm: `lever_arm.txt`
holds the `final_check` options that give the pass the calibrated one (`leverX=... leverY=...
leverZ=...`: the accelerometer from the camera centre in camera axes, -R_bc^T t_bc, m); without
them the pass estimates it (`RecordingPassConfig.estimateLeverArm`).

TUM-VI (no `sensor.yaml` in the sequence): the camera from ORB-SLAM3's settings file
(`Examples/Monocular-Inertial/TUM-VI.yaml`: KannalaBrandt8, `IMU.T_b_c1`), the ground truth
from `mocap0` (the IMU's pose, as ORB-SLAM3's own evaluation uses it). `lens.txt` in the
output says which `final_check` options the lens needs.

With `--imu-at-camera` the accelerometer is moved to the camera centre instead of leaving the
lever arm out: f_cam = f_imu + alpha x r + w x (w x r), r = t_bc in IMU axes, alpha the gyro's
derivative (central differences, smoothed over 5 samples). A test of what the left-out lever arm
costs (5 Dec 2026), not a dataset of its own.

usage: uv run python -I eval/ground_truth/make_recording.py <ASL sequence folder> <out folder>
           [<ORB-SLAM3 settings .yaml>] [--imu-at-camera]
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))  # the sibling make_export.py
from make_export import _quat_to_R, _yaml_list, _yaml_matrix  # noqa: E402

# Camera axes in the device axes, as columns (RecordingPassConfig.mounting).
_M_PHONE = np.array([[0.0, -1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, -1.0]]).T


def _settings_value(text: str, key: str) -> float:
    return float(text.split(key + ":")[1].split("\n")[0].split("#")[0])


def _imu_at_camera(imu: np.ndarray, r: np.ndarray) -> np.ndarray:
    """Specific force at offset `r` (m, IMU axes) from the IMU's rows (t ns, w rad/s, f m/s^2)."""
    t = (imu[:, 0] - imu[0, 0]) * 1e-9
    w = imu[:, 1:4]
    alpha = np.gradient(w, t, axis=0)
    kernel = np.ones(5) / 5
    alpha = np.stack([np.convolve(alpha[:, k], kernel, mode="same") for k in range(3)], 1)
    out = imu.copy()
    out[:, 4:7] = imu[:, 4:7] + np.cross(alpha, r) + np.cross(w, np.cross(w, r))
    return out


def make_recording(seq: Path, out: Path, settings: Path | None = None,
                   imu_at_camera: bool = False) -> None:
    mav = seq / "mav0"
    out.mkdir(parents=True, exist_ok=True)
    if (mav / "cam0" / "sensor.yaml").is_file():
        text = (mav / "cam0" / "sensor.yaml").read_text()
        T_bc = _yaml_matrix(text, "T_BS").reshape(4, 4)
        fu, fv, cu, cv = _yaml_list(text, "intrinsics")
        k = _yaml_list(text, "distortion_coefficients")
        lens = f"k1={k[0]} k2={k[1]}"
    else:
        text = settings.read_text()
        T_bc = _yaml_matrix(text, "IMU.T_b_c1").reshape(4, 4)
        fu, fv, cu, cv = (_settings_value(text, f"Camera1.{n}") for n in ("fx", "fy", "cx", "cy"))
        k = [_settings_value(text, f"Camera1.k{i}") for i in (1, 2, 3, 4)]
        lens = "fisheye1={} fisheye2={} fisheye3={} fisheye4={}".format(*k)
    (out / "lens.txt").write_text(lens + "\n")
    r = -T_bc[:3, :3].T @ T_bc[:3, 3]  # accelerometer from the camera centre, camera axes
    (out / "lever_arm.txt").write_text(
        f"leverX={r[0]:.6f} leverY={r[1]:.6f} leverZ={r[2]:.6f}\n")
    gt_file = mav / "state_groundtruth_estimate0" / "data.csv"
    if not gt_file.is_file():
        gt_file = mav / "mocap0" / "data.csv"
    imu = np.loadtxt(mav / "imu0" / "data.csv", delimiter=",", comments="#", ndmin=2)
    t0 = int(imu[0, 0]) // 1_000_000_000 * 1_000_000_000
    if imu_at_camera:
        imu = _imu_at_camera(imu, T_bc[:3, 3])
    cams = np.loadtxt(mav / "cam0" / "data.csv", delimiter=",", comments="#", dtype=str, ndmin=2)

    # Video: the images in order through a numbered list of links.
    with tempfile.TemporaryDirectory() as tmp:
        for k, (_, name) in enumerate(cams):
            (Path(tmp) / f"{k:06d}.png").symlink_to(mav / "cam0" / "data" / name.strip())
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "20",
                        "-i", str(Path(tmp) / "%06d.png"), "-c:v", "libx264", "-crf", "10",
                        "-bf", "0", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out / "rgb.mp4")],
                       check=True)

    rows = ["timestamp, frame, fx, fy, cx, cy"]
    for k, (stamp, _) in enumerate(cams):
        rows.append(f"{(int(stamp) - t0) * 1e-9:.9f}, {k:06d}, {fu}, {fv}, {cu}, {cv}")
    (out / "odometry.csv").write_text("\n".join(rows) + "\n")

    to_dev = _M_PHONE @ T_bc[:3, :3].T  # IMU axes -> device axes of a phone with this camera
    w = imu[:, 1:4] @ to_dev.T
    a = -(imu[:, 4:7] @ to_dev.T) / 9.80665
    lines = ["timestamp, a_x, a_y, a_z, alpha_x, alpha_y, alpha_z"]
    for k in range(len(imu)):
        lines.append(f"{(int(imu[k, 0]) - t0) * 1e-9:.9f}, " + ", ".join(
            f"{v:.9f}" for v in (*a[k], *w[k])))
    (out / "imu.csv").write_text("\n".join(lines) + "\n")

    gt = np.loadtxt(gt_file, delimiter=",", comments="#", ndmin=2)
    ref = [((int(r[0]) - t0) * 1e-9, *(r[1:4] + _quat_to_R(*r[4:8]) @ T_bc[:3, 3])) for r in gt]
    np.savetxt(out / "reference_tum.txt", np.array(ref), fmt="%.9f %.6f %.6f %.6f")
    (out / "timestamps.txt").write_text("\n".join(str(int(s) - t0) for s, _ in cams) + "\n")
    print(f"{seq.name}: {len(cams)} frames, {len(imu)} IMU samples -> {out}")


if __name__ == "__main__":
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    make_recording(Path(args[0]), Path(args[1]), Path(args[2]) if len(args) > 2 else None,
                   imu_at_camera="--imu-at-camera" in flags)
