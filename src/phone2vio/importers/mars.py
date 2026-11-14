"""Importers for MARS Logger sessions. The app changed formats over time; all are read by
column name, so they share one code path where possible.

Android (legacy <= v2.0)  movie.mp4, frame_timestamps.txt, movie_metadata.csv, gyro_accel.csv,
                          edge_epochs.txt; timestamps in integer nanoseconds
Android (2025+)           same files, timestamps in seconds, extra metadata columns
iOS (legacy Objective-C)  movie_metadata.csv, gyro_accel.csv; video in the Photos library
iOS (2026 Swift/ARKit)    camera.mov, frames.csv (ARKit pose + intrinsics), imu.csv (Core Motion
                          device motion: user acceleration and gravity in g)
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..recording import Recording

VIDEO_SUFFIXES = (".mp4", ".mov", ".m4v")
G0 = 9.80665


def looks_like_mars(root: Path) -> bool:
    legacy = (root / "gyro_accel.csv").is_file() and (root / "movie_metadata.csv").is_file()
    return legacy or looks_like_mars_arkit(root)


def looks_like_mars_arkit(root: Path) -> bool:
    return (root / "frames.csv").is_file() and (root / "imu.csv").is_file()


class Table:
    """A csv file with a header row, kept as strings until a column is requested."""

    def __init__(self, path: Path):
        self.path = path
        self.header: list[str] = []
        rows: list[list[str]] = []
        with open(path, "r", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = [p.strip() for p in line.split(",")]
                if not self.header and not _is_number(parts[0]):
                    self.header = parts
                    continue
                rows.append(parts)
        if not rows:
            raise ValueError(f"{path} has no data rows. Was the recording stopped properly?")
        # A recording cut off mid-write leaves a short last line.
        width = max(set(map(len, rows)), key=[len(r) for r in rows].count)
        self.n_truncated = sum(len(r) < width for r in rows)
        self.rows = [r for r in rows if len(r) >= width]
        self.width = width

    def find(self, *needles: str) -> int | None:
        for i, h in enumerate(self.header):
            hl = h.lower()
            if all(n in hl for n in needles):
                return i
        return None

    def col(self, idx: int | None) -> np.ndarray | None:
        if idx is None or idx >= self.width:
            return None
        return np.array([_to_float(r[idx]) for r in self.rows], dtype=np.float64)

    def named(self, *needles: str) -> np.ndarray | None:
        return self.col(self.find(*needles))

    def time_ns(self, idx: int = 0) -> np.ndarray:
        """Timestamps as int64 ns, whatever unit the file uses."""
        name = self.header[idx].lower() if self.header else ""
        raw = [r[idx] for r in self.rows]
        if "nanosec" in name or (not name and all(s.lstrip("-").isdigit() for s in raw[:50])):
            return np.array([int(float(s)) if "." in s or "e" in s.lower() else int(s)
                             for s in raw], dtype=np.int64)
        if "sec" in name or "_s" in name or not name:
            return np.round(np.array([float(s) for s in raw]) * 1e9).astype(np.int64)
        raise ValueError(f"{self.path.name}: cannot tell the time unit of column '{name}'.")


def _is_number(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


def _to_float(s: str) -> float:
    try:
        return float(s)
    except ValueError:
        return np.nan


def _find_video(root: Path) -> Path:
    cands = sorted(p for p in root.iterdir()
                   if p.suffix.lower() in VIDEO_SUFFIXES and not p.name.startswith("."))
    if not cands:
        raise FileNotFoundError(
            f"No video file in {root}. The legacy iOS MARS Logger saves the video to the Photos "
            "library: export the *unmodified original* and copy it into this folder."
        )
    if len(cands) > 1:
        named = [p for p in cands if p.stem.lower() in ("movie", "camera")]
        if len(named) == 1:
            return named[0]
        raise FileExistsError(
            f"Several videos in {root}: {[p.name for p in cands]}. Keep exactly one per session."
        )
    return cands[0]


def _android_clock_offset_ns(root: Path) -> tuple[int | None, str]:
    """Parse edge_epochs.txt -> (offset to add to camera timestamps or None, description).

    The app samples elapsedRealtimeNanos() (IMU clock) and nanoTime() (camera clock when the
    timestamp source is not REALTIME) at start and stop of the recording.
    """
    path = root / "edge_epochs.txt"
    if not path.is_file():
        return None, "edge_epochs.txt missing; camera timestamp source unknown"
    text = path.read_text(errors="replace")
    realtime = "is SENSOR_INFO_TIMESTAMP_SOURCE_REALTIME" in text
    diffs = []
    for line in text.splitlines():
        parts = line.split()
        if line.startswith("#") or len(parts) < 3:
            continue
        if all(_is_number(p) for p in parts[:3]):
            diffs.append(float(parts[2]))
    if realtime:
        return None, "camera timestamp source REALTIME (same clock as the IMU)"
    if not diffs:
        return None, "camera timestamp source is not REALTIME and no clock samples were recorded"
    d = float(np.mean(diffs))
    d_ns = d if abs(d) > 1e3 or d == 0 else d * 1e9  # newer app versions write seconds
    return int(round(d_ns)), (
        "camera timestamp source is NOT REALTIME; camera clock assumed CLOCK_MONOTONIC, "
        f"{d_ns * 1e-6:.3f} ms behind the IMU clock (edge_epochs.txt)"
    )


def _load_csv_generation(root: Path) -> Recording:
    """Android (both generations) and legacy iOS."""
    video = _find_video(root)
    imu = Table(root / "gyro_accel.csv")
    meta = Table(root / "movie_metadata.csv")
    is_android = (root / "frame_timestamps.txt").is_file() or meta.find("readout") is not None
    cols = [imu.named(k) for k in ("gx", "gy", "gz", "ax", "ay", "az")]
    if any(c is None for c in cols):  # header missing: fixed legacy layout
        cols = [imu.col(i) for i in range(1, 7)]
    gyro, accel = np.stack(cols[:3], axis=1), np.stack(cols[3:], axis=1)
    meta_t = meta.time_ns()
    warnings: list[str] = []
    for tbl in (imu, meta):
        if tbl.n_truncated:
            warnings.append(f"{tbl.path.name}: {tbl.n_truncated} incomplete line(s) ignored.")

    if not is_android:
        rec = Recording(
            source="mars-ios", root=root, video=video, frame_t_ns=meta_t,
            imu_t_ns=imu.time_ns(), gyro=gyro, accel=accel,
            fx=meta.named("fx"), fy=meta.named("fy"), cx=meta.named("cx"), cy=meta.named("cy"),
            exposure_ns=meta.named("exposure"),
        )
        rec.notes.append("legacy iOS app: frame and Core Motion timestamps are time since boot")
        rec.import_warnings = warnings
        return rec

    ft_path = root / "frame_timestamps.txt"
    if ft_path.is_file():
        frame_t = Table(ft_path).time_ns()
    else:
        frame_t = meta_t.copy()
        warnings.append("frame_timestamps.txt missing; using movie_metadata.csv timestamps, "
                        "which may not match the encoded frames one to one.")
    # Metadata rows are matched to encoded frames by timestamp (nearest, within 1 ms).
    order = np.argsort(meta_t, kind="stable")
    mt = meta_t[order]
    j = np.clip(np.searchsorted(mt, frame_t), 1, len(mt) - 1)
    j = np.where(np.abs(mt[j - 1] - frame_t) <= np.abs(mt[j] - frame_t), j - 1, j)
    unmatched = int((np.abs(mt[j] - frame_t) > 1_000_000).sum())
    if unmatched:
        warnings.append(f"{unmatched} of {len(frame_t)} frames have no metadata row; their "
                        "exposure/readout values are taken from a neighbour.")
    pick = lambda *names: None if meta.named(*names) is None else meta.named(*names)[order][j]
    rec = Recording(
        source="mars-android", root=root, video=video, frame_t_ns=frame_t,
        imu_t_ns=imu.time_ns(), gyro=gyro, accel=accel,
        fx=pick("fx"), fy=pick("fy"), exposure_ns=pick("exposure"), readout_ns=pick("readout"),
        iso=pick("iso"), focus_distance=pick("focus distance"),
        frame_time_reference="exposure_start",
    )
    ow, oh = pick("camera output width"), pick("camera output height")
    if ow is not None and oh is not None:
        rec.intrinsics_size = (int(np.median(ow)), int(np.median(oh)))
    facing = pick("lens facing")
    if facing is not None and np.median(facing) == 0:  # CameraMetadata.LENS_FACING_FRONT
        warnings.append("Recorded with the front camera; the nominal extrinsics are for the "
                        "rear camera. Use the rotation from `phone2vio selfcalib`.")
    offset, desc = _android_clock_offset_ns(root)
    rec.notes.append(desc)
    if offset is not None:
        rec.frame_t_ns = rec.frame_t_ns + offset
        rec.notes.append("camera timestamps shifted onto the IMU clock")
    rec.import_warnings = warnings
    return rec


def _load_arkit_generation(root: Path) -> Recording:
    """2026 Swift app: one ARSession provides image, pose and intrinsics per frame."""
    video = _find_video(root)
    fr, mo = Table(root / "frames.csv"), Table(root / "imu.csv")
    need = lambda t, *n: _require(t, *n)
    ua = np.stack([need(mo, f"user_acceleration_{a}") for a in "xyz"], axis=1)
    grav = np.stack([need(mo, f"gravity_{a}") for a in "xyz"], axis=1)
    gyro = np.stack([need(mo, f"rotation_rate_{a}") for a in "xyz"], axis=1)
    # Core Motion reports acceleration in g with the opposite sign of specific force
    # (a phone lying screen-up reads z = -1 g; Android and VIO conventions expect +9.81).
    accel = -(ua + grav) * G0
    frame_t = fr.time_ns()
    T = np.stack([need(fr, f"transform_m{r}{c}") for r in range(4) for c in range(4)],
                 axis=1).reshape(-1, 4, 4)  # header mRC = row R, column C
    from scipy.spatial.transform import Rotation
    quat = Rotation.from_matrix(T[:, :3, :3]).as_quat()
    rec = Recording(
        source="mars-ios-arkit", root=root, video=video, frame_t_ns=frame_t,
        imu_t_ns=mo.time_ns(), gyro=gyro, accel=accel,
        fx=need(fr, "intrinsics_m00"), fy=need(fr, "intrinsics_m11"),
        cx=need(fr, "intrinsics_m02"), cy=need(fr, "intrinsics_m12"),
        ref_poses=np.column_stack([frame_t.astype(np.float64), T[:, :3, 3], quat]),
    )
    w, h = fr.named("image_width"), fr.named("image_height")
    if w is not None and h is not None:
        rec.intrinsics_size = (int(np.median(w)), int(np.median(h)))
    state_idx = fr.find("tracking_state")
    if state_idx is not None:
        states = [r[state_idx].lower() for r in fr.rows]
        bad = sum("normal" not in s for s in states)
        if bad > 0.1 * len(states):
            rec.import_warnings.append(
                f"ARKit tracking was not 'normal' in {bad} of {len(states)} frames; the "
                "reference trajectory is unreliable there.")
    rec.notes += [
        "ARKit app generation: ARKit poses available as reference trajectory",
        "IMU is Core Motion *device motion* (bias-compensated gyro; acceleration rebuilt as "
        "-(user + gravity) * 9.80665), not raw sensor output",
        "ARKit controls focus and exposure; exposure time and readout time are not logged",
    ]
    return rec


def _require(tbl: Table, *needles: str) -> np.ndarray:
    col = tbl.named(*needles)
    if col is None:
        raise ValueError(f"{tbl.path.name}: column matching {needles} not found. Header: "
                         f"{tbl.header[:8]}... The app version may be newer than this importer.")
    return col


def load_mars(root: Path) -> Recording:
    root = Path(root)
    if looks_like_mars_arkit(root) and not (root / "gyro_accel.csv").is_file():
        return _load_arkit_generation(root)
    return _load_csv_generation(root)
