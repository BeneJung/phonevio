"""Video access. Frames are always returned in *sensor* orientation.

OpenCV applies the container's rotation tag by default. Phone intrinsics and the nominal
camera-IMU extrinsics are defined in the sensor frame, so auto-rotation is switched off here
and the rotation tag is only reported.
"""

from __future__ import annotations

import json
import shutil
import struct
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass
class VideoInfo:
    width: int  # sensor orientation, i.e. as decoded without auto-rotation
    height: int
    n_frames: int
    fps: float
    rotation_tag: int  # degrees, from container metadata (0 if absent)
    codec: str
    frame_count_exact: bool  # True if counted by ffprobe, False if from the container header


def _open(path: Path) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise OSError(f"Cannot open video {path}. Is the file complete and a supported codec?")
    cap.set(cv2.CAP_PROP_ORIENTATION_AUTO, 0)
    return cap


def _boxes(fh, start: int, end: int) -> Iterator[tuple[bytes, int, int]]:
    """The boxes of an MP4 file between two offsets: (type, start of content, end)."""
    pos = start
    while pos + 8 <= end:
        fh.seek(pos)
        size, kind = struct.unpack(">I4s", fh.read(8))
        head = 8
        if size == 1:
            size, head = struct.unpack(">Q", fh.read(8))[0], 16
        elif size == 0:
            size = end - pos
        if size < head:
            return
        yield kind, pos + head, min(pos + size, end)
        pos += size


def first_frame_lost(path: Path) -> bool:
    """True if OpenCV and ffmpeg do not return the first frame of the video because it
    starts before the presentation does.

    Stray Scanner, and the phonevio app before 2 Dec 2026, give the first frame the time
    -1/60 s while the video starts at 0: the file's edit list then begins 1/60 s into the
    track, ffprobe shows the first packet at a negative time, and ffmpeg (so OpenCV) leaves
    its frame out. The k-th decoded frame is then the (k+1)-th that was recorded
    (docs/OWN_VIO.md, "Every picture one frame late"). Told from the file alone: the first
    video track's edit list starts after the time at which its first frame is shown. A file
    with reordered frames whose edit list only skips the reordering delay is not affected.
    """
    try:
        with open(path, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            for kind, a, b in _boxes(fh, 0, size):
                if kind != b"moov":
                    continue
                for kind2, a2, b2 in _boxes(fh, a, b):
                    if kind2 != b"trak":
                        continue
                    fh.seek(a2)
                    trak = fh.read(b2 - a2)
                    if b"vide" not in trak:
                        continue
                    at = trak.find(b"elst")
                    if at < 0:
                        return False
                    shown = 0  # when the first frame is shown: its offset in `ctts`, if any
                    ct = trak.find(b"ctts")
                    if ct >= 0 and struct.unpack(">I", trak[ct + 8:ct + 12])[0] >= 1:
                        shown = struct.unpack(">i", trak[ct + 16:ct + 20])[0]
                    version = trak[at + 4]
                    count = struct.unpack(">I", trak[at + 8:at + 12])[0]
                    if count < 1:
                        return False
                    if version == 1:
                        media_time = struct.unpack(">q", trak[at + 20:at + 28])[0]
                    else:
                        media_time = struct.unpack(">i", trak[at + 16:at + 20])[0]
                    return media_time > shown
    except (OSError, struct.error, IndexError):
        pass
    return False


# A video left in pieces by the phonevio app ("Video in pieces", when their join into rgb.mp4
# failed for good or found no room): a folder rgb.parts with NNNNNN.mp4 and index.csv (piece,
# first_frame, frames, first_pts_60, first_time, last_time). Picture k of a piece belongs to row
# first_frame + k of odometry.csv; a piece that cannot be read leaves its rows without pictures.
# `probe` and `iter_frames` take such a folder in place of a file.


def video_pieces(folder: Path) -> list[tuple[Path, int, int]]:
    """The pieces of a pieces folder in order: (file, first frame, frames); none without pictures."""
    out = []
    index = Path(folder) / "index.csv"
    if not index.is_file():
        return out
    for line in index.read_text().splitlines()[1:]:
        cells = [c.strip() for c in line.split(",")]
        if len(cells) < 3 or not all(c.lstrip("-").isdigit() for c in cells[:3]):
            continue
        piece, first, frames = (int(c) for c in cells[:3])
        if frames > 0:
            out.append((Path(folder) / f"{piece:06d}.mp4", first, frames))
    return out


def probe(path: Path) -> VideoInfo:
    path = Path(path)
    if path.is_dir():
        pieces = [p for p in video_pieces(path) if p[0].is_file()]
        if not pieces:
            raise OSError(f"Cannot open video {path}: no piece listed in its index.csv")
        first = probe(pieces[0][0])
        n = max(f + k for _, f, k in pieces)  # rows up to the last picture
        return VideoInfo(first.width, first.height, n, first.fps, first.rotation_tag, first.codec, True)
    cap = _open(path)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    rot = int(cap.get(cv2.CAP_PROP_ORIENTATION_META) or 0)
    fourcc = int(cap.get(cv2.CAP_PROP_FOURCC))
    codec = "".join(chr((fourcc >> (8 * i)) & 0xFF) for i in range(4)).strip("\x00")
    cap.release()

    exact = False
    if shutil.which("ffprobe"):
        try:
            out = subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                 "-show_entries", "stream=nb_read_packets", "-of", "json", str(path)],
                capture_output=True, text=True, timeout=120, check=True,
            ).stdout
            n = int(json.loads(out)["streams"][0]["nb_read_packets"])
            exact = True
            if first_frame_lost(path):
                n -= 1  # the packet is in the file, but no decoder returns its frame
        except (subprocess.SubprocessError, KeyError, ValueError, IndexError):
            pass
    return VideoInfo(width, height, n, fps, rot, codec, exact)


def iter_frames(
    path: Path, stride: int = 1, start: int = 0, stop: int | None = None, gray: bool = True
) -> Iterator[tuple[int, np.ndarray]]:
    """Yield (frame_index, image) decoding sequentially (seeking in phone video is unreliable).
    A pieces folder yields each picture with its row's index (gaps where a piece is missing)."""
    if Path(path).is_dir():
        for piece, first, frames in video_pieces(Path(path)):
            if stop is not None and first >= stop:
                break
            if not piece.is_file():
                continue
            for k, img in iter_frames(piece, stop=frames, gray=gray):
                idx = first + k
                if stop is not None and idx >= stop:
                    break
                if idx >= start and (idx - start) % stride == 0:
                    yield idx, img
        return
    cap = _open(path)
    idx = 0
    try:
        while True:
            if stop is not None and idx >= stop:
                break
            if idx < start or (idx - start) % stride:
                if not cap.grab():
                    break
                idx += 1
                continue
            ok, img = cap.read()
            if not ok:
                break
            if gray and img.ndim == 3:
                img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            yield idx, img
            idx += 1
    finally:
        cap.release()
