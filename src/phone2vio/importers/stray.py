"""Importer for Stray Scanner (iOS) sessions: rgb.mp4, odometry.csv, imu.csv, camera_matrix.csv."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from ..recording import Recording


def looks_like_stray(root: Path) -> bool:
    return all((root / n).is_file() for n in ("rgb.mp4", "odometry.csv", "imu.csv"))


def _read_dict_csv(path: Path) -> dict[str, np.ndarray]:
    with open(path, newline="") as fh:
        reader = csv.reader(fh)
        header = [h.strip() for h in next(reader)]
        cols: list[list[float]] = [[] for _ in header]
        for row in reader:
            if len(row) < len(header):
                continue
            for i, v in enumerate(row[: len(header)]):
                v = v.strip()
                try:
                    cols[i].append(float(v) if v else np.nan)
                except ValueError:
                    cols[i].append(np.nan)
    return {h: np.array(c, dtype=np.float64) for h, c in zip(header, cols)}


def _load_preroll(root: Path, first_frame_s: float, accel_factor: float) -> list[dict]:
    """The pieces the phone2vio app kept from before the record button (preroll/000, ...):
    each like a small recording (rgb.mp4, odometry.csv, imu.csv) with a smaller video."""
    pieces = []
    folder = root / "preroll"
    if not folder.is_dir():
        return pieces
    for piece in sorted(p for p in folder.iterdir() if p.is_dir()):
        if not all((piece / n).is_file() for n in ("rgb.mp4", "odometry.csv", "imu.csv")):
            continue
        odo, imu = _read_dict_csv(piece / "odometry.csv"), _read_dict_csv(piece / "imu.csv")
        t = odo.get("timestamp", np.array([]))
        if len(t) == 0 or t[0] >= first_frame_s or len(imu.get("timestamp", ())) == 0:
            continue
        pieces.append({
            "video": piece / "rgb.mp4",
            "frame_t_ns": np.round(t * 1e9).astype(np.int64),
            "imu_t_ns": np.round(imu["timestamp"] * 1e9).astype(np.int64),
            "gyro": np.stack([imu["alpha_x"], imu["alpha_y"], imu["alpha_z"]], axis=1),
            "accel": accel_factor * np.stack([imu["a_x"], imu["a_y"], imu["a_z"]], axis=1),
        })
    return pieces


def load_stray(root: Path, preroll: bool = False) -> Recording:
    root = Path(root)
    odo = _read_dict_csv(root / "odometry.csv")
    imu = _read_dict_csv(root / "imu.csv")
    to_ns = lambda s: np.round(s * 1e9).astype(np.int64)

    frame_t = to_ns(odo["timestamp"])
    accel = np.stack([imu["a_x"], imu["a_y"], imu["a_z"]], axis=1)
    notes, warnings = [], []
    # The app writes CMAccelerometerData unchanged (source checked 12 Nov 2026): unit g, and
    # Core Motion's sign, which is minus the specific force (lying face up reads z = -1).
    mag = float(np.median(np.linalg.norm(accel, axis=1))) if len(accel) else 0.0
    if 0.5 < mag < 2.0:
        accel = -accel * 9.80665
        notes.append("accelerometer converted from Core Motion g to specific force in m/s^2")
    else:
        warnings.append(f"Accelerometer magnitude is {mag:.2f}; expected about 1 (unit g) from "
                        "Stray Scanner. Values are used unchanged.")
    imu_t = to_ns(imu["timestamp"])
    gyro = np.stack([imu["alpha_x"], imu["alpha_y"], imu["alpha_z"]], axis=1)
    if (root / "gyro.csv").is_file() and (root / "accel.csv").is_file():
        # phone2vio recorder: both sensors with their own timestamps. The gyroscope sets the
        # IMU timeline (time offset and rolling shutter depend on it); the accelerometer is
        # interpolated onto it.
        g, a = _read_dict_csv(root / "gyro.csv"), _read_dict_csv(root / "accel.csv")
        if len(g["timestamp"]) > 1 and len(a["timestamp"]) > 1:
            factor = -9.80665 if 0.5 < mag < 2.0 else 1.0
            imu_t = to_ns(g["timestamp"])
            gyro = np.stack([g["x"], g["y"], g["z"]], axis=1)
            accel = factor * np.stack(
                [np.interp(g["timestamp"], a["timestamp"], a[k]) for k in "xyz"], axis=1)
            notes.append("gyroscope and accelerometer read from gyro.csv and accel.csv (own "
                         "timestamps); accelerometer interpolated onto the gyroscope times")
    else:
        # Each row pairs the latest accelerometer and gyroscope sample under one timestamp,
        # so one of the two is up to a sample period old.
        notes.append("accelerometer and gyroscope share one timestamp per row (app pairs the "
                     "latest samples); up to one sample period of misalignment")
    rec = Recording(
        source="stray", root=root, video=root / "rgb.mp4",
        frame_t_ns=frame_t, imu_t_ns=imu_t, gyro=gyro,
        accel=accel, notes=notes, import_warnings=warnings,
        ref_poses=np.column_stack(
            [frame_t.astype(np.float64)] + [odo[k] for k in ("x", "y", "z", "qx", "qy", "qz", "qw")]
        ),
    )
    if "fx" in odo:
        rec.fx, rec.fy, rec.cx, rec.cy = odo["fx"], odo["fy"], odo["cx"], odo["cy"]
    elif (root / "camera_matrix.csv").is_file():
        K = np.loadtxt(root / "camera_matrix.csv", delimiter=",")
        n = len(frame_t)
        rec.fx, rec.fy = np.full(n, K[0, 0]), np.full(n, K[1, 1])
        rec.cx, rec.cy = np.full(n, K[0, 2]), np.full(n, K[1, 2])
        rec.import_warnings.append(
            "No per-frame intrinsics in odometry.csv (old app version); using camera_matrix.csv."
        )
    if (root / "frames.csv").is_file():
        fr = _read_dict_csv(root / "frames.csv")
        if len(fr.get("exposure_duration", ())) == len(frame_t):
            rec.exposure_ns = np.round(fr["exposure_duration"] * 1e9)
    if (root / "device.json").is_file():
        dev = json.loads((root / "device.json").read_text())
        rec.notes.append(f"device {dev.get('model', '?')}, {dev.get('system', '')} "
                         f"{dev.get('system_version', '')}, video {dev.get('video_width')}x"
                         f"{dev.get('video_height')} at {dev.get('video_fps')} fps, autofocus "
                         f"{'on' if dev.get('autofocus') else 'off'}")
    rec.notes.append("Stray Scanner: ARKit poses available as reference trajectory")
    if preroll:
        rec.preroll = _load_preroll(root, float(odo["timestamp"][0]),
                                    -9.80665 if 0.5 < mag < 2.0 else 1.0)
        if rec.preroll:
            span = (rec.frame_t_ns[0] - rec.preroll[0]["frame_t_ns"][0]) * 1e-9
            rec.notes.append(f"{len(rec.preroll)} piece(s) from before the record button "
                             f"({span:.1f} s) go in first; results start with the recording")
    return rec
