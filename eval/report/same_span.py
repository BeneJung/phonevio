"""PhoneVIO scored over the frames ORB-SLAM3 covers (Sec. 4.2, "Final path").

ORB-SLAM3 starts late on some flights. For each flight, ORB-SLAM3's median run gives the share c of the
flight it covers; each PhoneVIO run (out/main) is cut to its last c and scored with `bench.score_run`.

    uv run python eval/report/same_span.py <report data dir>

Needs <data dir>/scores_main.json (ORB-SLAM3's runs) and <work>/bench14/main.json (score_final.py).
Writes <work>/bench14/same_span.json: [sequence, ours on that span, ORB-SLAM3, ours full]
(report: data/b14_same_span.json).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from _work import BROOT, OUT, SCORES, SETS

from phonevio import bench
from phonevio.bench import load_poses, score_run

FLIGHTS = ["MH_01", "MH_02", "MH_03", "MH_04", "MH_05", "V1_02", "V1_03", "V2_01", "V2_02", "V2_03"]


def main() -> None:
    old = json.load(open(Path(sys.argv[1]) / "scores_main.json"))
    ours_full = json.load(open(SCORES / "main.json"))
    seqs, _ = bench.load_sets(SETS, BROOT)
    out = []
    for q in FLIGHTS:
        cpp = [
            r for r in old[q]["cpp"]["runs"] if r.get("se3") is not None and r["se3"] == r["se3"]
        ]
        median_run = sorted(cpp, key=lambda r: r["se3"])[len(cpp) // 2]
        c = median_run["coverage"]
        orb = float(np.median([r["se3"] for r in cpp]))
        seq = seqs[q]
        ref = np.loadtxt(seq.reference, ndmin=2)
        vals = []
        for f in sorted((OUT / "main").glob(f"{q}_[0-9].txt")):
            t, p, _ = load_poses(f, None, seq.R_imu_cam())
            k = int(round((1 - c) * len(t)))
            vals.append(score_run(t[k:], p[k:], ref, seq.n_images())["se3"])
        full = float(np.median([r["se3"] for r in ours_full[q]["runs"]]))
        out.append([q, float(np.median(vals)), orb, full])
        print(
            f"{q}: ORB-SLAM3 covers {c:.0%}; ours on that span {np.median(vals):.2f} cm, "
            f"ORB-SLAM3 {orb:.2f}, ours full {full:.2f}"
        )
    json.dump(out, open(SCORES / "same_span.json", "w"), indent=1)


if __name__ == "__main__":
    main()
