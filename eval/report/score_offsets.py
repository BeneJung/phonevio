"""Time-offset test (Sec. 4.5, Fig. 7): accuracy and estimated offset under a shifted IMU clock.

    uv run python eval/report/score_offsets.py <old offsets.json> <out.json>

PhoneVIO: out/off/<seq>_off{m30,m10,p10,p30}_<seed>.txt, seeds 0-2; offset 0 = out/main/<seq>_<seed>.txt.
The estimated offset is the "camera delay X ms" line of each run's log. ORB-SLAM3's columns are taken
unchanged from the older file (report: data/offsets.json), since ORB-SLAM3 itself did not change.
Output layout as the report's data/b14_offsets.json.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
from _work import BROOT, OUT, SETS
from sequences import OFFSET_SEQS, OFFSET_TAG

from phonevio import bench


def main() -> None:
    old = {e["offset_ms"]: e for e in json.load(open(sys.argv[1]))}
    seqs, _ = bench.load_sets(SETS, BROOT)
    out = []
    for d in (-30, -10, 0, 10, 30):
        ours, est = [], []
        for q in OFFSET_SEQS:
            seq = seqs[q]
            ref = np.loadtxt(seq.reference, ndmin=2)
            for s in range(3):
                f = (
                    OUT / "main" / f"{q}_{s}.txt"
                    if d == 0
                    else OUT / "off" / f"{q}_{OFFSET_TAG[d]}_{s}.txt"
                )
                log = Path(str(f) + ".log")
                if not f.is_file() or not f.stat().st_size:
                    ours.append(float("nan"))
                    est.append(float("nan"))
                    continue
                t, p, _ = bench.load_poses(f, None, seq.R_imu_cam())
                ours.append(bench.score_run(t, p, ref, seq.n_images())["se3"])
                m = (
                    re.search(r"camera delay ([-\d.]+) ms", log.read_text())
                    if log.is_file()
                    else None
                )
                est.append(float(m.group(1)) if m else float("nan"))
        out.append(
            {
                "offset_ms": d,
                "ours_cm": ours,
                "orb_cm": old[d]["orb_cm"],
                "orb_cov": old[d]["orb_cov"],
                "estimated_ms": est,
            }
        )
        print(
            f"{d:+3d} ms: PhoneVIO median {np.nanmedian(ours):.1f} cm (n={np.isfinite(ours).sum()}), "
            f"estimates {np.round(est, 2).tolist()}"
        )
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
