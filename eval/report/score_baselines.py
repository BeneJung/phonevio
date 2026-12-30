"""Scores the ORB-SLAM3 and DM-VIO runs (run_orbslam3.py, run_dmvio.py) with the team's bench code.

    uv run python eval/report/score_baselines.py [report|hilti|shifted] <out.json>

Reads <work>/bench/<seq>/{cpp,dmvio}/, prints the median SE3 ATE per sequence and writes all scores.
The report's data/scores_main.json (set report) and data/scores_hilti.json (set hilti) have the same
layout; there the key "pass" holds PhoneVIO's runs of an older build, replaced by b14_main.json.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from _work import BROOT, SETS, WORK

from phonevio import bench

METHODS = {"cpp": "ORB-SLAM3", "dmvio": "DM-VIO"}


def main() -> None:
    seqs, sets = bench.load_sets(SETS, BROOT)
    names = [n for n in sets[sys.argv[1]] if (WORK / "bench" / n).is_dir()]
    with tempfile.TemporaryDirectory() as tmp:  # score_all writes a scores.json beside the runs
        for n in names:
            (Path(tmp) / n).symlink_to((WORK / "bench" / n).resolve())
        # both methods write the IMU's poses
        scores = bench.score_all(
            [seqs[n] for n in names], list(METHODS), Path(tmp), {"dmvio": "cpp"}
        )
    for n in names:
        for m, label in METHODS.items():
            if m in scores.get(n, {}):
                s = scores[n][m]
                runs = [None if r["se3"] != r["se3"] else round(r["se3"], 1) for r in s["runs"]]
                print(f"{n:15s} {label:10s} median SE3 ATE {s['se3']['median']} cm, runs {runs}")
    Path(sys.argv[2]).write_text(json.dumps(scores, indent=1) + "\n")


if __name__ == "__main__":
    main()
