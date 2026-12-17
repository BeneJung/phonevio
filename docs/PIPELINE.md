# The laptop pipeline in detail

The details of `phonevio run` that the README leaves out: thresholds, acceptance rules,
outputs, what is ours and what is taken over, and how it was checked. Carried over on
17 Dec 2026 from the team's Overleaf note "02 Pipeline" (26 Nov), checked against the code.
The README has the overview ("What `run` does", "How the self-calibration works",
"Limitations"); numbers for the app's Our VIO are in [OWN_VIO.md](OWN_VIO.md).

Slide references: VAMR 2026 lectures, `L05 s19` = lecture 5, slide 19 (L12-L14 from 2025).

## Checks (`checks.py`, `imu_noise.py`)

| Check | Rule | Constant |
|---|---|---|
| IMU at rest | Longest window of at least 2 s with gyro spread < 0.02 rad/s, \|mean\| < 0.1 rad/s and spread of \|a\| < 0.08 m/s². Its gyro mean is the bias, std / sqrt(f_IMU) the noise density (Kalibr's noise model). With `--imu-noise-from-static` the densities go to ORB-SLAM3, inflated 5×; random walks stay generic (they need hours of data) | `imu_noise.py` |
| Blur and skew from the gyro | Image speed f·\|ω⊥\| + r·\|ω_z\| (pan/tilt plus roll at the corner, radius r), × exposure = blur, × readout = skew, at 480 px. Warns when spans of at least 0.3 s above 5 px blur or 10 px skew make up more than 5 % of the recording. Without logged values: exposure 10 ms, readout 20 ms. Needs no image processing (L02 s19, s44) | `BLUR_MAX_PX`, `SKEW_MAX_PX`, `TYPICAL_EXPOSURE_S` |
| Image noise | Immerkær: the 3×3 kernel [1 −2 1; −2 4 −2; 1 −2 1] (difference of two Laplacians) cancels structure and leaves white noise; evaluated on the flatter half of the image. Warns above 3 grey levels (L04) | `NOISE_MAX` |
| Sharpness | Variance of the Laplacian after a Gaussian blur (σ = 1 px); without smoothing a noisy dark image passed for sharp. Warns below 8 | `SHARPNESS_MIN` |
| Corner coverage | Shi-Tomasi corners (L05) in a 4×4 grid (bucketing, L06 s66); warns when fewer than half the cells hold at least 3 | |
| Repetitive texture | SIFT features of one image matched against themselves; a feature with a near twin elsewhere (descriptor distance < 200) counts as repeated. Warns above 50 % (L01 s67, L06 s71) | `REPETITIVE_DESC_DIST`, `REPETITIVE_MAX` |

Noise, sharpness and repetition thresholds were set on five phones (iPhone 6s, two iPhone 15
Pro, Pixel 5, Galaxy S20) and degraded copies: real recordings gave 0.2-0.8 grey levels noise,
sharpness 18-45 and 4-31 % repetition; the degraded copies 5.5 (dark and noisy), 2.9 (blurred)
and 96 % (tiled).

## Self-calibration (`selfcalib/`)

- **Camera rotation rate.** Frame pairs about 66 ms apart (consecutive frames turn less than
  the estimate's own error). Shi-Tomasi corners, KLT forward and backward. Two models with
  RANSAC: rotation only on the bearing vectors (2-point, Kabsch; L09 s60, about 16 instead of
  145 iterations) and the essential matrix (5-point, Nistér). The rotation model wins unless it
  has fewer than 85 % of the essential matrix's inliers (`ROTATION_MODEL_INLIER_RATIO`). Per
  pair it is closer to the calibrated gyro than the essential matrix alone (median 0.016 vs
  0.047 rad/s in simulation, 0.055 vs 0.060 on ADVIO-15). Choosing by remaining parallax was
  worse, because rolling-shutter skew looks like parallax. ω_c = −log(R)/Δt.
- **Gyro rate.** The gyro is integrated once, so the mean rate over any interval is
  (G(t_b + td) − G(t_a + td)) / (t_b − t_a).
- **Time offset, coarse.** Grid over ±0.5 s maximising the normalised cross-correlation of
  \|ω_c\| and \|ω_g\|. Ambiguous if a second local maximum at least 100 ms away reaches 90 %
  of the best (`PEAK_RATIO_MAX`); real recordings give 42-74 %, purely periodic motion above 90 %.
- **Rotation, bias, offset, fine.** Four alternating rounds: Kabsch with Huber weights for
  R and b, then a 1-D search for td on the same sum. td's uncertainty from the cost's curvature,
  plus td estimated on each half of the recording. R snapped to the nearest of 24 axis-aligned
  rotations.
- **Readout.** Each tracked point gets its own time, t_frame + td + (v/H − ½)·t_r; t_r is fitted
  so that gyro-predicted and observed motion agree (robust least squares).
- **Distortion k1.** Radial only (L02 s71-72). Only rotation-model pairs with less than 0.5 px
  parallax (walking forward moves points radially and would look like distortion). k1 makes the
  undistorted rays satisfy f2 ≈ R_gyro·f1. Simulation: 0.08 found as 0.0815, −0.10 as −0.098.

**What is used.** The offset only if the correlation is at least 0.6, its uncertainty under
3 ms and the second peak under 90 %; the rotation only if it is within 8° of an axis-aligned
mounting and the phone turned about at least two axes; the readout counts as observable when
the model explains at least 3 % more image motion than without; k1 only if it moves the
corner by more than 1 px, lowers the cost and both halves agree. Otherwise defaults are used
and the run says so. Each value's origin is written to `euroc/calibration.json`.

**Motion checks from the same tracks.** Overlap: share of corners tracked forward and back
(warns under 50 %, or when more than 20 % of pairs fail). Static scene: share of tracks that
are inliers of the chosen model (warns under 70 %; people, screens, mirrors; L09). Parallax:
image motion left after removing the best rotation, in the best 2-s window of the first
10 s; under 1 px per pair the phone only turned, and monocular initialisation needs a
baseline of about 10-20 % of the scene depth (L10 s23-25, s34).

## Convert and run ORB-SLAM3

- EuRoC export: `t_imu = t_cam + td` (Kalibr's sign), short side 480 px, at most 30 Hz. The
  ORB-SLAM3 settings file is written from the calibration: pinhole, k1 if used, mounting
  rotation, camera-IMU translation zero, generic IMU noise (or measured), `loopClosing`.
- ORB-SLAM3 is pinned to upstream commit `4452a3c` (`docker/orbslam3/Dockerfile`). The
  algorithm is unchanged; the build patches are C++14, no `-march=native`, no viewer.
- The runner starts `mono_inertial_euroc` (or `mono_euroc`) in the container with a time
  limit of 90 s + 0.1 s per input frame and reads the log (map resets, initialisation). If
  inertial initialisation fails it falls back to monocular.
- **Metric scale of a monocular run** (`monoscale.py`, loosely coupled, L13 s18-19, s23). Over
  2-s windows s·(p(t) − p(t0)) − v0·(t − t0) − ½·g·(t − t0)² equals the doubly integrated,
  rotated accelerometer: linear in s, g and one v0 per window, then \|g\| fixed at 9.81. The IMU
  is integrated rather than differentiating the camera path twice (that amplifies the
  camera's noise and biases s low). No accelerometer bias: without much rotation it cannot be
  told from gravity. Used only if both halves agree. Synthetic data: within 3 %. ADVIO-15:
  first half 3.09 vs 3.16 from ARKit, second half 1.75 vs 2.84, so not used there.

## Evaluate

- The path is interpolated onto the reference and aligned with Umeyama, rigid (SE3) and with
  scale (Sim3). Output: ATE (RMSE), scale, path length, start-to-end distance, also as a share
  of the path (visual odometry typically drifts 0.1-2 %, L01 s66; drift only with loop
  closing off).
- **Did the walk end at its start?** SIFT with Lowe's ratio 0.8 (L06), essential matrix with
  RANSAC (L09), the relative rotation removed; the median remaining angle between rays is the
  parallax. Under 15° (`LOOP_MAX_PARALLAX_DEG`, tan 15° ≈ a quarter of the distance to the
  scene) counts as the same place. Measured: ADVIO-15 (ends 2.5 m from its start) 39-64°;
  iPhone 15 Pro object scans ending 12-18 cm from the start 6-12°.
- `phonevio repeat` because ORB-SLAM3 is not deterministic (RANSAC, threads; L10 s68, s70).

## Run folder `runs/<name>/`

| File | Content |
|---|---|
| `viewer.html` | One offline file: current image with corners, features over time (tracking gaps in red), local and full path against the reference, with a time slider (layout of the mini-project figure, L01 s62) |
| `trajectory.png` | The plot, drawn after Sim3 alignment (so it hides a scale error) |
| `summary.json` | Path length, start-to-end distance and share, the start-to-end check, errors, scale |
| `f_inertial.txt` / `f_mono.txt` | ORB-SLAM3's path (time, position, orientation); `kf_*.txt` its keyframes |
| `f_mono_metric.txt` | Monocular only: the path in metres from the accelerometer, if trusted |
| `f_own.txt` | With `--engine own` |
| `euroc/`, `euroc/calibration.json` | Converted data; the calibration used, with the origin of each value |
| `orbslam3_*.log` | ORB-SLAM3's output |
| `timing.json`, `features.json` | Time per step; the feature switches in use |
| `repeat-<mode>/`, `ablation/` | From `repeat` and `ablate`: one folder per run, JSON and boxplots |

## How it was checked (26 Nov)

- **Simulation** (`phonevio simulate`): time offset recovered within 2 ms, readout within
  4 ms, k1 within 0.01.
- **ADVIO-15**: the offset of −316.5 ms agrees with an independent estimate from ARKit's
  orientations (−314 ms). With it ORB-SLAM3 runs inertial; without it, it does not (18 map
  resets).
- **Against Kalibr on ADVIO-15** (ORB-SLAM3 with the dataset's Kalibr values, about 40 runs):
  accuracy depends mainly on when ORB-SLAM3 brings in the IMU. Early (path from about 4 s, with
  little motion) gives a median 6.9 cm (Sim3) with outliers up to 30 cm; late (from about 12 s)
  4.2 cm. At the same start time our calibration gives 4.2 cm and Kalibr's distortion, lever arm
  or all of its values 4.2-4.3 cm: no measurable gain from Kalibr there. One dataset, one phone.
- **iPhone 15 Pro** (five public Zenodo recordings): all run inertial, 84-96 % of frames.

## Ours and taken over

Ours: the `phonevio` package (importers, checks, self-calibration, export, runner,
evaluation, viewer, simulator, benchmark) and the Dockerfile. Taken over unchanged:

| Component | Licence | Use |
|---|---|---|
| ORB-SLAM3 | GPLv3 | Separate program in Docker, pinned commit, build patches only |
| Pangolin | MIT | Dependency of ORB-SLAM3 |
| OpenCV | Apache 2.0 | Video, Shi-Tomasi, KLT, SIFT, essential matrix |
| NumPy, SciPy | BSD | Linear algebra, optimisation, rotations |
| Matplotlib, Typer, Rich, PyYAML, segno | BSD / MIT | Plots, CLI, output, config, QR code |
| Stray Scanner, MARS Logger | MIT / open | Recording apps; their source was read for the formats |
| Zenodo 10848124 | CC BY-SA 4.0 | Public test recordings (iPhone 15 Pro, Pixel 5, Galaxy S20), not shipped |
| ADVIO | check the licence before shipping | Downloaded by `demo`, not shipped |

Our code only calls ORB-SLAM3 as a separate program. A prebuilt image contains GPL software;
its source and the Dockerfile are public.

## References

ORB-SLAM3 (Campos et al., T-RO 2021); MARS Logger (Huai et al., IEEE Sensors 2019); Kalibr
(Furgale et al., IROS 2013); rolling-shutter calibration (Oth et al., CVPR 2013); time offset by
rate correlation (Mair et al., ROBIO 2011; Kelly and Sukhatme, ISER 2010); ADVIO (Cortés et al.,
ECCV 2018); EuRoC (Burri et al., IJRR 2016); Shi and Tomasi (CVPR 1994); Lucas and Kanade (IJCAI
1981); five-point (Nistér, PAMI 2004); Kabsch (1976); Umeyama (PAMI 1991); ATE (Sturm et al.,
IROS 2012); closed-form VI-SfM (Martinelli, IJCV 2014); noise estimation (Immerkær, CVIU 1996);
SIFT (Lowe, IJCV 2004); RANSAC (Fischler and Bolles, 1981). Links: [RESEARCH.md](RESEARCH.md).
