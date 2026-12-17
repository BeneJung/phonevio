"""The video's first frame, when it was written before the video's start (Stray Scanner, and
the phonevio app before 2 Dec 2026): told from the file, and left out by the importer."""

from __future__ import annotations

import struct
from pathlib import Path

from phonevio.simulate import simulate
from phonevio.video import first_frame_lost


def _box(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(body), kind) + body


def _mp4(path: Path, media_time: int, first_offset: int | None) -> Path:
    """The boxes `first_frame_lost` reads, nothing a decoder could play."""
    elst = _box(b"elst", struct.pack(">IIIiI", 0, 1, 1000, media_time, 0x00010000))
    tables = b""
    if first_offset is not None:
        tables = _box(b"ctts", struct.pack(">IIIi", 1 << 24, 1, 1, first_offset))
    trak = _box(b"trak", _box(b"edts", elst) + _box(b"hdlr", b"\0" * 8 + b"vide") + tables)
    path.write_bytes(_box(b"ftyp", b"mp42") + _box(b"mdat", b"\0" * 64) + _box(b"moov", trak))
    return path


def test_first_frame_before_the_start_is_lost(tmp_path: Path) -> None:
    assert first_frame_lost(_mp4(tmp_path / "a.mp4", media_time=1, first_offset=None))
    assert first_frame_lost(_mp4(tmp_path / "b.mp4", media_time=1, first_offset=0))


def test_ordinary_videos_keep_their_first_frame(tmp_path: Path) -> None:
    assert not first_frame_lost(_mp4(tmp_path / "a.mp4", media_time=0, first_offset=None))
    # reordered frames: the edit list skips the reordering delay and no frame
    assert not first_frame_lost(_mp4(tmp_path / "b.mp4", media_time=2, first_offset=2))
    assert not first_frame_lost(tmp_path / "missing.mp4")


def test_simulated_recording_keeps_every_row(tmp_path: Path) -> None:
    simulate(tmp_path)
    videos = list(tmp_path.rglob("*.mp4"))
    assert videos and not any(first_frame_lost(v) for v in videos)
