# How the report's numbers were computed (build 14)

Scripts behind the final report's tables and figures (app build 14, phonevio-app `b0bbd41`, frozen
22 Dec 2026). Each script's docstring says what it reads and writes. The report's data files
(`report/data/` in the Overleaf project) are copies of what these scripts write.

Checked on 25 Dec 2026: rerun from the stored runs, these scripts give the report's
`data/b14_*.json` files value for value, and the same pictures for Figs. 1 and 4-7 and the same
rows of Table 4. `build_final.sh b0bbd41` rebuilt the final stage, and the rebuilt binary gave a
byte-identical path to the stored run (V1_02, seed 0).

## Setup

- Install the package from the repository root: `uv sync`. Run the scripts as
  `uv run python eval/report/<script>.py`. They import `phonevio.bench` and `phonevio.evaluate` from
  this branch (4-DoF ATE and relative error).
- Large files live outside the repository in one work folder: `PHONEVIO_WORK`, default
  `~/vamr-eval`. It contains:
  - `broot/<folder>/`: one prepared sequence each. The `euroc/` export and the `recording/` in the
    app's format were made with `eval/ground_truth/make_export.py` and `make_recording.py`, with
    `recording/size.txt` (`ffprobe` width and height) beside it. The folder names are in
    `sequences.py`; `sets_report.yaml` lists the sequences for `phonevio.bench`.
  - `out/<variant>/`: the app's runs.
  - `bench/<seq>/{cpp,dmvio}/run<k>.txt`: ORB-SLAM3 and DM-VIO runs.
  - `bench14/`: the scores written here.
  - `places.pvoc`: the app's `PhoneVIO/places.pvoc` at `b0bbd41`.
- Tools:
  - Swift 6.1 for Linux and ffmpeg/ffprobe, for the builds.
  - ORB-SLAM3 at commit 4452a3c: mono-inertial, upstream settings, in Docker.
  - DM-VIO at commit e306328, with its own configs.

## Data

- EuRoC: all 11 flights. Development: MH_01 and V1_01. Test: the other nine.
- TUM-VI 512 px: room1-6 (development) and corridor1-5 (test).
- Hilti: exp14 basement 2 (2022) and UZH tracking area 2 (2021). Development only.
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
| ORB-SLAM3 and DM-VIO, 5 runs each | not in this folder (Docker runners on the evaluation PC) |

The time-offset test needs recordings with a shifted IMU clock in `broot/off-<seq>_off{m30,…}`.
They were made by shifting the IMU timestamps of the `recording/` by -30, -10, +10 and +30 ms.

## Scores, tables and figures

| Report element | Script | Output -> report data |
|---|---|---|
| Table 2 (PhoneVIO), Fig. 6, repeatability, development vs. test | `score_final.py main` | `bench14/main.json` -> `data/b14_main.json` |
| Sec. 4.3 ablation | `score_final.py odo`, `noloop`, `nofit` | `data/b14_{odo,noloop,nofit}.json` |
| Sec. 4.5 lever arm known vs. estimated | `score_final.py calib` | `data/b14_calib.json` |
| Table 3 (return to start on the corridors) | `return_to_start.py` | `bench14/rts.json` -> `data/b14_rts.json` |
| Sec. 4.2 PhoneVIO on the frames ORB-SLAM3 covers | `same_span.py <report data dir>` | `data/b14_same_span.json` |
| Sec. 4.2 live path (strictly live: 71 cm mean) | `score_live.py bench14/livefix.json` | `data/b14_livefix.json` |
| Sec. 4.5 time offset | `score_offsets.py data/offsets.json bench14/offsets.json` | `data/b14_offsets.json` |
| Table 4 (phone walks) | `walks.py <dir with unpacked walks> <out.json>`; `walks_arkit.py <walk dirs>` | `data/b14_walks.json` |
| Fig. 1 (walks 4 and 11) | `fig_teaser.py <walks dir> teaser_walks.pdf 8be5f9f6f0="4: 89.9 m in 91 s (16 Pro)" 5b80f42c8d="11: 156.2 m in 123 s (16)"` | `figures/teaser_walks.pdf` |
| Fig. 4 top views MH_04, V2_03 | `fig_traj.py traj.pdf` | `figures/traj.pdf` |
| Fig. 5 relative error | `fig_relerr.py data/scores_main.json bench14/main.json bench14/livefix.json relerr.pdf` | `figures/relerr.pdf` |
| Fig. 6 ratio to ORB-SLAM3 | `fig_ratio.py data/scores_main.json data/scores_hilti.json ratio.pdf bench14/main.json` | `figures/ratio.pdf` |
| Fig. 7 time offset | `fig_offset.py bench14/offsets.json offset.pdf` | `figures/offset.pdf` |

ORB-SLAM3 and DM-VIO scores (`data/scores_main.json`, `data/scores_hilti.json`) come from
`phonevio.bench` scoring of their runs on the evaluation PC; that step is not in this folder.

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
  byte-identical inputs, gave different paths (end gaps of 152 and 127 cm). The cause was not
  traced. The PC build is deterministic.
- DM-VIO crashed (`bad_alloc`) when rerun for Fig. 4, so it is left out of that figure.
- Build 15 (`65f9957`, coarse-to-fine tracking in the final stage) is not evaluated. The report
  stays on build 14.
