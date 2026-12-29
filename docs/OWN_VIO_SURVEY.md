# What other VIO systems and papers do that our own odometry does not (survey, 4 Dec 2026)

**Question** (user, 4 Dec 2026). Before our own odometry gets a name of its own, look through
the other implementations and the papers for techniques we have not taken into account.

**Method.** Our pipeline split into twelve building blocks with their defaults, plus the list
of what was already tried and failed (with the measured reason), written into one briefing
(`results/vio_survey_2026-12-04/BRIEFING.md`). Seven agents in parallel, each given the
briefing, read-only:

| Agent | Looked at | Read at |
|---|---|---|
| 1 | VINS-Mono, VINS-Fusion, VINS-Mobile (the iPhone port) | code at `90dabb5`, `be55a93`, `ab1c4ff`; papers arXiv 1708.03852, 1808.00692 |
| 2 | OpenVINS, MSCKF-VIO, R-VIO, LARVIO | code (shallow clones at fixed commits); Yang et al. 2022 arXiv 2201.09170 |
| 3 | Basalt, OKVIS2, Kimera-VIO (and GTSAM smart factors) | code at `0f3b2b52`, `a2ea0068`, `ce8c59b7`; the three papers |
| 4 | HybVIO, DM-VIO, SVO Pro, ROVIO | code; HybVIO, DM-VIO and ADVIO papers (not SVO's or ROVIO's) |
| 5 | papers: rolling shutter, time calibration, autofocus and OIS, phone IMUs, phone datasets | arXiv/DOI checked per paper |
| 6 | papers: initialisation, scale observability, loose vs tight coupling, bias, scale across losses, whole-recording fits | 27 papers, 7 abstract only |
| 7 | papers: tracking under fast motion, low light, outlier gates, keyframes, losses, loop closing, learned features on phones | arXiv/DOI/dblp checked per paper |

Rules given to every agent: a source for every claim (file and line at a commit, or arXiv id /
DOI and section); numbers only from text actually read, otherwise "(abstract only)"; check our
log and code before saying we lack something; licence of any code we might take. The agents'
full reports, each with its sources, are in `results/vio_survey_2026-12-04/` (outside git,
3900 lines). This file is the merged list. Items are the agents' findings and their estimates
of effort; nothing below has been built or measured by us unless it says "checked".

## Two findings that affect numbers we already have (checked)

- **ADVIO's lens distortion is ignored.** ADVIO's own Kalibr calibration for sequences 13-17
  (`calibration/iphone-03.yaml` in AaltoVision/ADVIO) gives radial-tangential
  [0.0366, 0.0803, 0.000783, -0.000215]; for 1-12, k1 0.0478, k2 0.0339. Checked on 4 Dec: our
  importer (`code/src/phonevio/importers/advio.py`) reads only f and the principal point, and
  the ORB-SLAM3 configs for advio-15 (`code/runs/advio-15*/orbslam3.yaml`) have k1 = k2 = 0.
  Recomputed: 24.6 px at a corner of the 1280 x 720 frame, 8.2 px at our 240 rows, 4.6 px at
  the middle of one edge, against an inlier limit of 1 px at 240 rows. "Lens distortion did
  not help" (OWN_VIO, 1 Dec night) was measured on the 17 Pro and the SE (k1 about 0.01 and
  0.006, about 1.9 px at the corner), not on ADVIO. Every ADVIO number so far, ours and
  ORB-SLAM3's, was computed with an uncorrected lens. Fix: undistort the tracked points in
  the importer (about 10 lines) and the ORB-SLAM3 yaml; then run ADVIO again before more ADVIO
  numbers go into the report. `OPEN_ITEMS.md`, "ADVIO's lens".
- **The lever arm between camera and IMU is real on phones.** The same file puts the iPhone 6s
  camera 7.6 cm from the IMU (`T_cam_imu`, y component 0.0756 m). Our model has no lever arm;
  the log names it as a suspect for the 5-11 cm that the whole fit stays from ARKit in good
  light (OWN_VIO, 2 Dec later, "something our model leaves out (the lever arm ...)"). Item 4
  below.

## What came up from several sources independently

- **A geometric gate in the Swift tracker** (block 1): five sources (VINS, OpenVINS/msckf_vio/
  R-VIO, Kimera, HybVIO, Kneip et al. BMVC 2011). Our median-motion gate replaced Python's
  geometric gate on 28 Nov and was never compared with it.
- **Accepting a point by its depth uncertainty rather than a fixed 2 deg angle** (block 4):
  OKVIS2's `updateLandmarks` and SVO's depth filter (ROVIO adds points at once with a depth
  prior). Aimed at the measured cause of losses in turns: at the 17 Pro loss 10 points had a
  3D position where 12 are needed, while 280 tracks were just short of the angle.
- **Weights from the misfit actually reached, not from assumed noise** (block 9): DM-VIO's
  dynamic visual weight and Ovrén & Forssén (CVPR 2018). A new angle compared with our failed
  per-frame weights by brightness and point count.
- **The lever arm** (blocks 7, 9): OpenVINS estimates it, Yang et al. 2022 show when it is
  observable, ADVIO's calibration gives 7.6 cm.

## Candidates by building block

Effort in lines of Swift is the agents' estimate. "Source" gives the agent's report
(`impl_vins`, `impl_openvins_msckf`, `impl_basalt_okvis_kimera`, `impl_hybvio_dmvio_svo_rovio`,
`papers_sensors_rs_timing`, `papers_init_scale_imu`, `papers_frontend_robustness`), where the
file and line or the paper section is given.

### First: cheap, aimed at a measured weakness

**Measured on 4 Dec 2026, night** (`docs/OWN_VIO.md`, "The survey's cheap candidates,
measured"; `eval/survey_candidates/`, `eval/exposure_delay/`). Each a switch, off by default,
same bytes when off:
- 1 geometric gate: within chance at 0.5, 1 and 2 px (live chain 4.23-4.55 against 4.36 cm).
- 2 depth uncertainty (OKVIS2 form): within chance at 2.6 and 3.5 px.
- 3 ADVIO distortion: fixed in the importer; our method moves away from ARKit with it (open,
  `OPEN_ITEMS.md`, "ADVIO's lens").
- 4 lever arm, in the alignment only: no change in accuracy; estimated on ADVIO at 8.4 cm
  against Kalibr's 7.6 cm (1.5 cm apart). Not built into the whole fit.
  Update 5 Dec: what the whole fit misses was the point. With the accelerometer moved to the
  camera centre before the whole fit (known r, or the alignment's estimate), EuRoC/TUM-VI full
  pass 8.5 / 3.9 / 7.33 cm become 6.01 / 3.62 / 4.32 (known) and 6.28 / 4.59 / 4.31
  (estimated, now the default); see OWN_VIO "The lever arm in the pass".
- 5 weighted stencils: helps the live chain (4.36 to 4.07 cm, confirmed on new seeds), full
  pass level. Shorter 0.25 s stencils: worse on the full pass (23.3 to 25.3 cm).
- 7 delay by exposure: the one usable pair goes the other way, within its uncertainty; not built.
- 6 observability test (relative scale sigma of the linear fit): the live scale comes 2.5 s earlier at 3 % at about the same quality; stored path unchanged.
- 11 map reuse in the live chain (5 Dec, EuRoC against ground truth): the map's lost points searched
  for by patch correlation where it predicts them (1.95 px median error); 0.6 % found, ATE level
  within the seed spread (MH_01 33.1 vs 37.4, V1_01 23.0 vs 20.4 cm; void since 22 Dec, wrong gyro axes in the check). Off; a descriptor per point
  would be the next try.

| # | Block | What | Evidence in the source | Our state | Effort | Source |
|---|---|---|---|---|---|---|
| 1 | 1 | Geometric gate: 2-point RANSAC with the gyro rotation (our map-start solver), about 1 px, before the median gate. HybVIO's form: if a rotation-only model explains >= 90 % of the tracks, no translation model; drop all below 30 % inliers | HybVIO: SenseTime 44.6 to 51.3 mm without its gate, TUM room better without it (small, mixed); none of the others measured it alone | median gate only, never compared | 50-80 | all four impl, frontend |
| 2 | 4, 3, 8 | Point accepted by depth uncertainty: OKVIS2 `(minD - 3/sqrt(lambda_min(H)))/minD > 0.15`, not yet accepted points enter with a Cauchy loss; or SVO's inverse-depth seed with inlier probability | no ablation in either source | fixed 2 deg (U-shaped optimum) | 60-250 | impl_basalt_okvis_kimera, impl_hybvio |
| 3 | evaluation | ADVIO distortion (above) | checked | ignored | 10 | papers_sensors |
| 4 | 7, 9 | Lever arm r: IMU at camera + R(t) r; three linear unknowns in the alignment's equations (coefficients from the known rotations' second differences), three in the whole fit | Yang et al. 2022 Table 3: unobservable only under pure translation or about one rotation axis; agents' arithmetic: at 90 deg/s and r = 3-5 cm, 0.07-0.12 m/s^2, the size of our bias prior | not modelled; log names it as suspect | 40-200 | impl_openvins, papers_sensors |
| 5 | 7 | Each accelerometer equation weighted by its propagated IMU covariance, and shorter spans, so that maps under 1-2 s get scale equations of their own | Campos et al. ICRA 2020: init in about 2.2 s, scale error 5.29 % against 22.05 % for VINS-Mono's init | every equation 1 cm, spans 0.5 and 1 s | 60-100 | papers_init |
| 6 | 7 | Observability test before trusting a scale value: mean acceleration under 0.5 % of g (Campos, Zuñiga-Noël), or the singular-value ratio settling (Cerezo, Lee & Civera 2025, arXiv 2511.18910); hold a weak 3-s value to its neighbours, start the live fit by the test instead of after 4 s | Cerezo: 0.48 s windows against 2.16 s for Campos | fixed 4 s, every 3-s value free within 15 % | 40-80 | papers_init |
| 7 | 11, 9 | Camera delay depending on exposure: `d0 + 0.5 exposure` | Qin & Shen IROS 2018: about 0.5 ms delay per ms exposure. Our fit: -0.1 to +0.2 ms on four good-light recordings, +4.9/+5.8 on the dark one (exposure 16.6 ms); `camera.csv` switches between 10.0 and 16.6 ms. Test first: fit the delay per exposure stretch | one constant delay | test from existing data; model 20-40 | papers_sensors |
| 8 | 9 | Weights from the misfit reached: DM-VIO scales all visual terms by (theta/e)^2 when the RMS misfit e exceeds theta; Ovrén & Forssén set each sensor's sigma so its residuals come out standardised | DM-VIO, TUM-VI slides: 15 of 15 runs good with it, 4 of 15 bad without. Ovrén & Forssén: endpoint 37.95 m with noise-only weights against 0.22 m. Risk: on our dim recording the bad points fit each other, so the misfit may not show it | weights tuned against ARKit; per-frame weights by brightness failed | 20-60 | impl_hybvio_dmvio, papers_init |

### Second: plausible, less direct evidence or larger

| # | Block | What | Evidence / caveat | Effort | Source |
|---|---|---|---|---|---|
| 9 | 7, 9 | Accelerometer bias that may drift (HybVIO: mean reversion 0.1/s) | HybVIO without it: SenseTime 44.6 to 148 mm, EuRoC mono 0.18 to 1.1 m. Against: the phone papers (Solin et al., PIVO) keep the bias constant per recording | 40 | impl_hybvio, papers_init |
| 10 | 8 | Plausibility checks that call a map broken (VINS-Mobile: bias > 1, step > 1 m, rotation > 40 deg); for us map rotation against the gyro, map speed against what the accelerometer allows | thresholds would come from our recordings; aims at maps that are silently wrong in the dark | 60-100 | impl_vins |
| 11 | 1, 3 | Find dropped map points again by projection: predict, gate (view change < 35 deg, distance change < 50 %), search within 3 + 0.06 f px with KLT on a stored patch | OKVIS2 `matchToMap`, no isolated evidence. Helps points lost during normal tracking; not after a turning loss (the old map is then out of view, OWN_VIO) | 150-250 | impl_basalt_okvis_kimera; doubt in frontend |
| 12 | 1 | Dim light in the detector: a corner threshold per image cell (Basalt: FAST 40 down to 5 per empty 50 px cell), or a threshold that follows the measured noise (Shin et al. IROS 2019, arXiv 1907.12646: noise from one 3x3 convolution; DSO: local median gradient + 7) | Shin Table I: 1.8 against 2.5 deg rotation error with the noise term. Ours is relative to the strongest corner and `minTexture` is fixed on the normalised image | 40-50 | impl_basalt, frontend |
| 13 | 1 | Cap the gain of the brightness normalisation (VINS: CLAHE, clip 3, 8 x 8 tiles); ours reaches 8-12x in flat dark regions | VINS-Fusion switched CLAHE off; no numbers anywhere | 5 | impl_vins |
| 14 | 1, 9 | Remove the sensor's fixed pattern from the recording itself: per-pixel temporal mean of the high-passed dark frames while the camera moves, subtracted before normalising | (abstract only; from infrared-sensor correction: Harris & Chiang 1999, Zhang & Zhao 2008). Aims at the measured cause of the size error in the dark. First check whether a stable pattern survives the phone's processing | 80 | frontend |
| 15 | 9 | Inertial-only step before the whole fit (Campos, ORB-SLAM3): poses fixed, solve velocities, biases, gravity, scale; then the full fit | aims at slow convergence along the gyro bias (100 iterations, 10/3/1 schedule); the good-light result should not change | 150 | papers_init |
| 16 | 10, 7 | Loop constraints with size (Sim(3)) and a scale unknown per map segment in the loop's spread | Strasdat, Montiel & Davison RSS 2010: a 1:0.37 scale change left by a 6-DoF graph, corrected by Sim(3) in one iteration; log names "the size between the two visits" as missing | 200 | frontend |
| 17 | 10 | Loop candidates by appearance (inverted index over our 256-bit descriptors, or Basalt's hash bag of words) and gravity-aligned BRIEF; VINS-style heading in the pose graph | ours searches by odometry position (1 m + 5 %/m), which a lost map of wrong size can push past; DBoW2 is already in Swift from the ORB-SLAM3 port | 160 | frontend, impl_vins, impl_basalt |
| 18 | 8, 2, 7 | Closed-form dynamic initialiser per new map (Dong-Si & Mourikis, as in OpenVINS `ov_init`): features, velocity, gravity from about 2 s, |g| exact through a degree-6 polynomial | gives a new map its own scale instead of the speed before the loss; needs translation after the loss | 250-400 | impl_openvins |
| 19 | 1 | Descriptor check against a track's first sighting (LARVIO: cut at > 58 of 256 bits) | aims at the drift along long tracks (misfit factor about 1.4); may cut good tracks in dim frames | 80-150 | impl_openvins, frontend (Stone et al.) |
| 20 | 1 | Several KLT starts for failed points under fast motion (ROVIO: up to 9 over the predicted uncertainty) | measure first whether tracks in fast turns die in KLT or leave the image | 40 | impl_hybvio_rovio |
| 21 | 3, 9 | Gyro bias from feature bearings with a translation-aware cost (He et al. CVPR 2023, smallest eigenvalue of the epipolar-normal matrix) | removes the defect of our route (b) in "The bias first"; their own simulation: about 0.01 rad/s from 10 keyframes, the size of our bias | 150 | papers_init |
| 22 | 5, 6 | Keyframes by covered image area (OKVIS2: overlap < 0.6), window chosen by co-visibility (OKVIS2, Basalt); track thinning by age (VINS: keep the longer track within 30 px) | small at our default, where the BA only removes outliers | 20-50 each | impl_basalt, impl_vins |
| 23 | 12 | Show the rolling-shutter model on TUM RS-VI (global and rolling shutter of the same motion, row time 29.47 us) | for the report: our correction and `estimateCamera` checked where the readout is ten times ours; app default stays off | loader 100 (Mac) | papers_sensors |
| 24 | 1 | OIS diagnostic: regress the tracker's unexplained motion on the gyro prediction; a slope below 1 means OIS | DeepOIS: gyro-predicted motion about 50 % worse on an OIS phone; DIME-Net: intrinsics change about 0.19 px at our size | analysis only | papers_sensors |

### Large or out of the phone's budget

- An MSCKF update only during a map loss (OpenVINS `UpdaterMSCKF`, GPLv3): tracks without a 3D
  point against IMU-propagated clones, so velocity and scale carry across the gap. 800-1500
  lines; does not help turns on the spot; stage 3e argues against tight coupling as the main
  engine, not as a bridge.
- Scale for a new map from one depth image (Zhou et al. ECCV 2022, Merrill et al. RSS 2023:
  5.8 % against 57.6 % scale error with 0.5 s windows; 72-200 ms per network run), or from
  LiDAR on Pro phones. Our log: LiDAR on points stuck to the sensor's pattern hurt the fit in
  the dark, and stage 3 set the goal of metres without LiDAR.
- Learned features: XFeat (Apache-2.0, 27 fps on a laptop CPU) as a loop-closing descriptor
  only; AirVO and SuperVINS need a GPU or stereo.

## Looked at and not useful for us (reason in the reports)

Zero-velocity updates in every form found (OpenVINS, LARVIO, HybVIO, Kimera): no still moment
in any gap. Static initialisers: assume a start at rest. Delayed marginalisation, square-root
marginalisation, first-estimate Jacobians: we do not marginalise. DSO's photometric
calibration: our failure in the dark is the sensor pattern, not brightness change. SVO's
sparse image alignment and Kimera's rotation-predicted KLT start: the gyro prediction does it.
Kimera's time aligner and HybVIO's time shift: our `CameraDelay.swift` and the whole fit do
more. GTSAM smart factors: our BA already eliminates points first. Basalt's spline time
calibration: needs a target. OKVIS2's IMU noise on saturation: hand-held motion stays far
below the sensor's range. Pyramidal KLT: tried and dropped by us.

## For the report

- **The survey supports loose coupling.** He et al. (CVPR 2023): their loosely coupled variant
  0.15 scale RMSE against 0.23 for the tightly coupled one. ORB-SLAM3 runs a separate
  scale-only refinement every 10 s on top of its tight system. VINS-Mobile weights the phone
  accelerometer about as our Python tight BA did, which stage 3e found to bend the path where
  vision is precise (agent's arithmetic from VINS-Mobile's covariance propagation).
- **No other system does more on loss of tracking.** Basalt has no lost state, OKVIS2's lost
  handling is commented out ("lost component handling currently disabled. Re-introduce!"),
  Kimera falls back to the IMU pose. All three avoid "losing a map" only because the
  accelerometer is in the window, and all three initialise assuming the device is at rest,
  which a hand-held phone is not.
- **Our sensor-side numbers match the best published.** Camera delay to 0.2 ms (Qin & Shen:
  0.36-0.68 ms RMSE in simulation; Jia & Evans: 0.14-0.33 ms on a Nexus S). Our readout of
  2-4 ms is about ten times shorter than the classic rolling-shutter phones (Guo et al. RSS
  2014: about 30 ms on a Samsung S4, where ignoring it raised the loop error from 0.59 % to
  1.88 %); that explains why the correction changes nothing for us.
- **Cite VINS carefully: paper and code differ in six places.** Rotation compensation of the
  keyframe parallax (paper yes, code commented out); initialisation thresholds (paper 20
  compensated px, code 30 uncompensated); loss (paper Huber, VINS-Mono code Cauchy); the "too
  few features" failure check, the unit-sphere residual and the IMU excitation check are
  disabled in the code.
- **HybVIO has no ADVIO tables** (the briefing assumed so); its phone results are on SenseTime
  (HybVIO 30.3 mm, VINS-Mono 43.1, SenseSLAM 31.2). ADVIO's own paper shows PIVO and ROVIO
  diverging on many iPhone sequences. Basalt's, OKVIS2's and Kimera's EuRoC numbers are all
  stereo.

## Licences

GPL-3.0: VINS-Mono, VINS-Fusion, VINS-Mobile, OpenVINS, R-VIO, HybVIO, DM-VIO, SVO Pro (asks
for contact for commercial use). BSD: Basalt and OKVIS2 (3-clause), Kimera (2-clause), ROVIO
(3-clause); OKVIS2's BRISK and DBoW2 submodules not checked. **No code from:** msckf_vio
(Penn licence, research use only, no distribution) and LARVIO (no licence file, "academic use
only", derived from msckf_vio): ideas only. Every item above is small enough to be written
from its equations.

## Disagreements between the agents

- Re-finding map points by projection (item 11): first place for the Basalt/OKVIS2 agent, low
  value for the front-end papers agent because the old map is out of view after a turning
  loss. Both are right for different cases: dropped points during normal tracking against the
  map after a loss.
- Drifting accelerometer bias (item 9): large effect in HybVIO, constant bias in the phone
  papers. Only a test on our recordings decides.
