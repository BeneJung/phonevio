"""Video access. Frames are always returned in *sensor* orientation.

OpenCV applies the container's rotation tag by default. Phone intrinsics and the nominal
camera-IMU extrinsics are defined in the sensor frame, so auto-rotation is switched off here
and the rotation tag is only reported.
"""

from __future__ import annotations

import json
import shutil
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


def probe(path: Path) -> VideoInfo:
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
        except (subprocess.SubprocessError, KeyError, ValueError, IndexError):
            pass
    return VideoInfo(width, height, n, fps, rot, codec, exact)


def iter_frames(
    path: Path, stride: int = 1, start: int = 0, stop: int | None = None, gray: bool = True
) -> Iterator[tuple[int, np.ndarray]]:
    """Yield (frame_index, image) decoding sequentially (seeking in phone video is unreliable)."""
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
