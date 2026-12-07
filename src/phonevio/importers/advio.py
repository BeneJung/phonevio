"""Importer for the public ADVIO dataset (iPhone 6s, with ground truth).

Not a recording app, but a real rolling-shutter phone dataset with a reference trajectory,
which makes it the regression test for the whole pipeline.
Layout: <seq>/iphone/{frames.mov,frames.csv,accelerometer.csv,gyro.csv,arkit.csv},
        <seq>/ground-truth/pose.csv
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from ..recording import Recording

# ADVIO's own Kalibr calibration, one per batch of sequences (github.com/AaltoVision/ADVIO,
# calibration/iphone-0[1-4].yaml at commit 346e596; batches from calibration/README.md).
# For the upright 720x1280 image: fx fy cx cy, radial-tangential k1 k2 p1 p2.
# iphone-01.yaml has cy 619.31 where the README's table says 639.31; the file is taken.
_BATCHES = (
    (range(1, 13), "iphone-02.yaml", (1077.2, 1079.3, 362.145, 636.3873),
     (0.0478, 0.0339, -0.00033, -0.00091)),
    (range(13, 18), "iphone-03.yaml", (1082.4, 1084.4, 364.6778, 643.3080),
     (0.0366, 0.0803, 0.000783, -0.000215)),
    (range(18, 20), "iphone-01.yaml", (1076.9, 1078.5, 360.96, 619.31),
     (0.0510, -0.0354, -0.0054, 0.0473)),
    (range(20, 24), "iphone-04.yaml", (1081.1, 1082.1, 359.59, 640.79),
     (0.0556, -0.0454, 0.0009, -0.0018)),
)
# T_cam_imu of all four files (identical): p_cam = R @ p_imu + t, upright camera frame.
_T_CAM_IMU = np.array([
    [0.9999763379093255, -0.004079205042965442, -0.005539287650170447, -0.008977668364731128],
    [-0.004066386342107199, -0.9999890330121858, 0.0023234365646622014, 0.07557012320238939],
    [-0.00554870467502187, -0.0023008567036498766, -0.9999819588046867, -0.005545773942541918],
    [0.0, 0.0, 0.0, 1.0]])
# Frames are processed in sensor orientation (1280x720): u = v_upright, v = 719 - u_upright,
# so in normalised coordinates x = y_upright, y = -x_upright, i.e. p = A @ p_upright.
_A = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])


def _batch(seq: int | None):
    for seqs, name, intr, dist in _BATCHES:
        if seq in seqs:
            return name, intr, dist
    return None


def sequence_number(root: Path) -> int | None:
    """ADVIO's sequence number from the folder name (advio-15, ADVIO-15, ...)."""
    for part in reversed(Path(root).resolve().parts):
        m = re.fullmatch(r"advio[-_]?0*(\d+)", part, re.IGNORECASE)
        if m:
            return int(m.group(1))
    return None


def to_sensor_orientation(intr, dist) -> tuple[tuple[float, ...], list[float]]:
    """Upright (720x1280) intrinsics and radial-tangential distortion -> sensor orientation.

    With x = y_up, y = -x_up the radial terms stay; the tangential ones become
    p1 = -p2_up, p2 = p1_up, and the focal lengths swap."""
    fx, fy, cx, cy = intr
    k1, k2, p1, p2 = dist
    return (fy, fx, cy, 719.0 - cx), [k1, k2, -p2, p1]


def imu_from_camera() -> tuple[np.ndarray, np.ndarray]:
    """R_imu_cam, t_imu_cam for the camera in sensor orientation, from Kalibr's T_cam_imu."""
    R_ci, t_ci = _T_CAM_IMU[:3, :3], _T_CAM_IMU[:3, 3]
    R_ic_up = R_ci.T
    return R_ic_up @ _A.T, -R_ic_up @ t_ci


def looks_like_advio(root: Path) -> bool:
    ip = root / "iphone"
    return all((ip / n).is_file() for n in ("frames.mov", "frames.csv", "gyro.csv",
                                            "accelerometer.csv"))


def load_advio(root: Path) -> Recording:
    ip = Path(root) / "iphone"
    ld = lambda n: np.loadtxt(ip / n, delimiter=",", ndmin=2)  # noqa: E731
    frames, gyro, acc = ld("frames.csv"), ld("gyro.csv"), ld("accelerometer.csv")
    to_ns = lambda s: np.round(s * 1e9).astype(np.int64)  # noqa: E731
    # Accelerometer and gyro are sampled separately: interpolate acceleration at gyro times.
    inside = (gyro[:, 0] >= acc[0, 0]) & (gyro[:, 0] <= acc[-1, 0])
    gyro = gyro[inside]
    accel = np.stack([np.interp(gyro[:, 0], acc[:, 0], acc[:, k]) for k in (1, 2, 3)], axis=1)
    n = len(frames)
    seq = sequence_number(root)
    batch = _batch(seq)
    warnings: list[str] = []
    if batch is None:
        # Sequence unknown: the values used until 4 Dec 2026 (batch 13-17, no lens model).
        name, dist, Rt = None, None, (None, None)
        (fx, fy, cx, cy) = (1083.4, 1083.4, 643.31, 719.0 - 364.68)
        warnings.append("ADVIO sequence number not found in the folder name (expected "
                        "advio-NN): no lens distortion and no camera-IMU transform used.")
    else:
        name, intr, dist_up = batch
        (fx, fy, cx, cy), dist = to_sensor_orientation(intr, dist_up)
        Rt = imu_from_camera()
    rec = Recording(
        source="advio", root=Path(root), video=ip / "frames.mov",
        frame_t_ns=to_ns(frames[:, 0]), imu_t_ns=to_ns(gyro[:, 0]),
        gyro=gyro[:, 1:4].copy(), accel=accel,
        fx=np.full(n, fx), fy=np.full(n, fy), cx=np.full(n, cx), cy=np.full(n, cy),
        intrinsics_size=(1280, 720),
        lens_distortion=dist, R_imu_cam=Rt[0], t_imu_cam=Rt[1],
        calibration_source=None if name is None else f"ADVIO dataset calibration ({name})",
        import_warnings=warnings,
    )
    if name is not None:
        rec.notes.append(f"ADVIO sequence {seq}: intrinsics, lens distortion and camera-IMU "
                         f"transform from the dataset's {name}, rotated into sensor orientation")
    # Reference: ARKit, stamped like the frames. ADVIO's own ground truth (pure inertial
    # navigation tied to floor-plan fix points) is good over long distances but only metre-level
    # on short indoor loops: on sequence 15 ARKit itself is 0.93 m RMSE away from it.
    path = Path(root) / "iphone" / "arkit.csv"
    if path.is_file():
        p = np.loadtxt(path, delimiter=",", ndmin=2)  # t, xyz, qw qx qy qz
        rec.ref_poses = np.column_stack([p[:, 0] * 1e9, p[:, 1:4], p[:, 5:8], p[:, 4]])
        rec.notes.append("reference trajectory: ARKit poses shipped with ADVIO")
    return rec
