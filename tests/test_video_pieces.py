"""A video the phonevio app left in pieces (rgb.parts, when their join into rgb.mp4 failed for
good or found no room): the importer takes the folder, and every picture keeps its own row, also
when a piece is missing."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from phonevio.importers.stray import load_stray, looks_like_stray
from phonevio.video import first_frame_lost, iter_frames, probe


# Pictures of neighbouring rows differ by 20 gray levels, so a picture is recognised as long as
# coding moves it by less than 10; mp4v (Linux CI) moves a gray of 50 to 47.
_TOL = 6


def _piece(path: Path, values: list[int]) -> None:
    """A small video whose k-th picture is gray at `values[k]` (a flat picture survives coding)."""
    # mp4v works with OpenCV's FFmpeg backend (Linux); the macOS wheels of OpenCV 5 only write
    # mp4 through AVFoundation, which needs avc1 (H.264). Same fallback as in simulate.py.
    for codec in ("mp4v", "avc1"):
        out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*codec), 30, (64, 48))
        if out.isOpened():
            break
    assert out.isOpened()
    for v in values:
        out.write(np.full((48, 64, 3), v, np.uint8))
    out.release()


def _recording(root: Path, missing_piece: bool) -> None:
    """Rows 0 to 8 in three pieces of 3 (rows 0-2, 3-5, 6-8); picture of row r gray at 20 r + 10."""
    parts = root / "rgb.parts"
    parts.mkdir(parents=True)
    lines = ["piece, first_frame, frames, first_pts_60, first_time, last_time"]
    for p in range(3):
        rows = list(range(3 * p, 3 * p + 3))
        if not (missing_piece and p == 1):
            _piece(parts / f"{p:06d}.mp4", [20 * r + 10 for r in rows])
        lines.append(f"{p}, {rows[0]}, 3, {2 * rows[0]}, {rows[0] / 30}, {rows[-1] / 30}")
    lines.append("3, 9, 0, 18, 0.3, 0.3")   # a piece without pictures is left out
    (parts / "index.csv").write_text("\n".join(lines) + "\n")
    odo = ["timestamp, frame, x, y, z, qx, qy, qz, qw, fx, fy, cx, cy"]
    odo += [f"{r / 30}, {r:06d}, 0, 0, 0, 0, 0, 0, 1, 50, 50, 32, 24" for r in range(9)]
    (root / "odometry.csv").write_text("\n".join(odo) + "\n")
    imu = ["timestamp, a_x, a_y, a_z, alpha_x, alpha_y, alpha_z"]
    imu += [f"{k / 100}, 0, 0, -1, 0, 0, 0" for k in range(40)]
    (root / "imu.csv").write_text("\n".join(imu) + "\n")


def test_pieces_are_the_video(tmp_path: Path) -> None:
    _recording(tmp_path, missing_piece=False)
    assert looks_like_stray(tmp_path)
    rec = load_stray(tmp_path)
    assert rec.video == tmp_path / "rgb.parts"
    assert not first_frame_lost(rec.video)
    assert len(rec.frame_t_ns) == 9   # every row keeps its picture
    assert probe(rec.video).n_frames == 9
    got = list(iter_frames(rec.video))
    assert [i for i, _ in got] == list(range(9))
    for i, img in got:
        assert abs(float(img.mean()) - (20 * i + 10)) < _TOL
    assert [i for i, _ in iter_frames(rec.video, stride=2, start=1, stop=8)] == [1, 3, 5, 7]


def test_a_missing_piece_leaves_its_rows_without_pictures(tmp_path: Path) -> None:
    _recording(tmp_path, missing_piece=True)
    got = list(iter_frames(load_stray(tmp_path).video))
    assert [i for i, _ in got] == [0, 1, 2, 6, 7, 8]
    for i, img in got:
        assert abs(float(img.mean()) - (20 * i + 10)) < _TOL


def test_rgb_mp4_wins_over_pieces(tmp_path: Path) -> None:
    _recording(tmp_path, missing_piece=False)
    _piece(tmp_path / "rgb.mp4", [20 * r + 10 for r in range(9)])
    assert load_stray(tmp_path).video == tmp_path / "rgb.mp4"
