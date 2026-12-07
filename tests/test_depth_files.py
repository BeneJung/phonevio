"""LiDAR depth in both formats the phone apps write: 16-bit PNG and the packed .d16z (see
`importers/stray.py`). No phone needed: the files are built here, one by the app's own writer."""

from __future__ import annotations

import struct
from pathlib import Path

import cv2
import numpy as np
import pytest

from phonevio.importers.stray import depth_frames, read_depth_mm

# A 16 x 12 picture packed by the app (DepthFile.encode in the app's DepthEncoder.swift, run on
# the Mac, 3 Dec 2026): a slope, a flat patch, a hole (NaN), 70 m (kept as 65535) and -1 m (0).
_APP_FILE = bytes.fromhex(
    "5032564401010102100000000c000000ff000000290100010028fd020e004a000000030f002b000410005705"
    "000000ff1300530500fa06fe0f00005c0044060000001000005c005207000000fd1f00015c005208000000fc"
    "0f00051000020e0002050011090600070400160a0b0000090029f40d01002855bc0e004a0d0d0d840f00600d"
    "4c0d0d0d6f3900009c00f0740d0d0d140d0d0da700000000000000ce0d0d0ddc0d1703df0000000000000096"
    "0d0d0da40d0d0d17000000000000005e0d0d0d6c0d0d0d4f00000000000000260d0d0d340d0d0d8700000000"
    "000000ee0d0d0dfc0d0d0d0d0d0d0d0d0d0d0d0d0d0d0dc40d0d0d0d0d0d0d0d0d0d0d0d0d0d0d00990d0d0d"
    "0d0d0d0d0d0d0d0d0d0d0d"
)
_APP_MM = [
    500, 513, 526, 539, 552, 565, 578, 591, 604, 617, 630, 643, 656, 669, 682, 65535, 700, 713,
    726, 739, 752, 765, 778, 791, 804, 817, 830, 843, 856, 869, 882, 895, 900, 913, 926, 939,
    952, 965, 978, 991, 1004, 1017, 1030, 1043, 1056, 1069, 1082, 1095, 1100, 1113, 1126, 1139,
    1250, 1250, 1250, 1250, 1250, 1250, 1250, 1250, 1256, 1269, 1282, 1295, 1300, 1313, 1326,
    1339, 1250, 1250, 1250, 1250, 1250, 1250, 1250, 1250, 1456, 1469, 1482, 1495, 1500, 1513, 0,
    1539, 1250, 1250, 1250, 1250, 1250, 1250, 1250, 1250, 1656, 1669, 1682, 1695, 1700, 1713,
    1726, 1739, 1250, 1250, 1250, 1250, 1250, 1250, 1250, 1250, 1856, 1869, 1882, 1895, 1900,
    1913, 1926, 1939, 1250, 1250, 1250, 1250, 1250, 1250, 1250, 1250, 2056, 2069, 2082, 2095,
    2100, 2113, 2126, 2139, 1250, 1250, 1250, 1250, 1250, 1250, 1250, 1250, 2256, 2269, 2282,
    2295, 2300, 2313, 2326, 2339, 2352, 2365, 2378, 2391, 2404, 2417, 2430, 2443, 2456, 2469,
    2482, 2495, 2500, 2513, 2526, 2539, 2552, 2565, 2578, 2591, 2604, 2617, 2630, 2643, 2656,
    2669, 2682, 2695, 0, 2713, 2726, 2739, 2752, 2765, 2778, 2791, 2804, 2817, 2830, 2843, 2856,
    2869, 2882, 2895
]


def _literal_lz4(data: bytes) -> bytes:
    """A raw LZ4 block that is one run of literals, as any LZ4 decoder must accept."""
    n = len(data)
    if n < 15:
        return bytes([n << 4]) + data
    rest, extra = n - 15, b""
    while rest >= 255:
        extra += b"\xff"; rest -= 255
    return bytes([0xF0]) + extra + bytes([rest]) + data


def _d16z(mm: np.ndarray) -> bytes:
    h, w = mm.shape
    steps = np.diff(mm.astype(np.int64), axis=1, prepend=0) % 65536
    planes = np.concatenate([(steps >> 8).ravel(), (steps & 0xFF).ravel()]).astype(np.uint8)
    block = _literal_lz4(planes.tobytes())
    return b"P2VD" + bytes([1, 1, 1, 2]) + struct.pack("<III", w, h, len(block)) + block


def test_app_written_file_reads_back_exactly(tmp_path: Path) -> None:
    (tmp_path / "000001.d16z").write_bytes(_APP_FILE)
    got = read_depth_mm(tmp_path / "000001.d16z")
    assert got.dtype == np.uint16 and got.shape == (12, 16)
    want = np.array(_APP_MM, dtype=np.uint16).reshape(12, 16)
    assert np.array_equal(got, want)
    assert want[0, 15] == 65535 and want[5, 2] == 0 and want[11, 0] == 0


def test_png_and_packed_give_the_same_millimetres(tmp_path: Path) -> None:
    rng = np.random.default_rng(3)
    mm = rng.integers(0, 65536, size=(9, 40), dtype=np.uint16)
    mm[:, 5] = 0; mm[2] = 65535; mm[4] = 1234   # holes, the largest value, a flat row
    (tmp_path / "depth").mkdir()
    cv2.imwrite(str(tmp_path / "depth" / "000007.png"), mm)
    (tmp_path / "depth" / "000008.d16z").write_bytes(_d16z(mm))
    frames = depth_frames(tmp_path)
    assert list(frames) == [7, 8]
    assert np.array_equal(read_depth_mm(frames[7]), mm)
    assert np.array_equal(read_depth_mm(frames[8]), mm)


def test_damaged_packed_file_is_refused(tmp_path: Path) -> None:
    f = tmp_path / "000001.d16z"
    f.write_bytes(_APP_FILE[:-5])
    with pytest.raises(ValueError):
        read_depth_mm(f)
    f.write_bytes(b"P2VD" + bytes([2, 1, 1, 2]) + _APP_FILE[8:])
    with pytest.raises(ValueError):
        read_depth_mm(f)
