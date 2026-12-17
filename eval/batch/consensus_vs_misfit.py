"""Two readings of the same scans: where the odometry's count of fitting points peaks, and where
the whole fit's remaining error is lowest, for the camera delay, the readout time and k1.

Reads the lines `scan_one.sh` writes (<recording>_<parameter>_<value>_s<seed>.line). The rules for
the two readings were fixed before the scans ran; reasoning and results: docs/OWN_VIO.md,
"Fitting points against misfit: delay, readout time, distortion".

usage: consensus_vs_misfit.py <folder with the .line files>
"""

from __future__ import annotations

import collections
import glob
import os
import re
import sys

import numpy as np

ORDER = ("76f5cdbb01", "9559250e9a", "77140aa721", "ae44866562", "74f9907916", "5027634d8d")
NAMES = {"76f5cdbb01": "SE", "9559250e9a": "9559", "77140aa721": "loop", "ae44866562": "149 s",
         "74f9907916": "dim", "5027634d8d": "dark"}


def consensus_peak(x: np.ndarray, count: np.ndarray) -> float:
    """Parabola through the candidates within 12 % of the highest count."""
    near = count >= 0.88 * count.max()
    if near.sum() < 4:
        return float("nan")
    a, b, _ = np.polyfit(x[near], count[near] / count.max(), 2)
    peak = -b / (2 * a) if a < 0 else float("nan")
    return peak if x.min() < peak < x.max() else float("nan")


def misfit_lowest(x: np.ndarray, cost: np.ndarray) -> float:
    """Parabola through the lowest candidate and two neighbours on either side."""
    ok = np.isfinite(cost)
    x, cost = x[ok], cost[ok]
    if len(x) < 5:
        return float("nan")
    i = int(np.argmin(cost))
    if i == 0 or i == len(x) - 1:
        return float("nan")
    lo, hi = max(i - 2, 0), min(i + 3, len(x))
    a, b, _ = np.polyfit(x[lo:hi], cost[lo:hi] / cost.min(), 2)
    low = -b / (2 * a) if a > 0 else float("nan")
    return low if x.min() < low < x.max() else float("nan")


def main(folder: str) -> None:
    runs = collections.defaultdict(dict)  # (recording, parameter, seed) -> {value: columns}
    for path in glob.glob(os.path.join(folder, "*.line")):
        m = re.match(r"(.*?)_(delayOffset|readout|k1)_(-?[\d.]+)_s(\d+)\.line", os.path.basename(path))
        cols = open(path).read().split()
        if m and len(cols) >= 10:
            runs[(m[1], m[2], int(m[4]))][float(m[3])] = [float(c) for c in cols[:10]]
    for parameter, unit, fmt in (("delayOffset", "ms", "%+.1f"), ("readout", "ms", "%+.1f"), ("k1", "", "%+.3f")):
        print(f"== {parameter} [{unit}]: fitting points (peak) | whole fit's error (lowest) | cm from ARKit (lowest)")
        for rec in ORDER:
            peaks, lows, arkit, shape_c, shape_j = [], [], [], None, None
            for seed in (20, 21, 22):
                c = runs.get((rec, parameter, seed))
                if not c or len(c) < 10:
                    continue
                x = np.array(sorted(c))
                v = np.array([c[k] for k in x])
                peaks.append(consensus_peak(x, v[:, 0]))
                cost = 0.5 * v[:, 2] * np.nanmean(v[:, 3]) + v[:, 4]
                if np.isfinite(cost).sum() >= 5:
                    lows.append(misfit_lowest(x, cost))
                    arkit.append(x[int(np.nanargmin(v[:, 9]))])
                    if shape_j is None:
                        shape_j = " ".join(f"{fmt % k}:{100 * j / np.nanmin(cost):.1f}" for k, j in zip(x[::2], cost[::2]))
                        shape_o = " ".join(f"{o / 1000:.1f}" for o in v[::2, 3])
                        shape_s = " ".join(f"{s:.3f}" for s in v[::2, 5])
                        shape_a = " ".join(f"{a:.1f}" for a in v[::2, 9])
                if shape_c is None:
                    shape_c = " ".join(f"{fmt % k}:{100 * n / v[:, 0].max():.1f}" for k, n in zip(x[::2], v[::2, 0]))

            def show(values: list[float]) -> str:
                if not values:
                    return "-"
                each = " ".join("none" if not np.isfinite(p) else fmt % p for p in values)
                good = [p for p in values if np.isfinite(p)]
                return each + (f" -> {fmt % np.mean(good)}" if len(good) == len(values) and len(good) > 1 else "")

            print(f"{NAMES[rec]:6} points {show(peaks)} | error {show(lows)} | ARKit {show(arkit)}")
            print(f"       seed 20, every second candidate, % of the best: points {shape_c}")
            if shape_j:
                print(f"       error {shape_j}")
                print(f"       observations [thousands] {shape_o}; misfit sigma [px] {shape_s}; cm from ARKit {shape_a}")


if __name__ == "__main__":
    main(sys.argv[1])
