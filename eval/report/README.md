# How the report's numbers were computed (build 14)

Scripts behind the final report's tables and figures (app build 14, phonevio-app `b0bbd41`, frozen
22 Dec 2026). Each script's docstring says what it reads and writes. The results behind the report
are in [`data/`](data): `b14_*.json` are copies of what these scripts write; `scores_main.json`,
`scores_hilti.json` and `offsets.json` hold ORB-SLAM3's and DM-VIO's scores. So the figures can be
drawn without running anything.

Checked on 29 Dec 2026: rerun from the stored runs, these scripts give the report's
`data/b14_*.json` files value for value, and the same pictures for Figs. 1 and 4-7 and the same
rows of Table 4 (drift: see Caveats). `build_final.sh b0bbd41` rebuilt the final stage, and the rebuilt binary gave a
byte-identical path to the stored run (V1_02, seed 0).

## Setup

- Install the package from the repository root: `uv sync`. Run the scripts as
  `uv run python eval/report/<script>.py`. They import `phonevio.bench` and `phonevio.evaluate` from
  this branch (4-DoF ATE and relative error).
- Large files live outside the repository in one work folder: `PHONEVIO_WORK`, default
  `~/vamr-eval`. It contains:
  - `broot/<folder>/`: one prepared sequence each, see Data below. The folder names are in
    `sequences.py`; `sets_report.yaml` lists the sequences for `phonevio.bench`.
  - `out/<variant>/`: the app's runs.
  - `bench/<seq>/{cpp,dmvio}/run<k>.txt`: ORB-SLAM3 and DM-VIO runs.
  - `bench14/`: the scores written here.
  - `data/` in the work folder: the original datasets, read by `run_dmvio.py` (folders in its docstring).
  - `places.pvoc`: the app's `PhoneVIO/places.pvoc` at `b0bbd41`.
- Tools:
  - Swift 6.1 for Linux and ffmpeg/ffprobe, for the builds.
  - ORB-SLAM3 at commit 4452a3c: `docker build -t phonevio/orbslam3 docker/orbslam3`.
  - DM-VIO at commit e306328: `docker build -t vamr/dmvio eval/report/dmvio`.

## Data

- EuRoC: all 11 flights. Development: MH_01 and V1_01. Test: the other nine.
- TUM-VI 512 px (`exported/euroc/512_16`): room1-6 (development) and corridor1-5 (test). DM-VIO
  needs the archives' `dso/` folder as well.
- Hilti: exp14 basement 2 (2022) and UZH tracking area 2 (2021). Development only. Converted with
  `eval/bench/hilti_to_asl.py` and `prepare.py hilti` (see `eval/bench/README.md`).
- Prepare each sequence with `eval/bench/prepare.py euroc|tumvi|hilti <folder> --examples
  <ORB_SLAM3/Examples>` and `PHONEVIO_BENCH_ROOT=<work>/broot`. The report's videos were encoded
  before commit `4daf1a6`; for exactly those, use `make_recording.py` of commit `b3b7baf`. With
  today's encoding (seeds 0 and 1) V1_02 stays at 3.3 cm, but corridor4 gets 17-19 cm instead of 14.
- Phone walks: polybox https://polybox.ethz.ch/index.php/s/DyRzDpMrLqCRWHn
  - "Recordings Peter/" = iPhone 16 Pro, "ClosedLoop_rec/" = iPhone 16.
  - Table 4 walk numbers to walk ids: 1=256c58cf5e 2=4a80cf92c8 3=5915800990 4=8be5f9f6f0
    5=821489af83 6=96c4f30834 7=3f30e6ac91 8=36b08c6d10 9=6e163475b1 10=b9e1ccfab4
    11=5b80f42c8d 12=713aadac8f 13=bc064cd029.
  - Walks 12 and 13 are the recomputes ("… 2.zip"). For walk 5 the table uses the first
    computation.
  - The five 16 Dec zips at the top of the folder are not return-to-start walks and are not in
    the report.

## Builds (the app's code on Linux)

| Binary | Command |
|---|---|
| `fc-b14` (final stage) | `APP=<phonevio-app> SWIFTC=<swiftc> eval/report/build_final.sh b0bbd41 fc-b14` |
| `live-b14fix` (live stage) | `build_live.sh b0bbd41 live-b14fix`, with the one-line gyro-axes fix of app commit `6afb319` (`tcfg.mounting = cfg.mounting` in `scripts/live_check/main.swift`) applied in `<work>/srclive-b0bbd41/` before compiling |

`linux/reader.swift` reads the video with ffmpeg instead of AVFoundation. `linux/shim.swift`
replaces the Apple frameworks with the same formulas. The PC build is deterministic: the same seed
gives a byte-identical path.

## Runs

| What | Script |
|---|---|
| Final stage, all runs (main: seeds 0-4 on 24 sequences; ablations `odo`, `noloop`, `nofit`; `calib` with the known lever arm; time-offset test `off`) | `jobs.py` (job list) + `run_final.sh` |
| Live stage, EuRoC test flights, seeds 0-4 | `run_live.sh` |
| ORB-SLAM3, 5 runs per sequence | `run_orbslam3.py report` and `run_orbslam3.py hilti` |
| DM-VIO, 5 runs per sequence | `run_dmvio.py` |
| Recordings with a shifted IMU clock (before the runs `off`) | `shift_imu.py` |
| ORB-SLAM3 with a shifted IMU clock, 3 runs | `run_orbslam3.py shifted --runs 3` |

Settings of the compared methods (details in the two scripts' docstrings):

- ORB-SLAM3 uses upstream's `EuRoC.yaml` and `TUM-VI.yaml` unchanged. The Hilti sequences use
  `TUM-VI.yaml` with their own camera calibration. exp14 also gets 3000 features and FAST
  thresholds 12/5 (TUM-VI: 1500 and 20/7), because it never started with TUM-VI's values. With the
  new ones, one of five runs succeeded in the report. UZH tracking area 2 keeps TUM-VI's values.
- DM-VIO uses its own `euroc.yaml` and `tumvi.yaml`. It starts at the first frames of every
  sequence, not at the later start frames of its paper.
- Both use threads, so their runs differ. New runs give similar numbers, not the same ones.

## Scores, tables and figures

| Report element | Script | Output -> report data |
|---|---|---|
| Table 2 (PhoneVIO), Fig. 6, repeatability, development vs. test | `score_final.py main` | `bench14/main.json` -> `data/b14_main.json` |
| Sec. 4.3 ablation | `score_final.py odo`, `noloop`, `nofit` | `data/b14_{odo,noloop,nofit}.json` |
| Sec. 4.5 accuracy with the calibrated lever arm | `score_final.py calib` | `data/b14_calib.json` |
| Table 3 (return to start on the corridors) | `return_to_start.py` | `bench14/rts.json` -> `data/b14_rts.json` |
| Sec. 4.2 PhoneVIO on the frames ORB-SLAM3 covers | `same_span.py eval/report/data` | `data/b14_same_span.json` |
| Sec. 4.2 live path (strictly live: 71 cm mean) | `score_live.py bench14/livefix.json` | `data/b14_livefix.json` |
| Table 2 (ORB-SLAM3, DM-VIO) | `score_baselines.py report <out.json>`, `score_baselines.py hilti <out.json>` | `data/scores_main.json`, `data/scores_hilti.json` (keys `cpp`, `dmvio`) |
| Sec. 4.5 estimated lever arm and delay vs. calibration | `lever_arm.py` | printed |
| Sec. 4.5 time offset | `score_offsets.py data/offsets.json bench14/offsets.json` | `data/b14_offsets.json` |
| Table 4 (phone walks) | `walks.py <dir with unpacked walks> <out.json>`; `walks_arkit.py <walk dirs>` | `data/b14_walks.json` |
| Fig. 1 (walks 4 and 11) | `fig_teaser.py <walks dir> teaser_walks.pdf 8be5f9f6f0="4: 89.9 m in 91 s (16 Pro)" 5b80f42c8d="11: 156.2 m in 123 s (16)"` | `figures/teaser_walks.pdf` |
| Fig. 4 top views MH_04, V2_03 | `fig_traj.py traj.pdf` | `figures/traj.pdf` |
| Fig. 5 relative error | `fig_relerr.py data/scores_main.json bench14/main.json bench14/livefix.json relerr.pdf` | `figures/relerr.pdf` |
| Fig. 6 ratio to ORB-SLAM3 | `fig_ratio.py data/scores_main.json data/scores_hilti.json ratio.pdf bench14/main.json` | `figures/ratio.pdf` |
| Fig. 7 time offset | `fig_offset.py bench14/offsets.json offset.pdf` | `figures/offset.pdf` |

`score_offsets.py` copies ORB-SLAM3's part from `data/offsets.json`; new runs are scored with
`score_baselines.py shifted <out.json>`.

## Runtime (Sec. 4.6)

The runtime sentence ("46-200 s after the stop") uses the eight walks whose computation did not
overlap another recording or computation on the same phone: walks 1, 6, 8, 9, 10, 11, 12 and 13.

- Their `after_stop_s` values in `data/b14_walks.json`: 46, 54, 173, 200, 72, 74, 87 and 87 s. The
  walks themselves were 33-123 s long.
- Left out:
  - walks 2, 3, 4 and 7 (302, 641, 232 and 349 s), because the next walk was recorded while they
    computed;
  - walk 5, because it was recorded from 16:41 to 16:43 while walk 4 was still computing, until
    about 16:44.
- The overlap was judged from the file times in the exported zips (to the minute) and the
  stop-to-result times.

## Caveats

- Live numbers on datasets: until 22 Dec they were measured with the wrong gyro axes in
  `live_check` and scored on the path whose scale is fitted at the stop. This was fixed in app
  `6afb319`. The report uses the corrected runs (`out/livefix`, strictly live `.txt.live`). Phone
  recordings were never affected.
- The phone's own computation is not fully repeatable. Walk 5, computed twice on build 14 from
  byte-identical inputs, gave different paths (end gaps of 152 and 127 cm). According to the
  logs, the cause is probably that the phone starts from the camera delay it measured in the previous
  recording (the PC starts from zero). The PC build is deterministic.
- DM-VIO is not stable everywhere: on MH_04 one of the report's five runs failed. It also reacts to
  tiny changes of its input files, so `run_dmvio.py` writes them exactly as DM-VIO's own tools do.
- Table 4's drift: the report gives walks 2, 9 and 13 as 54, 37 and 54 cm; the medians from the logs
  are 54.7, 37.9 and 54.8 cm, so `walks.py` prints 55, 38 and 55.
- The raw ORB-SLAM3 and DM-VIO runs behind Table 2 no longer exist, only their scores in the
  report's data files. The scripts here were checked with new runs on 29 Dec 2026 (SE3 ATE in cm):

  | Sequence | Method | Report, 5 runs | New runs |
  |---|---|---|---|
  | V1_02 | DM-VIO | 3.6-5.1 | 3.3-4.4 (3 runs) |
  | MH_04 | DM-VIO | 10.9-17.0, 1 failed | 11.3-14.2, 1 diverged (4 runs) |
  | corridor4 | DM-VIO | 8.6-14.1 | 9.5-14.1 (8 runs) |
  | corridor4 | ORB-SLAM3 | 6.6-76.5, 1 diverged | 5.2-12.2 (5 runs) |
  | hilti-exp14 | DM-VIO | 8.2-20.5 | 7.3-11.5, 1 diverged (4 runs) |
  | hilti-exp14 | ORB-SLAM3 | 6.7, 4 failed | 5.7-9.3, 2 failed (5 runs) |
  | hilti-uzh2 | DM-VIO | 62.5-76.8 | 70.2-132.5 (4 runs) |
  | hilti-uzh2 | ORB-SLAM3 | 7.7-25.3 | 7.7-11.1 (5 runs) |
- Build 15 (`65f9957`, coarse-to-fine tracking in the final stage) is not evaluated. The report
  stays on build 14.
