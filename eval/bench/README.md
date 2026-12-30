# Benchmark: Our VIO against ORB-SLAM3

Step 0 of `docs/OUR_VIO_VS_ORBSLAM3_PLAN.md`, set up 10 Dec 2026. Every method runs on the
same sequences and is scored the same way, so that each building block of Our VIO is measured
against ORB-SLAM3 at once. Code: `src/phonevio/bench.py`, command `phonevio bench`; sets in
`sets.yaml`; tests `tests/test_bench.py`.

| Method | What runs | Runs |
|---|---|---|
| `live` | Our VIO's live chain, each position as known when its frame came in (`app/PhoneVIO/scripts/live_check`, `lens=1`, `run<k>.txt.live`) | seeds 0..n-1 |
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

Hilti SLAM Challenge (handheld, the sequences with dense ground truth; ROS1 bags from Hugging
Face, CC BY-NC-SA 3.0): `hilti_to_asl.py` writes an ASL folder with cam0, the IMU, the
ground truth and ORB-SLAM3's settings, then `prepare.py hilti` as above:

```bash
uv run python -I eval/bench/hilti_to_asl.py exp14_basement_2.bag calib_3_cam0-1-camchain-imucam.yaml \
    exp14_basement_2_imu.txt <data>/hilti/asl/exp14_basement_2
uv run python -I eval/bench/hilti_to_asl.py UZH_Tracking_Area_Run_2.bag calibration.yaml \
    UZH_Tracking_Area_Run_2_imu.txt <data>/hilti/asl/uzh_tracking_area_2 --half   # 2021: 1440x1080
uv run python -I eval/bench/prepare.py hilti <data>/hilti/asl/exp14_basement_2   # -> runs/hilti-exp14_basement_2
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

`live` is scored from `run<k>.txt.live`. `run<k>.txt` has the scale fitted over the whole run at
the stop, so it is not causal; its ATE is in `scores.json` as `se3_at_stop`. Until 22 Dec 2026
the `live` column was that second value.

**RPG toolbox scores** (21 Dec 2026, beside the others; the gate does not use them):
- *4-DoF ATE*: ATE RMSE after aligning only yaw and translation, the standard for VIO,
  which observes gravity (Zhang and Scaramuzza 2018, `posyaw` in rpg_trajectory_evaluation).
  Up in the reference: z for EuRoC and TUM-VI, y for ARKit (`up:` in `sets.yaml` overrides,
  `up: none` turns it off). Up in a trajectory: fitted from its poses and the export's
  accelerometer (scale, bias and gravity by least squares, `evaluate.gravity_up`), since
  ORB-SLAM3 writes poses relative to its first keyframe. No plausible gravity (|g| off by
  more than 0.5 m/s², e.g. a live run that started many maps): no 4-DoF ATE.
- *Relative error* (%): as the RPG toolbox, for every pose the pose where the reference has
  gone d further, the translation error of the relative pose in % of d, mean over the poses;
  d = 10, 20, 30, 40, 50 % of the reference's path (whole metres; 0.1 m under 10 m); the
  score is the mean over the five lengths, none if a length has no pair. Needs the
  reference's orientations: `make_export.py` writes them since 21 Dec (8 columns, as the
  phone exports already had).

**Gate** (`--baseline`): a (sequence, method) is `worse` when its new median lies above the
baseline's largest run (beyond the spread over seeds, plus 0.1 cm) or its coverage fell by more
than 2 points; the command then exits with 1.

## Not yet

- `live` on TUM-VI: `live_check` has no fisheye model (skipped).
- Phone recordings: their references are ARKit or ORB-SLAM3; the start-to-end error needs the
  teammates' walks that end on the marked start (Table 4 of the report).
- `cpp` on TUM-VI needs the image rebuilt with `mono_inertial_tum_vi` (added to the
  Dockerfile on 10 Dec).

## Variants and new phone recordings (11 Dec 2026)

`phonevio bench run <out> --variants a,b|all --variants-file v.yaml` runs named variants of one
method (live or pass) instead of `--methods`: each with its own binary and name=value options
(`bench.load_variants`; format in `src/phonevio/bench.py`). One column per variant; each cell
gives ATE, coverage, map losses / maps started (summed over seeds, counted from the run's log; a
loss after a relocalisation counts again) and the start-to-end distance.

`eval/bench/compare_new.sh [--since 2026-12-11] [--ids a,b] [--variants all] [--seeds 5]`
prepares every recording in `../data/raw` changed on or after `--since` (`new_phones.py`: set
`new-phones`, kind phone, start_end true), runs the variants on it, 5 seeds, 2 jobs at a time,
and prints the table. Variants file: `PHONEVIO_BENCH_VARIANTS` or `--variants-file`; output:
`~/scratch/compare-new` (or `PHONEVIO_COMPARE_OUT`); finished runs are kept.
