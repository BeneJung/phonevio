"""ORB-SLAM3 column of Table 2, and its runs of the time-offset test (Fig. 7).

    uv run python eval/report/run_orbslam3.py [report|hilti|shifted] [--runs 5] [--parallel 3]

report: EuRoC, TUM-VI rooms and corridors; hilti: the two Hilti sequences; shifted: flights with a
shifted IMU clock (shift_imu.py; the report used --runs 3). Runs upstream's C++ code (commit
4452a3c, docker/orbslam3) in its mono-inertial mode through `phonevio.bench`, with
<work>/broot/<folder>/orbslam3.yaml as settings:
  EuRoC, TUM-VI   upstream's Examples/Monocular-Inertial/{EuRoC,TUM-VI}.yaml, unchanged
  Hilti           written by eval/bench/hilti_to_asl.py: TUM-VI.yaml with cam0's calibration
  hilti-exp14     the same with more features (EXP14_FEATURES, set here): with TUM-VI's values
                  ORB-SLAM3 never started on it (5 of 5 runs)
Writes <work>/bench/<seq>/cpp/run<k>.txt; finished runs are kept. Score with score_baselines.py.
"""

from __future__ import annotations

import argparse
import re

from _work import BROOT, SETS, WORK

from phonevio import bench

EXP14_FEATURES = {"nFeatures": 3000, "iniThFAST": 12, "minThFAST": 5}  # TUM-VI: 1500, 20, 7


def more_features(seq: bench.Sequence) -> None:
    text = seq.settings.read_text()
    for key, value in EXP14_FEATURES.items():
        text, n = re.subn(rf"(?m)^ORBextractor\.{key}: *\d+", f"ORBextractor.{key}: {value}", text)
        if n != 1:
            raise ValueError(f"{seq.settings}: ORBextractor.{key} not found")
    seq.settings.write_text(text)


def main() -> None:
    ap = argparse.ArgumentParser(description="ORB-SLAM3 runs for Table 2 and Fig. 7")
    ap.add_argument("set", nargs="?", default="report", choices=["report", "hilti", "shifted"])
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--parallel", type=int, default=3)
    args = ap.parse_args()
    seqs, sets = bench.load_sets(SETS, BROOT)
    if args.set == "hilti":
        more_features(seqs["hilti-exp14"])
    chosen = [seqs[n] for n in sets[args.set]]
    jobs, skipped = bench.plan_jobs(chosen, ["cpp"], args.runs, WORK / "bench")
    for why in skipped:
        print("skipped", why)
    bench.run_all(
        jobs, {}, None, parallel=args.parallel,
        progress=lambda j, m: print(
            f"{j.seq.name} run{j.run}: exit {m['exit']}, {m['wall_s']:.0f} s", flush=True
        ),
    )  # fmt: skip


if __name__ == "__main__":
    main()
