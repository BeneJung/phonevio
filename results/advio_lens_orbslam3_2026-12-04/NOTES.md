# ADVIO-15: ORB-SLAM3 (Swift port, faithful) with the old config vs ADVIO's lens config (4 Dec 2026, evening)

Question (OWN_VIO.md "ADVIO's lens", OPEN_ITEMS 25): our own odometry moves away from ARKit as the lens
correction grows (9.9 -> 15.4 cm, scale +0.2 -> -4.1 % with ADVIO's Kalibr lens). ORB-SLAM3 undistorts every
keypoint itself; does it show the same, and what does ADVIO's own ground truth say?

## Short answer

- **ORB-SLAM3 shows the same effect as our method.** Loop closing off, mono-inertial, 5 runs each: old config
  4.5 cm SE3 from ARKit at scale 1.000; with ADVIO's lens 7.9 cm at scale 1.043. 1/1.043 means the path is
  4.1 % shorter than ARKit's, the same -4.1 % our method measured. The shape gets slightly better (Sim3
  4.3 -> 3.8 cm). The whole SE3 loss is scale. So our pipeline is not at fault: an independent pipeline that
  undistorts keypoints properly shrinks the path by the same amount.
- The scale change comes from the lens (distortion; the focal-length change is 0.1 %), not from the 7.6 cm
  lever arm: lens with the old camera-IMU transform gives scale 1.036, 7.1 cm. It does not come from the export
  either: the old yaml on the new export (td 65 us different) gives 4.6 cm at 0.993, the same as old.
- Mono (no IMU, so only the lens differs): no measurable difference. In each config 2 of 3 runs are good
  (Sim3 3.9 / 5.2 cm old, 5.4 / 5.5 cm lens) and 1 of 3 fails at about 90-150 cm.
- Loop closing on: with the lens, no loop is ever closed, so the output is byte-identical to loop off (7.9 cm,
  1.043). The old loop-on folder (`runs/advio-15`, a different export with td 0.16 ms off) gives 9.0 cm
  (4.2-10.4) at scale 1.049 (1.003-1.060). There 2 of 3 runs keep an earlier map (from 7.3 s, coverage 0.86),
  and that map is 5 % short as well. So the scale of ORB-SLAM3 on this sequence varies by up to 5 % from one
  map to another, even without the lens. With the lens, all 13 good runs are 2.3-6.1 % short. With the old
  config, all 10 loop-off runs are within -1.3 to +2.4 %.
- **ADVIO's ground truth cannot decide at this level.** ARKit and the ground truth disagree by 92.5 cm SE3
  over the whole sequence (Sim3 91.9 cm, scale 0.938), and by 63.5 cm on the span ORB-SLAM3 tracks (t >= 11-13 s).
  ORB-SLAM3 is 4-8 cm from ARKit and 63-64 cm from the ground truth in every config, so it sides with ARKit.
  Lens vs old against the ground truth: 64.2 vs 63.7 cm (SE3, whole map), 62.7 vs 63.0 cm on a common span.
  Both differences are under 1 % of the disagreement. On the scale, the weak evidence from the ground truth
  favours the old config: GT/est scale on the common span is 0.993 for old and 1.036 for lens. The fixpoint
  scale is 1.006 for old and 1.025 for lens. GT 5 s local scale is 1.06 for old and 1.09 for lens.
- Conclusion: the lens correction moves ORB-SLAM3 **away from ARKit**, by 4 % in scale (+3.5 cm SE3), exactly as
  in our method. Against the ground truth it is **neither closer nor farther** in position (±0.5 cm out of 63 cm).
  The ground truth's scale, as far as it can be trusted, does not support the lens either: it sides with the
  old scale by about 3 %. So the lens does not look like the missing fix for ADVIO. Two candidates are open:
  ADVIO's Kalibr distortion may not suit these exported frames, or the IMU-visual scale responds to a
  4-8 px edge correction in a way neither pipeline handles. Neither is measured here.

## Tables

Swift port of ORB-SLAM3 built from the live `app/StrayScanner/StrayScanner/OrbSlamSwift` (snapshot 18:17,
`src/`; every OrbSlamOptions switch off, the faithful port; the live port has none of the fix9559 switches).
`oss_e2e/regression.sh ... quick`: REGRESSION: IDENTICAL (4 runs). Sequential runner `oss_run`, at most 3 at a
time, timeout 1800 s. **No stalls, no timeouts, every run exit 0** (mono-inertial 55-115 s, mono 179-326 s).
Seeds: mono-inertial = original + IMU timestamps shifted by k x 100 ns (k = 1..4, as fix9559). Mono ignores
the IMU, so its seeds are the original plus the first 1 or 2 frames dropped (`seeds/*_f1`, `_f2`). Median
(min-max).

References, all on the export's timeline:
- ARKit: `euroc/reference_tum.txt`.
- ADVIO ground truth: `code/data/advio-15/ground-truth/pose.csv` shifted by the export's `td_applied_s`. This is
  the same shift that made reference_tum.txt from arkit.csv. Checked by speed correlation, best offset 0.00 s,
  and by SE3 over ±3 s, minimum at 0.
- ADVIO's manual fixpoints: `ground-truth/fixpoints.csv`, 17 floor-plan positions.

Mono-inertial positions are the camera: the saved body pose + R_wb t_bc (Kalibr lever arm, zero in the old
config). "Coverage" = frames in the saved (biggest) map / frames.

### Main: mono-inertial, loop closing off, 5 runs each

| config | coverage | cm ARKit SE3 | cm ARKit Sim3 | scale ARKit/est | cm GT SE3 | cm GT Sim3 | scale GT/est | cm fixpoints SE3 | resets |
|---|---|---|---|---|---|---|---|---|---|
| old (`advio-15-odometry`) | 0.760 | 4.5 (4.2-5.7) | 4.3 (4.1-4.5) | 1.000 (0.987-1.023) | 63.7 (63.6-63.7) | 63.5 (63.5-63.6) | 0.985 (0.972-1.008) | 60.8 (60.7-61.0) | 5 |
| ADVIO lens (`advio-15-lens-odometry`) | 0.790 | 7.9 (6.2-10.6) | 3.8 (3.7-4.2) | 1.043 (1.030-1.061) | 64.2 (64.0-64.2) | 64.0 (64.0-64.2) | 1.016 (1.003-1.033) | 61.8 (61.5-62.0) | 4 |
| control: old yaml on the lens export | 0.760 (0.730-0.760) | 4.6 (4.5-5.4) | 4.4 (4.0-4.6) | 0.993 (0.982-0.994) | 63.7 (63.3-64.0) | 63.6 (63.2-63.7) | 0.978 (0.967-0.980) | 60.6 (60.4-61.1) | 5 (5-7) |
| control: lens, old camera-IMU transform (no lever arm) | 0.790 | 7.1 (5.6-111.8) | 3.9 (3.8-96.2) | 1.036 (1.024-1.674) | 64.2 (64.0-130.2) | 64.1 (64.0-121.9) | 1.010 (0.997-1.542) | 61.7 (61.5-119.5) | 4 |

(no lever arm: 1 of 5 runs (s0) went wrong, at 112 cm and scale 1.67; without it 5.6-7.8 cm, scale 1.024-1.042.)
The ARKit-vs-GT disagreement on the same frames is 63.5 cm (old) and 64.5 cm (lens).

On a common span (t >= 14 s, so maps starting at 11.1 s and 12.7 s are compared on the same frames):

| config | runs | cm ARKit SE3 | cm ARKit Sim3 | scale ARKit/est | cm GT SE3 | scale GT/est |
|---|---|---|---|---|---|---|
| old, loop off | 5 | 4.5 (4.2-5.7) | 4.4 (4.1-4.5) | 1.000 (0.987-1.024) | 63.0 (62.9-63.0) | 0.993 (0.981-1.016) |
| lens, loop off | 5 | 8.0 (6.3-10.8) | 3.7 (3.7-4.2) | 1.043 (1.030-1.061) | 62.7 (62.5-62.9) | 1.036 (1.024-1.055) |
| old yaml, lens export | 5 | 4.6 (4.4-5.4) | 4.4 (4.0-4.6) | 0.993 (0.982-0.994) | 63.0 (62.9-63.2) | 0.986 (0.975-0.988) |
| lens, no lever arm | 5 | 7.2 (5.6-115.7) | 3.9 (3.8-92.1) | 1.036 (1.023-1.906) | 62.7 (62.6-133.3) | 1.030 (1.017-1.835) |
| old, loop on (`advio-15`) | 3 | 9.2 (4.2-10.7) | 4.4 (4.2-4.6) | 1.048 (1.004-1.060) | 63.1 (63.0-63.3) | 1.042 (0.997-1.053) |
| lens, loop on (`advio-15-lens`) | 3 | 8.0 (6.6-10.8) | 3.7 (3.7-4.2) | 1.043 (1.032-1.061) | 62.7 (62.5-62.9) | 1.036 (1.026-1.055) |

### Mono (no IMU), loop off, 3 runs each: Sim3 only (mono has no metric scale)

| config | run | coverage | maps | cm ARKit Sim3 | cm GT Sim3 | ARKit vs GT, same span |
|---|---|---|---|---|---|---|
| old | f0 | 0.98 | 1 | 90.2 (failed: scale drift) | 125.1 | 88.6 |
| old | f1 | 0.51 | 2 | 3.9 | 62.3 | 62.7 |
| old | f2 | 0.98 | 1 | 5.2 | 89.1 | 88.0 |
| lens | f0 | 0.99 | 1 | 5.4 | 90.7 | 89.8 |
| lens | f1 | 0.95 | 1 | 147.0 (failed: scale drift) | 163.1 | 80.4 |
| lens | f2 | 0.97 | 1 | 5.5 | 86.1 | 85.4 |

Median: old 0.980 coverage, 5.2 cm (3.9-90.2); lens 0.970, 5.5 cm (5.3-147.0). A good full-length mono map is
about 5 cm from ARKit (Sim3) in both configs and 86-91 cm from the ground truth, the same as ARKit vs GT on that span.

### Mono-inertial, loop closing on, 3 runs each

| config | coverage | cm ARKit SE3 | cm ARKit Sim3 | scale ARKit/est | cm GT SE3 | scale GT/est | cm fixpoints SE3 |
|---|---|---|---|---|---|---|---|
| old (`advio-15`, other export) | 0.860 (0.760-0.860) | 9.0 (4.2-10.4) | 4.3 (4.1-4.6) | 1.049 (1.003-1.060) | 63.4 (63.3-63.6) | 1.005 (0.988-1.016) | 61.8 (60.7-62.0) |
| lens (`advio-15-lens`) | 0.790 | 7.9 (6.5-10.6) | 3.8 (3.8-4.2) | 1.043 (1.032-1.061) | 64.2 (64.0-64.2) | 1.016 (1.006-1.033) | 61.8 (61.5-62.0) |

Lens: f_x.txt byte-identical to loop off for all 3 seeds (no loop or merge happens). The old row matches
fix9559's 9.0 cm on the same folder.

## ARKit vs ADVIO's ground truth on advio-15

| comparison | SE3 cm | Sim3 cm | scale |
|---|---|---|---|
| ARKit vs GT, whole sequence (3105 poses) | 92.5 | 91.9 | GT/ARKit 0.938 |
| ARKit vs GT, span ORB-SLAM3 covers (t >= 11-13 s) | 63.5-64.5 | | |
| ARKit vs GT, 0-10 s / 26-52 s | 24.6 / 61.2 | 23.4 / 58.7 | 1.087 / 1.124 |
| GT vs fixpoints (17) | 13.3 | 13.3 | 0.994 |
| ARKit vs fixpoints (16) | 97.3 (63.2 after 4.5 s) | 97.2 | 0.967 |
| ORB-SLAM3 mono-inertial vs fixpoints (11) | 60.6-61.8 | | 1.006 old / 1.025 lens |

ARKit outputs (0,0,0) until 3.95 s. The ground truth also disagrees with ARKit locally: displacement lengths
over 2 s windows differ by 30 cm RMS, over 5 s by 58 cm (median ratio about 1.0). The shapes differ visibly
(`ref_paths.png`). ARKit, ORB-SLAM3 mono-inertial and mono, and our own method all agree with each other within
4-10 cm. Only ADVIO's ground truth (an inertial solution pinned to manual floor-plan fixes) is 60-90 cm away.
So on this sequence it is not a usable judge at the cm level, and it does not say which of the 4 % scales is
right. Its weak scale hints lean to the old config.

Lever arm: with the Kalibr lever arm applied (camera position), the lens runs are 7.9 cm from ARKit. As saved
(body/IMU position) they are 6.7 cm, and with the lever arm left out of the config 7.1 cm. A free fit of the
reference point (`tools/lever_fit.py`) gains at most 1-2 cm, with offsets of 13-33 cm that only soak up the
scale error. The lever arm cannot be identified from these data.

## Files (all in /private/tmp/claude-501/s/339147007782/scratchpad/advio_lens/)

- `bin/oss_live_alloff` (built from `src/OrbSlamSwift` + `src/oss_run`), `regression_quick.log`
- `jobs_mi_off.txt`, `jobs_ctrl.txt`, `jobs_mono.txt`, `jobs_on.txt`; `run1.sh`, `run_jobs.sh`, `run_jobs2.sh`
- `runs/<group>/<seed>/` (log.txt, f_x.txt, kf_x.txt, x_stats.json); `seeds/`; `yaml/lens_noLever.yaml`
- `tools/common.py` (loaders, ARKit / GT / fixpoints, lever arm, alignment), `tools/score.py` (-> `table.md`,
  `scores.json`), `tools/common_span.py` (-> `table_common_span.md`), `tools/arkit_vs_gt.py`,
  `tools/arkit_gt_detail.py`, `tools/arkit_gt_sync.py`, `tools/fix_check.py`, `tools/local_ref.py`,
  `tools/lever_fit.py`, `tools/plot_ref.py` (-> `ref_paths.png`). Run with `uv run --no-sync python -I` from `code/`.

No project files were edited. OWN_VIO.md / OPEN_ITEMS.md were not touched (the caller logs this).
