# Survey candidates 1-4, measured (4 Dec 2026, night)

The cheap candidates of `docs/OWN_VIO_SURVEY.md` that aim at a measured weakness, each built
as a switch that is off by default. With every switch off, the outputs are the same to the
byte as the unchanged sources on all 13 recordings (8 live chain, 5 full pass, seed 0).
Candidate 5 (camera delay by exposure) is in `eval/exposure_delay/`.

Recordings and judges as in every Swift check so far:
- **Live chain** (`scripts/live_check`, 5 seeds): the eight EuRoC exports, in cm from
  `euroc/reference_tum.txt` (ARKit), or from ORB-SLAM3 with IMU (`f_inertial.txt`) for the
  five object scans, as `scripts/eval_own_vio.py` does.
- **Full pass** (`scripts/final_check`, 3 seeds): five phone recordings, in cm from ARKit
  (`reference_check`).

`tools/run.sh <binaries> <label> [option=value...]` runs everything into `out/<label>/`, and
`tools/score.py <labels...>` makes the table. The paths in both are those of the night's
scratch folder; outputs are not kept.

| switch (option) | live chain mean / worst seed, cm | full pass mean, cm |
|---|---|---|
| all off | 4.36 / 5.31 | 23.27 |
| 1 geometric gate 0.5 / 1 / 2 px (`geoGate`) | 4.23 / 4.76, 4.55 / 5.59, 4.23 / 5.26 | 23.78, 22.97, 23.90 |
| 2 point by depth uncertainty 3.5 / 2.6 px (`triUnc`) | 4.30 / 5.02, 4.33 / 5.02 | 23.27, 23.86 |
| 3 lever arm (`lever=1`) | 4.37 / 5.33 | 23.89 |
| 4a extra stencil of half-width 0.25 s (`shortSpan=0.25`) | 4.25 / 5.37 | 25.26 |
| 4b stencils weighted by accelerometer noise, visual sigma 10 / 5 / 2.5 / 1 mm (`stencilVis`) | 4.23 / 5.11, 4.14 / 4.98, 4.09 / 4.92, 4.07 / 4.90 | 23.48, 23.25, 23.25, 23.27 |
| 4a + 4b at 5 mm | 4.17 / 5.29 | 26.85 |

Per recording: `summary.txt`. How far two runs of one setting differ: the three gate
thresholds scatter between 4.23 and 4.55 cm without growing with the threshold, so about
+-0.2 cm on the live mean and +-0.6 cm on the full pass is chance.

**Lever arm.** Estimated per run (`lever_arms.txt`), in the camera frame of the processed
frames. On ADVIO 15, mean of five seeds (0.082, 0.021, 0.000) m, 8.4 cm, seed spread
0.4-0.7 cm. ADVIO's Kalibr file puts the IMU at (0.076, 0.009, -0.006) m, 7.6 cm, in the same
frame: 1.5 cm apart, without the calibration being given to the fit (prior 10 cm about zero).
On the phone recordings 3 to 11 cm, steady across seeds within one recording but differing
between recordings, so there it also takes up other errors.

**Weighted stencils, new seeds.** Seeds 5-9 on the three long recordings, live chain, off against 1 mm: ADVIO 15 11.67 to 10.66, 9559 7.31 to 7.28, 76f5 7.50 to 6.34 cm (mean 8.83 to 8.10); ADVIO 15 and 76f5 better in all five paired seeds.

**Candidate 6** (scale-certainty test, `certain=`): see OWN_VIO, same section; stored path unchanged in all 40 runs, first live scale at 3.5 s instead of 6.0 s at 3 %.
