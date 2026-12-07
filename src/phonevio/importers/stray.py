"""Importer for Stray Scanner (iOS) sessions: rgb.mp4, odometry.csv, imu.csv, camera_matrix.csv.

Also the PhoneVIO app's recordings, which keep that layout. Since 5 Dec 2026 the app can record
with the camera alone (AVCaptureSession, no ARKit): such a recording has capture.json with
"source": "direct" and an odometry.csv without pose columns, so it has no reference trajectory.
docs/RECORDING_FORMAT.md describes both kinds file by file."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from ..recording import Recording
from ..video import first_frame_lost


def _video(root: Path) -> Path:
    """rgb.mp4, or the folder rgb.parts of a video the phonevio app left in pieces (their join
    failed or found no room; `video.iter_frames` and `video.probe` read it)."""
    if not (root / "rgb.mp4").is_file() and (root / "rgb.parts" / "index.csv").is_file():
        return root / "rgb.parts"
    return root / "rgb.mp4"


def looks_like_stray(root: Path) -> bool:
    return all((root / n).is_file() for n in ("odometry.csv", "imu.csv")) and _video(root).exists()


# The pose columns of odometry.csv: ARKit's camera pose (docs/RECORDING_FORMAT.md).
POSE_COLUMNS = ("x", "y", "z", "qx", "qy", "qz", "qw")
CAPTURE_FILE = "capture.json"


def read_capture(root: Path) -> dict | None:
    """capture.json of a recording made with the camera alone, None if there is none. Raises
    ValueError if the file is there but cannot be read."""
    path = Path(root) / CAPTURE_FILE
    if not path.is_file():
        return None
    try:
        info = json.loads(path.read_text())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"{CAPTURE_FILE} cannot be read: {e}") from e
    if not isinstance(info, dict):
        raise ValueError(f"{CAPTURE_FILE} is not a JSON object")
    return info


def _capture_facts(info: dict) -> tuple[list[str], list[str]]:
    """Notes and import warnings from capture.json: how the camera was set (keys in
    docs/RECORDING_FORMAT.md; every one is optional here, a recorder in another language may
    leave some out)."""
    get = lambda d, k: d.get(k) if isinstance(d, dict) else None
    dev, fmt = info.get("device") or {}, info.get("format") or {}
    settings, applied = info.get("settings") or {}, info.get("applied") or {}
    counts, rec = info.get("counts") or {}, info.get("recording") or {}
    notes, warnings = [], []
    where = f" ({get(dev, 'position')})" if get(dev, "position") else ""
    depth_fmt = get(fmt, "depth_format")
    if isinstance(depth_fmt, dict):
        depth = f"depth on ({get(depth_fmt, 'width')}x{get(depth_fmt, 'height')})"
    elif get(settings, "depth"):
        depth = "depth wanted but not recorded"
    else:
        depth = "depth off"
    notes.append(f"camera {get(dev, 'type') or '?'}{where}, format {get(fmt, 'width')}x"
                 f"{get(fmt, 'height')}@{get(fmt, 'frame_rate')} fps, {depth}")
    if rec:
        divider = get(rec, "fps_divider")
        notes.append(f"video {get(rec, 'video_width')}x{get(rec, 'video_height')}"
                     + (f", one camera frame in {divider} kept" if divider and divider != 1 else "")
                     + (f", {get(rec, 'frames_saved')} frames saved"
                        if get(rec, "frames_saved") else ""))
    focus = f"focus {get(settings, 'focus') or '?'}"
    if get(settings, "focus") == "manual":
        focus += f" (lens position {get(settings, 'lens_position')})"
    if get(applied, "focus_mode"):
        focus += f", applied {get(applied, 'focus_mode')}"
    exposure = f"exposure {get(settings, 'exposure') or '?'}"
    if get(settings, "exposure") == "manual":
        exposure += (f" ({get(settings, 'exposure_duration_s')} s, ISO "
                     f"{get(settings, 'iso')})")
    elif get(settings, "exposure") == "auto_capped":
        exposure += f" (longest {get(settings, 'max_exposure_s')} s)"
    if get(settings, "exposure_bias_ev"):
        exposure += f", bias {get(settings, 'exposure_bias_ev')} EV"
    if get(applied, "exposure_mode"):
        exposure += f", applied {get(applied, 'exposure_mode')}"
    balance = f"white balance {get(settings, 'white_balance') or '?'}"
    if get(applied, "white_balance_mode"):
        balance += f", applied {get(applied, 'white_balance_mode')}"
    notes.append(f"camera settings: {focus}; {exposure}; {balance}")
    for line in info.get("notes") or []:
        notes.append(f"capture: {line}")
    for key, what in (("frames_dropped_by_camera", "the camera dropped"),
                      ("frames_dropped_main_busy", "the app dropped (busy)")):
        n = get(counts, key)
        if isinstance(n, (int, float)) and n > 0:
            warnings.append(f"{what} {int(n)} frame(s) while the camera ran (capture.json "
                            f"counts.{key}; counted from the recording screen's start)")
    return notes, warnings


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
    """The pieces the phonevio app kept from before the record button (preroll/000, ...):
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
        if first_frame_lost(piece / "rgb.mp4"):
            t = t[1:]  # as in load_stray: the first row's picture cannot be decoded
            if len(t) == 0:
                continue
        pieces.append({
            "video": piece / "rgb.mp4",
            "frame_t_ns": np.round(t * 1e9).astype(np.int64),
            "imu_t_ns": np.round(imu["timestamp"] * 1e9).astype(np.int64),
            "gyro": np.stack([imu["alpha_x"], imu["alpha_y"], imu["alpha_z"]], axis=1),
            "accel": accel_factor * np.stack([imu["a_x"], imu["a_y"], imu["a_z"]], axis=1),
        })
    return pieces


# LiDAR depth, per frame number: depth/NNNNNN.png (16-bit millimetres, Stray Scanner and the
# phonevio app) or depth/NNNNNN.d16z (the same millimetres packed, phonevio app setting "Depth as
# compressed numbers"). The .d16z layout, all little endian: "P2VD", version 1, packing 1 (LZ4 raw
# block), filter 1, 2 bytes per value, width, height and packed size as uint32, then the packed
# bytes. Filter 1: per row, each value minus its left neighbour (mod 65536), all high bytes, then
# all low bytes. 0 means no depth.
DEPTH_SUFFIXES = (".png", ".d16z")


def _lz4_block(src: bytes, size: int) -> bytes:
    """Decodes one raw LZ4 block (no frame header) of `size` bytes; plain Python, no package."""
    out = bytearray()
    i, n = 0, len(src)
    while i < n:
        token = src[i]; i += 1
        lit = token >> 4
        if lit == 15:
            while True:
                b = src[i]; i += 1; lit += b
                if b != 255:
                    break
        out += src[i:i + lit]; i += lit
        if i >= n:
            break
        off = src[i] | (src[i + 1] << 8); i += 2
        ml = token & 15
        if ml == 15:
            while True:
                b = src[i]; i += 1; ml += b
                if b != 255:
                    break
        ml += 4
        if off == 0 or off > len(out) or i > n:
            raise ValueError("damaged LZ4 block")
        start = len(out) - off
        pattern = out[start:start + off]
        out += (pattern * (ml // off + 1))[:ml]
    if len(out) != size:
        raise ValueError(f"LZ4 block gave {len(out)} bytes, expected {size}")
    return bytes(out)


def read_depth_mm(path: Path) -> np.ndarray:
    """One depth picture as (H, W) uint16 millimetres, from a .png or a .d16z file."""
    path = Path(path)
    if path.suffix == ".d16z":
        data = path.read_bytes()
        if len(data) < 20 or data[:4] != b"P2VD":
            raise ValueError(f"{path} is not a packed depth file")
        version, packing, filt, per = data[4:8]
        if (version, packing, filt, per) != (1, 1, 1, 2):
            raise ValueError(f"{path}: unknown depth packing {version}/{packing}/{filt}/{per}")
        w, h, size = np.frombuffer(data[8:20], dtype="<u4").astype(int)
        if len(data) < 20 + size:
            raise ValueError(f"{path} is cut short")
        try:
            raw = _lz4_block(data[20:20 + size], 2 * w * h)
        except IndexError as e:   # a length that runs past the end
            raise ValueError(f"{path}: damaged LZ4 block") from e
        planes = np.frombuffer(raw, dtype=np.uint8)
        steps = (planes[:w * h].astype(np.uint16) << 8) | planes[w * h:]
        # running sum along each row, wrapping as the phone's 16-bit arithmetic does
        return np.cumsum(steps.reshape(h, w), axis=1, dtype=np.uint16)
    import cv2
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None or img.dtype != np.uint16:
        raise ValueError(f"{path} is not a 16-bit depth picture")
    return img


def depth_frames(root: Path) -> dict[int, Path]:
    """The recording's depth pictures by frame number (either format; .d16z wins if both)."""
    folder = Path(root) / "depth"
    found: dict[int, Path] = {}
    if folder.is_dir():
        for suffix in DEPTH_SUFFIXES:
            for f in folder.glob("*" + suffix):
                if f.stem.isdigit():
                    found[int(f.stem)] = f
    return dict(sorted(found.items()))


def load_stray(root: Path, preroll: bool = False) -> Recording:
    root = Path(root)
    odo = _read_dict_csv(root / "odometry.csv")
    imu = _read_dict_csv(root / "imu.csv")
    # ARKit's poses only if odometry.csv has all their columns and the recording was not made
    # with the camera alone (capture.json "source": "direct"; its odometry.csv has no poses).
    # Nothing else stands in for them: without both there is no reference trajectory.
    capture_error = None
    try:
        capture = read_capture(root)
    except ValueError as e:
        capture, capture_error = None, str(e)
    direct = capture is not None and capture.get("source") == "direct"
    has_poses = all(k in odo for k in POSE_COLUMNS) and not direct
    to_ns = lambda s: np.round(s * 1e9).astype(np.int64)

    frame_t = to_ns(odo["timestamp"])
    # The frames that can be decoded. Recorders before 2 Dec 2026 (and Stray Scanner itself)
    # lose the video's first frame, so the k-th picture belongs to row k + 1: the first row is
    # left out of everything that is per picture. ARKit's poses keep all rows (they carry
    # their own times).
    video = _video(root)
    lost = first_frame_lost(video) and len(frame_t) > 1   # never for pieces (they start at 0)
    pose_t = frame_t
    if lost:
        frame_t = frame_t[1:]
    per_frame = lambda a: a[1:] if lost else a
    accel = np.stack([imu["a_x"], imu["a_y"], imu["a_z"]], axis=1)
    notes, warnings = [], []
    if capture_error is not None:
        warnings.append(capture_error)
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
        # phonevio recorder: both sensors with their own timestamps. The gyroscope sets the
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
        source="phonevio-direct" if direct else "stray", root=root, video=video,
        frame_t_ns=frame_t, imu_t_ns=imu_t, gyro=gyro,
        accel=accel, notes=notes, import_warnings=warnings,
        ref_poses=np.column_stack(
            [pose_t.astype(np.float64)] + [odo[k] for k in POSE_COLUMNS]
        ) if has_poses else None,
    )
    if video.is_dir():
        rec.notes.append("the video is in pieces (rgb.parts: the app's join into rgb.mp4 failed or "
                         "found no room); each picture is read with its own row")
    if lost:
        rec.notes.append("the video's first frame cannot be decoded (it was written before the "
                         "video's start): the first row of odometry.csv has no picture and is "
                         "left out, so that every picture has its own timestamp")
    if "fx" in odo:
        rec.fx, rec.fy, rec.cx, rec.cy = (per_frame(odo[k]) for k in ("fx", "fy", "cx", "cy"))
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
        if len(fr.get("exposure_duration", ())) == len(pose_t):
            rec.exposure_ns = np.round(per_frame(fr["exposure_duration"]) * 1e9)
    # Recordings made with the camera alone carry each picture's exposure, ISO and lens
    # position in odometry.csv (empty, so NaN, where the camera did not say).
    if "exposure_s" in odo:
        rec.exposure_ns = np.round(per_frame(odo["exposure_s"]) * 1e9)
    if "iso" in odo:
        rec.iso = per_frame(odo["iso"])
    if "lens_position" in odo:
        lens = per_frame(odo["lens_position"])
        lens = lens[np.isfinite(lens)]
        if len(lens) and float(lens.max() - lens.min()) > 0.01:
            # Not a focus distance (the lens position has no unit), so not focus_distance.
            rec.notes.append(f"lens position moved from {lens.min():.3f} to {lens.max():.3f} "
                             "(0 to 1) during the recording: focus moved, the focal length "
                             "may change with it")
    if (root / "device.json").is_file():
        dev = json.loads((root / "device.json").read_text())
        rec.notes.append(f"device {dev.get('model', '?')}, {dev.get('system', '')} "
                         f"{dev.get('system_version', '')}, video {dev.get('video_width')}x"
                         f"{dev.get('video_height')} at {dev.get('video_fps')} fps, autofocus "
                         f"{'on' if dev.get('autofocus') else 'off'}")
    if capture is not None:
        facts, problems = _capture_facts(capture)
        rec.notes += facts
        rec.import_warnings += problems
    if has_poses:
        rec.notes.append("Stray Scanner: ARKit poses available as reference trajectory")
    elif direct:
        rec.notes.append("recorded without ARKit (capture.json): no reference trajectory")
    else:
        rec.notes.append("odometry.csv has no ARKit poses: no reference trajectory")
    if preroll:
        rec.preroll = _load_preroll(root, float(odo["timestamp"][0]),
                                    -9.80665 if 0.5 < mag < 2.0 else 1.0)
        if rec.preroll:
            span = (rec.frame_t_ns[0] - rec.preroll[0]["frame_t_ns"][0]) * 1e-9
            rec.notes.append(f"{len(rec.preroll)} piece(s) from before the record button "
                             f"({span:.1f} s) go in first; results start with the recording")
    return rec
