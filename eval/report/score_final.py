"""Score the app's final-stage runs of one variant against ground truth with the team's bench code.

    uv run python eval/report/score_final.py [variant]     (default: main)

Reads out/<variant>/<seq>_<seed>.txt, writes <work>/bench14/<variant>.json (per sequence: the runs'
SE3 / 4-DoF ATE, coverage and relative error, as `phonevio.bench.score_all`) and prints the medians.
The report's data/b14_<variant>.json files are copies of these.
"""

from __future__ import annotations

import json
import statistics
import sys

from _work import BROOT, OUT, SCORES, SETS
from sequences import FOLDER

from phonevio import bench


def _resources(log_path) -> tuple[float | None, float | None]:
    """Wall time [s] and peak memory [MB] from the `/usr/bin/time` line at the end of a run's log."""
    if not log_path.exists():
        return None, None
    lines = [
        ln.split() for ln in log_path.read_text().splitlines() if ln.endswith(" kB") and " s " in ln
    ]
    return (float(lines[-1][0]), float(lines[-1][2]) / 1024) if lines else (None, None)


def main() -> None:
    variant = sys.argv[1] if len(sys.argv) > 1 else "main"
    seqs, _ = bench.load_sets(SETS, BROOT)
    root = SCORES / variant
    result = {}
    for q in FOLDER:
        runs = sorted((OUT / variant).glob(f"{q}_[0-9].txt"))
        if not runs or q not in seqs:
            continue
        # bench.score_all reads <root>/<seq>/<method>/run<k>.txt and run<k>.run.json
        d = root / q / "pass"
        d.mkdir(parents=True, exist_ok=True)
        for r in runs:
            seed = r.stem.rsplit("_", 1)[1]
            link = d / f"run{seed}.txt"
            link.unlink(missing_ok=True)
            link.symlink_to(r)
            wall, rss = _resources(r.with_suffix(".log"))
            (d / f"run{seed}.run.json").write_text(
                json.dumps(
                    {
                        "sequence": q,
                        "method": "pass",
                        "run": int(seed),
                        "exit": 0,
                        "wall_s": wall,
                        "rss_mb": rss,
                    }
                )
            )
        scores = bench.score_all([seqs[q]], ["pass"], root, {})[q]["pass"]
        result[q] = scores
        se3 = [x["se3"] for x in scores["runs"] if x.get("se3") is not None]
        median = statistics.median(se3) if se3 else float("nan")
        print(
            f"{q:12s} n={len(se3)}  median SE3 ATE {median:7.2f} cm   runs {[round(x, 1) for x in se3]}"
        )
    SCORES.mkdir(parents=True, exist_ok=True)
    json.dump(result, open(SCORES / f"{variant}.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
