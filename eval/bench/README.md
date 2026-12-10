# Benchmark: Our VIO against ORB-SLAM3

Step 0 of `docs/OUR_VIO_VS_ORBSLAM3_PLAN.md`, set up 10 Dec 2026. Every method runs on the
same sequences and is scored the same way, so that each building block of Our VIO is measured
against ORB-SLAM3 at once. Code: `src/phonevio/bench.py`, command `phonevio bench`; sets in
`sets.yaml`; tests `tests/test_bench.py`.

| Method | What runs | Runs |
|---|---|---|
| `live` | Our VIO's live chain, causal (`app/PhoneVIO/scripts/live_check`, `lens=1`) | seeds 0..n-1 |
| `pass` | Our VIO's pass after a recording, loop closing and whole fit (`scripts/final_check`, lens from `recording/lens.txt`) | seeds 0..n-1 |
| `port` | ORB-SLAM3 (our plain 1:1 Swift port), mono-inertial (`scripts/oss_run`) | once (deterministic) |
| `cpp` | upstream C++ ORB-SLAM3 4452a3c, mono-inertial, Docker image of `docker/orbslam3` | n (threads make runs differ) |

`live` against `port`/`cpp` is the main comparison (all causal). `pass` is reported apart: it
fits the whole recording afterwards, which ORB-SLAM3 does not. Swift checks need macOS.

## Data

A sequence is a folder `code/runs/<name>/` (or `PHONEVIO_BENCH_ROOT`) with `euroc/`
(export in EuRoC layout), `recording/` (app recording), `orbslam3.yaml` and
`reference_tum.txt`. `prepare.py` writes it:

```bash
uv run python -I eval/bench/prepare.py euroc <datasets>/euroc/MH_01_easy      # -> runs/euroc-MH_01_easy
uv run python -I eval/bench/prepare.py tumvi <datasets>/dataset-room1_512_16  # -> runs/tumvi-room1
uv run python -I eval/bench/prepare.py phone ../data/raw/stray-se/76f5cdbb01  # -> runs/76f5cdbb01
```

EuRoC and TUM-VI take upstream's `Examples/Monocular-Inertial/{EuRoC,TUM-VI}.yaml` from
`~/.orbslam3-upstream` (or `--examples`). Phones go through `phonevio run --engine own`.
A sequence that lacks a part is skipped for the methods that need it, with the reason printed.

## Run

```bash
uv run phonevio bench run /path/to/scratch/bench-<date> --set quick           # all four methods
uv run phonevio bench run <out> --set quick --methods live,port --seeds 5
uv run phonevio bench score <out> --set quick --baseline <earlier out>/scores.json   # gate
```

Output folder outside the repository: `<out>/<sequence>/<method>/run<k>.txt` (trajectory),
`run<k>.run.json` (exit, wall time, peak memory), `work<k>/log.txt`; `scores.json`,
`table.md`, with `--baseline` also `gate.json`. Finished runs are kept, so an interrupted run
continues where it stopped. Two jobs at a time by default (`--parallel`): at most 3-4 heavy
jobs machine-wide.

## Scores

As `eval/ground_truth/score.py` and ORB-SLAM3's evaluation of its inertial modes: ATE RMSE
after SE3 alignment (main number), Sim3 ATE and scale, drift as the median ATE of 10 s and 30 s
windows aligned on their own, coverage (poses / images; ORB-SLAM3 writes only its biggest map),
start-to-end distance, wall time per frame, peak memory. ORB-SLAM3's inertial poses are the
IMU's; they are moved to the camera centre with `t_imu_cam` of the export before scoring.

**Gate** (`--baseline`): a (sequence, method) is `worse` when its new median lies above the
baseline's largest run (beyond the spread over seeds, plus 0.1 cm) or its coverage fell by more
than 2 points; the command then exits with 1.

## Not yet

- `live` on TUM-VI: `live_check` has no fisheye model (skipped).
- Phone recordings: their references are ARKit or ORB-SLAM3; the start-to-end error needs the
  teammates' walks that end on the marked start (`OPEN_ITEMS.md`, item 2).
- `cpp` on TUM-VI needs the image rebuilt with `mono_inertial_tum_vi` (added to the
  Dockerfile on 10 Dec).
