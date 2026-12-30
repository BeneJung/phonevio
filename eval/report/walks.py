"""Table 4: the return-to-start walks recorded and computed on the phones, one row per walk.

    uv run python eval/report/walks.py <dir with unpacked walks> [out.json]

gap = distance between the first and last position of a path (final, live, ARKit). drift = how far the
path had moved when the start was recognised again, before the loop was closed: the median over all
matches between the end and the beginning in the phone's log, i.e. those that span more than 60 % of
the recording (none: no such match), and the largest single value. after_stop_s is the time from the
stop to the result (summary.json "total_s"). Results: data/b14_walks.json, with the table's walk
numbers and ARKit's columns (walks_arkit.py) added.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import numpy as np

LOOP = re.compile(r"loop ([\d.]+) s -> ([\d.]+) s:.*drift ([\d.]+) m")


def length_and_gap(p: np.ndarray) -> tuple[float, float]:
    """Path length and distance between the first and last position."""
    return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()), float(
        np.linalg.norm(p[-1] - p[0])
    )


def walk_row(d: Path) -> dict:
    s = json.load(open(d / "phone_vio" / "summary.json"))
    final = np.loadtxt(d / "phone_vio" / "trajectory.txt")
    live = np.loadtxt(d / "phone_vio" / "live_trajectory.txt")
    arkit = np.array(
        [[float(v) for v in r[2:5]] for r in list(csv.reader(open(d / "odometry.csv")))[1:]]
    )
    dur = (final[-1, 0] - final[0, 0]) / 1e9
    lf, gf = length_and_gap(final[:, 1:4])
    ll, gl = length_and_gap(live[:, 1:4])
    la, ga = length_and_gap(arkit)
    # "loop a s -> b s: ... drift x m": over more than 60 % of the recording it ties the end to the start
    loops = [tuple(float(x) for x in m.groups()) for m in map(LOOP.search, s["log"]) if m]
    end_loops = [lp for lp in loops if lp[1] - lp[0] > 0.6 * s["duration_s"]]
    drifts = [100 * lp[2] for lp in end_loops]
    drift = float(np.median(drifts)) if drifts else None
    return dict(
        walk=d.name,
        dur_s=round(dur),
        path_m=round(lf, 1),
        final_cm=round(gf * 100),
        final_pct=round(gf / lf * 100, 2),
        live_cm=round(gl * 100),
        live_pct=round(gl / ll * 100, 2),
        arkit_cm=round(ga * 100),
        arkit_pct=round(ga / la * 100, 2),
        drift_cm=None if drift is None else round(drift),
        drift_pct=None if drift is None else round(drift / lf, 1),
        drift_max_cm=round(max(drifts)) if drifts else None,
        after_stop_s=round(s.get("total_s", 0)),
        maps=s.get("maps"),
        loops=s.get("loops"),
        dark=s.get("dark_share"),
    )


def main() -> None:
    rows = []
    for d in sorted(
        p for p in Path(sys.argv[1]).iterdir() if (p / "phone_vio" / "summary.json").is_file()
    ):
        rows.append(walk_row(d))
        print(rows[-1])
    if len(sys.argv) > 2:
        json.dump(rows, open(sys.argv[2], "w"), indent=1)


if __name__ == "__main__":
    main()
