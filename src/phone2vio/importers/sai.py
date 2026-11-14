"""Importer for Spectacular Rec (iOS and Android) recordings.

Format (https://github.com/SpectacularAI/docs/blob/main/other/DATA_FORMAT.md): a folder with
data.jsonl, one video (data.mov / data.mp4 / data.mkv) and calibration.json. data.jsonl has
one JSON object per line: IMU samples ({"sensor": {"type", "values"}, "time"}) in m/s^2 and
rad/s, and one {"frames": [...], "number", "time"} line per video frame, all on one clock in
seconds. Accelerometer and gyroscope samples carry their own timestamps.

Checked against real iPhone 15 Pro recordings (Zenodo 10848124) on 12 Nov 2026.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..recording import Recording

VIDEO_NAMES = ("data.mov", "data.mp4", "data.mkv", "data.avi")


def _video(root: Path) -> Path | None:
    return next((root / n for n in VIDEO_NAMES if (root / n).is_file()), None)


def looks_like_sai(root: Path) -> bool:
    return (root / "data.jsonl").is_file() and _video(root) is not None


def load_sai(root: Path) -> Recording:
    root = Path(root)
    acc_t, acc, gyr_t, gyr = [], [], [], []
    f_t, fx, fy, cx, cy, expo = [], [], [], [], [], []
    bad = 0
    with open(root / "data.jsonl") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                bad += 1
                continue
            if "sensor" in d:
                kind, v = d["sensor"].get("type"), d["sensor"].get("values")
                if kind == "accelerometer":
                    acc_t.append(d["time"]); acc.append(v)
                elif kind == "gyroscope":
                    gyr_t.append(d["time"]); gyr.append(v)
            elif "frames" in d and d["frames"]:
                cam = next((f for f in d["frames"] if f.get("cameraInd", 0) == 0), d["frames"][0])
                k = cam.get("calibration") or cam.get("cameraParameters") or {}
                f_t.append(d["time"])
                fx.append(k.get("focalLengthX", np.nan)); fy.append(k.get("focalLengthY", np.nan))
                cx.append(k.get("principalPointX", np.nan))
                cy.append(k.get("principalPointY", np.nan))
                expo.append(cam.get("exposureTimeSeconds", np.nan))
    if len(f_t) < 2:
        raise ValueError(f"{root / 'data.jsonl'} lists fewer than two video frames.")
    if len(gyr_t) < 2 or len(acc_t) < 2:
        raise ValueError(f"{root / 'data.jsonl'} contains no accelerometer or gyroscope data.")

    acc_t, gyr_t = np.array(acc_t), np.array(gyr_t)
    acc, gyr = np.array(acc, dtype=np.float64), np.array(gyr, dtype=np.float64)
    order = np.argsort(acc_t, kind="stable")
    acc_t, acc = acc_t[order], acc[order]
    order = np.argsort(gyr_t, kind="stable")
    gyr_t, gyr = gyr_t[order], gyr[order]
    # One IMU row needs both sensors at one time: accelerometer interpolated to gyro stamps.
    inside = (gyr_t >= acc_t[0]) & (gyr_t <= acc_t[-1])
    gyr_t, gyr = gyr_t[inside], gyr[inside]
    accel = np.stack([np.interp(gyr_t, acc_t, acc[:, k]) for k in range(3)], axis=1)

    to_ns = lambda s: np.round(np.asarray(s) * 1e9).astype(np.int64)
    rec = Recording(source="spectacular-rec", root=root, video=_video(root),
                    frame_t_ns=to_ns(f_t), imu_t_ns=to_ns(gyr_t), gyro=gyr, accel=accel)
    rec.notes.append("accelerometer interpolated onto the gyroscope timestamps")
    if np.isfinite(fx).any():
        rec.fx, rec.fy = np.array(fx), np.array(fy)
        rec.cx, rec.cy = np.array(cx), np.array(cy)
    if np.isfinite(expo).any():
        rec.exposure_ns = np.array(expo) * 1e9
    calib = root / "calibration.json"
    if calib.is_file():
        try:
            c0 = json.loads(calib.read_text())["cameras"][0]
            if "imageWidth" in c0 and "imageHeight" in c0:
                rec.intrinsics_size = (int(c0["imageWidth"]), int(c0["imageHeight"]))
            if rec.fx is None and "focalLengthX" in c0:
                n = len(f_t)
                rec.fx, rec.fy = np.full(n, c0["focalLengthX"]), np.full(n, c0["focalLengthY"])
                rec.cx = np.full(n, c0.get("principalPointX", np.nan))
                rec.cy = np.full(n, c0.get("principalPointY", np.nan))
        except (json.JSONDecodeError, KeyError, IndexError, TypeError):
            rec.import_warnings.append("calibration.json is unreadable; using per-frame values.")
    meta = root / "metadata.json"
    if meta.is_file():
        try:
            m = json.loads(meta.read_text())
            rec.notes.append(f"device {m.get('device_model', '?')} ({m.get('platform', '?')})")
        except json.JSONDecodeError:
            pass
    if bad:
        rec.import_warnings.append(f"{bad} unreadable lines in data.jsonl were skipped.")
    return rec
