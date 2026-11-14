"""Importer for the public ADVIO dataset (iPhone 6s, with ground truth).

Not a recording app, but a real rolling-shutter phone dataset with a reference trajectory,
which makes it the regression test for the whole pipeline.
Layout: <seq>/iphone/{frames.mov,frames.csv,accelerometer.csv,gyro.csv,arkit.csv},
        <seq>/ground-truth/pose.csv
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..recording import Recording

# ADVIO's published calibration is for the upright 720x1280 image. Frames are processed in
# sensor orientation (1280x720), so the principal point is rotated back accordingly.
_F, _CX_PORTRAIT, _CY_PORTRAIT = 1083.4, 364.68, 643.31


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
    rec = Recording(
        source="advio", root=Path(root), video=ip / "frames.mov",
        frame_t_ns=to_ns(frames[:, 0]), imu_t_ns=to_ns(gyro[:, 0]),
        gyro=gyro[:, 1:4].copy(), accel=accel,
        fx=np.full(n, _F), fy=np.full(n, _F),
        cx=np.full(n, _CY_PORTRAIT), cy=np.full(n, 719.0 - _CX_PORTRAIT),
        intrinsics_size=(1280, 720),
    )
    rec.notes.append("ADVIO: intrinsics from the dataset's calibration file, rotated into "
                     "sensor orientation")
    # Reference: ARKit, stamped like the frames. ADVIO's own ground truth (pure inertial
    # navigation tied to floor-plan fix points) is good over long distances but only metre-level
    # on short indoor loops: on sequence 15 ARKit itself is 0.93 m RMSE away from it.
    path = Path(root) / "iphone" / "arkit.csv"
    if path.is_file():
        p = np.loadtxt(path, delimiter=",", ndmin=2)  # t, xyz, qw qx qy qz
        rec.ref_poses = np.column_stack([p[:, 0] * 1e9, p[:, 1:4], p[:, 5:8], p[:, 4]])
        rec.notes.append("reference trajectory: ARKit poses shipped with ADVIO")
    return rec
