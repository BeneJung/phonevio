# Our own method against real ground truth (4 Dec 2026, night)

Criterion since 4 Dec 2026 (user): accuracy against real
ground truth (EuRoC, TUM-VI, TUM RGB-D), precision (spread over seeds), return-to-start
error, and logical/mathematical correctness; ARKit only as information.

- `make_export.py <ASL sequence> <out>`: a EuRoC sequence as the export our Swift checks read
  (times shifted to whole seconds before the first IMU sample; cam0 radial-tangential lens and
  `R_imu_cam` from `T_BS`; ground truth moved from the body to the camera centre).
  Exports in `code/runs/euroc-{MH_01,V1_01}_easy/euroc` (outside git). The sequences come
  from the EuRoC page (https://projects.asl.ethz.ch/datasets/euroc-mav/, ASL format; single
  sequences are no longer offered, so MH_01_easy and V1_01_easy were cut out of the machine
  hall and Vicon room packages with range requests); TUM-VI room1 at 512 px
  (`dataset-room1_512_16`) from https://cvg.cit.tum.de/data/datasets/visual-inertial-dataset.
  Unpack them anywhere outside the repository; `make_export.py` and `make_recording.py` take
  the sequence folder as their first argument.
- `score.py <export> <outs...>`: ATE as RMSE after SE3 alignment (our method is metric, as
  ORB-SLAM3's inertial modes); Sim3 ATE and scale for information; ground truth interpolated
  at our frame times; 5 seeds, median, range, sd. The same conventions as ORB-SLAM3's
  own evaluation of its inertial modes.
- TUM-VI is not in: the checks read only the radial-tangential lens; TUM-VI needs the
  equidistant fisheye. TUM RGB-D has no IMU.

Live chain (`scripts/live_check`, `lens=1`, seeds 0-4), SE3 ATE in cm:

| setting | MH_01 median (range, sd) | V1_01 median (range, sd) |
|---|---|---|
| standard | 37.4 (27.0-42.0, 6.3) | 20.4 (16.4-24.1, 2.9) |
| 480 rows (`height=480`) | 45.5 (38.1-47.5, 3.6) | 34.0 (31.8-39.3, 2.8) |
| stencils weighted by noise (`stencilVis=0.001`) | 34.5 (24.2-39.2, 5.9) | 20.8 (17.0-25.0, 3.1) |
| both | 38.8 (33.0-42.0, 3.7) | 31.3 (29.2-36.4, 2.7) |
| without the lens (seed 0) | 211.6 | 288.6 |
| ORB-SLAM3 C++ mono-inertial, for comparison | 7.1 (6.9-9.6), 75 % of frames | 3.5 (3.3-4.2) |

Scale (ground truth / ours) 1.03-1.07 on MH_01, 0.97-0.99 on V1_01; Sim3 barely below SE3,
so the error is in the shape. Over windows aligned on their own (standard, 5 seeds): 10 s
windows 4.3 / 3.3 cm median (MH_01 / V1_01), 30 s windows 10.1 / 8.3 cm, scale per window
+-4 % (p10-p90). Locally as good as ORB-SLAM3 over the whole sequence; the error is drift.
ORB-SLAM3 keeps it down on EuRoC by seeing old map points again (the drone flies through the
same room repeatedly); our tracker never finds a lost point again, and loop closing is off.

## The full pass (whole fit, loop closing)

`make_recording.py <ASL sequence> <out>` writes the sequence as an app recording for
`final_check` (the app's pass after a recording): `rgb.mp4` (H.264, crf 10), `odometry.csv`
with times and intrinsics and no pose columns (the ground truth cannot reach the pass as
ARKit's path), `imu.csv` turned into the axes of a phone with the pass's camera mounting, in
g with Core Motion's sign. Lens by `k1=-0.28340811 k2=0.07395907`; EuRoC's tangential terms
(about 2e-4) and the 6.5 cm lever arm are left out. Exports in
`code/runs/euroc-{MH_01,V1_01}_easy/recording` (outside git).

Full pass, seeds 0-4, SE3 ATE in cm, median (range, sd); Sim3 and scale (ground truth / ours)
median; coverage 99.9 % in every run:

| setting | MH_01 | Sim3 | scale | V1_01 | Sim3 | scale |
|---|---|---|---|---|---|---|
| standard | 26.6 (25.0-29.7, 1.9) | 22.3 | 1.040 | 17.0 (15.0-21.1, 2.7) | 17.0 | 0.998 |
| loop closing (`loop=1`) | 20.1 (15.8-20.6, 2.3) | 7.1 | 1.044 | 9.3 (7.8-9.7, 0.8) | 6.9 | 1.034 |
| whole fit (`wholeFit=1`) | 27.4 (27.0-27.8, 0.3) | 25.3 | 1.025 | 4.8 (4.8-4.8, 0.0) | 4.6 | 1.007 |
| loop closing + whole fit with loops (`loop=1 wholeFit=1 wholeFitLoops=1`) | **8.5 (7.9-8.9, 0.4)** | 4.0 | 1.018 | **3.9 (3.7-3.9, 0.1)** | 3.4 | 1.010 |
| ORB-SLAM3 C++ mono-inertial | 7.1 (6.9-9.6), 75 % of frames | | | 3.5 (3.3-4.2), 96 % | | |

With loop closing and the whole fit our method is as accurate as ORB-SLAM3 mono-inertial on
both sequences, over all frames instead of 75 / 96 %, and steadier between seeds (sd 0.1-0.4
against a range of 2.7 / 0.9 cm). Loop closing alone fixes the shape (Sim3 22 to 7 cm on
MH_01) but leaves 3-4 % of scale; the whole fit alone fixes V1_01 but not MH_01, where the
drift needs the loops; together the scale comes within 1-2 %.

## TUM-VI room1 (fisheye)

`make_recording.py <dataset-room1_512_16> <out> <ORB-SLAM3 Monocular-Inertial/TUM-VI.yaml>`:
camera and `IMU.T_b_c1` from ORB-SLAM3's settings (KannalaBrandt8), ground truth from `mocap0`;
the 16-bit images become 8 bit in the video. The pass takes the equidistant model with
`fisheye1..4` (`RecordingPassConfig.fisheye`, `lens.txt`); points farther than
`fisheyeMaxDeg` (60) from the axis are not handed to the odometry, since its grid and the
whole fit measure misfit on the image plane. Without a fisheye the pass is unchanged to the
byte (76f5 with both switches off, EuRoC V1_01 with both on).

Full pass, SE3 ATE in cm, 5 seeds (limits 50 and 75 deg: 3 seeds):

| setting | room1 median (range, sd) | Sim3 | scale |
|---|---|---|---|
| loop closing and whole fit off | 61.4 (50.6-84.2, 12.6) | 53.5 | 0.75 |
| standard since 4 Dec (both on) | **7.33 (7.29-7.37, 0.03)** | 5.9 | 1.044 |
| fisheye limit 50 deg | 7.76 (7.76-7.86) | | |
| fisheye limit 75 deg | 7.53 (7.53-7.56) | | |
| ORB-SLAM3 C++ mono-inertial | 3.85 (3.3-4.1), 96 % of frames | | |

Twice ORB-SLAM3's error here, most of it scale: 4.4 % short. EuRoC came out short too (1.8 %
on MH_01, 1.0 % on V1_01), always in the same direction; the camera-IMU lever arm the
adapters leave out (6.5 cm EuRoC, 9 cm TUM-VI) is the first suspect. The map broke 23 times
(88 % of frames by vision).

## What the left-out lever arm costs (5 Dec 2026)

The adapters leave the camera-IMU lever arm out (our model has none). `make_recording.py
--imu-at-camera` moves the accelerometer to the camera centre instead (f_cam = f_imu + alpha x r
+ w x (w x r), alpha from the gyro by central differences, smoothed over 5 samples): the same
data with the lever arm taken out exactly. Full pass, standard (loop closing and whole fit on),
SE3 ATE in cm, 5 seeds:

| sequence | lever arm left out | IMU at the camera | ORB-SLAM3 mono-inertial |
|---|---|---|---|
| EuRoC MH_01 | 8.5 (7.9-8.9), scale 1.018 | **6.01 (5.63-6.16)**, scale 1.010 | 7.1 (75 % of frames) |
| EuRoC V1_01 | 3.9 (3.7-3.9), scale 1.010 | **3.62 (3.29-3.87)**, scale 1.008 | 3.5 |
| TUM-VI room1 | 7.33 (7.29-7.37), scale 1.044 | **4.32 (4.31-4.32)**, scale 0.999 | 3.85 (96 % of frames) |

The lever arm (6.5 cm EuRoC, about 9 cm TUM-VI) was most of the remaining error; the scale
error on TUM-VI goes from 4.4 % to 0.1 %. Estimating it in the alignment only (`lever=1`)
changes nothing (room1 7.30): the whole fit, which sets the final path, has no lever arm.
Next: the lever arm in the pass itself (known or estimated), since phones have one too
(ADVIO's iPhone 6s: 7.6 cm by Kalibr).

### In the pass (5 Dec 2026)

`RecordingPassConfig.leverArm` (known; `final_check leverX=.. leverY=.. leverZ=..`, the
options `make_recording.py` writes to `lever_arm.txt`) or `estimateLeverArm` (default on;
`leverEstimate=0` turns it off). Full pass, 5 seeds, SE3 ATE in cm:

| sequence | left out | known | estimated (default) |
|---|---|---|---|
| EuRoC MH_01 | 8.5 | 6.01 (5.63-6.16) | 6.28 (6.05-6.57) |
| EuRoC V1_01 | 3.9 | 3.62 (3.29-3.86) | 4.59 (4.29-4.70) |
| TUM-VI room1 | 7.33 | 4.32 (4.31-4.32) | 4.31 (4.31-4.34) |

To run a sequence with its calibrated lever arm:
`final_check <recording> <out.txt> seed=0 $(cat <recording>/lens.txt) $(cat <recording>/lever_arm.txt)`.
