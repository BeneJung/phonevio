# Project plan

**Project:** Zero-friction VIO/SLAM demonstration from any smartphone (VAMR mini-project 2026)
**Team:** Oscar Thullner, Benjamin Ohlert, Peter Lehmann, Benedikt Jung
**Supervisor:** Titus Cieslewski (cieslewski@ifi.uzh.ch)
**Submission:** Monday 4 January 2027, 23:59, by e-mail to Roberto Pellerito and Rong Zou
**Deliverables:** 8-page self-contained report; repository with demo-oriented README; all code
and data needed to reproduce the reported results.

## Goal

Someone with a phone and a laptop goes from nothing to a VIO trajectory on screen in minutes:
install one app, record, run one command. Every remaining obstacle is either automated away
or detected and explained in plain language.

The aim is the best possible grade. The README with the demo counts more than the report.
What matters, in order:

1. The demo works first time for whoever grades it. Reliability comes before breadth.
2. The topics named in the description are visibly handled: time synchronisation,
   calibration, rolling shutter, Kalibr, MARS Logger. Rolling shutter and Kalibr are our
   biggest gaps.
3. Evidence on our own recordings: success rate, accuracy, time to demo.
4. A report with one clear message.

Device coverage comes after these. We stay on iOS and want as many iPhone models as possible;
two or three models from the team are enough as evidence. The computer side is macOS only. We depend on open-source software
only.

What the project description asks for, and where it lives in the repo:

| Asked for | Our answer |
|---|---|
| Scripts that automate setup and deployment | `phonevio doctor`, `setup`, `run` (processes everything new in `inbox/`), `receive` (upload page by QR code, in-browser recorder), `pull` |
| Detecting problems and reporting them clearly | `phonevio check` (recording) and `doctor` (computer); every failure has a hint |
| Camera-IMU time synchronisation | Clock check + target-free offset estimation (`selfcalib`), applied during conversion |
| Calibration | Intrinsics from app metadata; mounting rotation from `selfcalib`; Kalibr track as reference |
| Rolling shutter | Readout time from metadata or estimated; documented limitation of ORB-SLAM3; VINS-Mono as stretch |
| Build on MARS Logger and Kalibr | Importer for all four MARS formats; automated Kalibr wrapper (WP-C) |
| Foundation for future students | Tested Python package, simulator with ground truth, research notes |

## Tasks and dates

The tasks are GitHub issues, grouped into weekly milestones with due dates:
W1 own recordings and setup (6 Dec), W2 feature freeze and experiments (13 Dec),
W3 report draft and README (Fri 18 Dec), W4 submission (Wed 23 Dec; the official deadline, 4 Jan 2027, 23:59, stays as buffer).
Labels name the work package (A recordings, B packaging, C evaluation, D pipeline). Issues are
unassigned; we distribute them in the team meeting.

## Update 26 Nov

Branch `lecture-ideas-2026-11-26`: checks, calibration and evaluation ideas from the lecture
slides (rotation-only model, image-motion and gyro-based checks, distortion and monocular scale
estimates, `--odometry`, `repeat`, start/end check, offline viewer, pinned ORB-SLAM3). ADVIO-15
performs as before. Still no own recording; that is issue #4.

## Where we are (14 Nov)

Working and tested: importers (MARS Android/iOS in all generations, Stray Scanner, ADVIO),
recording checks, self-calibration, EuRoC export, ORB-SLAM3 config/runner, evaluation, CLI,
simulator, the `inbox/` folder workflow, and `receive` (upload page, experimental in-browser
recorder). See README for what has been verified on real data and what has not.

Not done, most important first:

- No recording from our own phones yet; the Stray Scanner and MARS importers have never met
  real data.
- ORB-SLAM3 results vary between runs (scale off by 0.3-10 % on ADVIO-15), and the Dockerfile
  builds the current upstream state instead of a pinned commit.
- Rolling shutter: the readout time is estimated in simulation only, and nothing compensates
  for it.
- Kalibr wrapper; comparison of self-calibration against Kalibr.
- Prebuilt Docker image; experiments; report.
- iPhones without LiDAR have no open-source App Store app. Candidates: a pull request to Stray
  Scanner that makes depth optional (its encoder already tolerates missing depth; the block is
  one capability check), MARS Logger built with Xcode, or our in-browser recorder (`receive`
  has only met a simulated phone; its focal length is a guess).

## Work packages

Who takes which package is decided in the team. Within a package the most important item
comes first.

### WP-A Core pipeline, repeatability, rolling shutter
- Make ORB-SLAM3 repeatable: pin the commit, reduce run-to-run variance, tune settings and IMU
  noise on our recordings.
- Rolling shutter: show the readout-time estimate on real data, measure its effect on
  accuracy (slow vs. fast motion), evaluate compensation.
- Keep `phonevio run` working end to end; integrate the other packages; validate
  self-calibration against Kalibr (WP-C).

### WP-B Phones and recording
- Get first recordings from the team's iPhones through the pipeline (Stray Scanner on Pro
  models). Log every obstacle with the time it cost (this is data for the report).
- Fix the importers where a real device differs from the source code we read.
- Record the dataset: per phone, 3 scenes (desk loop, corridor loop, outdoor loop) x 2 styles
  (careful, careless), each ending at the start point. Target 20+ sessions.
- Own `docs/RECORDING.md` and the device compatibility table.

### WP-C Kalibr reference calibration
- `phonevio kalibr`: export a ROS 1 bag (pure-Python `rosbags`), run Kalibr in Docker
  (`prehensile/kalibr:arm64` on Apple Silicon, official image on x86), parse the result into
  `calibration.json`.
- AprilGrid shown on a monitor; document the procedure and its pitfalls.
- Sanity checks on the result: reprojection error, offset pinned at the padding limit,
  translation over 10 cm, rotation far from nominal.
- Rolling shutter: `kalibr_calibrate_rs_cameras` for the line delay; try the JzHuai0108 fork's
  `--estimate-line-delay`.
- Output: one Kalibr calibration per phone, to compare with self-calibration and to measure
  how much accuracy the zero-calibration path gives up.

### WP-D Packaging and evaluation
- Prebuilt multi-arch image on GHCR via GitHub Actions, so `setup` becomes a pull; CI running
  the tests.
- Test the whole flow on the team's Macs; fix what breaks. Linux and Windows are not tested.
- Experiments and figures (below).

## Experiments for the report

1. **Time to demo.** Stopwatch from "nothing installed" to "trajectory on screen" for (a) the
   MARS wiki route with ROS and Kalibr, (b) our pipeline. Two people outside the team repeat (b).
2. **Success rate** over all recordings: default calibration vs. self-calibration vs. Kalibr.
3. **Accuracy.** ADVIO (ground truth); own loops (start-to-end distance, comparison with
   ARKit).
4. **Self-calibration validation.** Time offset and rotation vs. Kalibr; simulated data with
   known truth.
5. **Rolling shutter.** Estimated readout time on real data; error for slow vs. fast motion.
6. **Ablations.** Offset correction on/off; careful vs. careless recording; 480p vs. 720p.
7. **Failure catalogue.** Which check fires for which recording mistake.

## Planned: choosing the best of several runs without ARKit (written 1 Dec 2026)

Not started; for after the feature freeze, and the candidate for a methodological contribution
(open question 2 under "Settled and open").

**Why.** The switch "Use ARKit as reference" runs our odometry with a few settings and keeps
the run nearest to ARKit's path. That helps (0.80 to 0.86 of a single run's distance from
ARKit on seven recordings; `docs/OWN_VIO.md`, "A few settings to choose from"), but the choice
is ARKit's: its numbers may not go into the report, and phones and platforms without ARKit
get nothing. The aim is a judge from the recording itself. The setting suits it: the phone
computes after the recording, so time for several runs is there.

**Prior work.** Fontan et al. 2024 ("Look Ma, No Ground Truth!", arXiv 2412.01116) tune
visual SLAM without ground truth by how much the result moves when the images are disturbed.
"Discovering Multiple Algorithm Configurations" (arXiv 2303.07434) learns a small set of
complementary settings for DM-VIO and names choosing among them per sequence as future work.
Neither uses the accelerometer as the judge, which our pipeline makes possible: the path is
built from the pictures and the gyro alone, and the accelerometer only enters afterwards.

**Step 1: track once, run the odometry several times** (open item 12 in `docs/OWN_VIO.md`).
`runRecordingPass` (app, `Guidance/RecordingPass.swift`) tracks and then runs the odometry;
split it so that the tracks, rays and IMU are kept and only `runOdometry` and the fit are
repeated per setting. Today each run repeats the tracking: three runs cost three times one,
afterwards about 1.2 times. Settings that change the tracker cannot share tracks. Every
second frame can be approximated by taking every second frame's observations from the
30-fps tracks; that is not the same as tracking at 15 fps (the tracker then follows other
points), so check first on the seven recordings that the subsampled variant keeps its gain
in dim light (65 to 42 and 24 to 20 cm). The runner that loops over the variants is
`RecordingPassRunner` in `Guidance/MapView.swift`, which the UI work also changes: agree
with whoever owns that file first.

**Step 2: judges that need no ARKit,** each computed per run, all cheap:
- *J1, the accelerometer.* The root mean square of the fit's equations (`inertialAlign`:
  the second difference of the scaled path against the integrated accelerometer, per
  equation) after the fit. Our path does not use the accelerometer, so this is a check by a
  sensor the path never saw. Normalise by the number of equations; per map.
- *J2, held-back tracks.* Before the odometry, hold back every fifth track (by id). After the
  run, triangulate each held-back track with the run's poses and take the median
  reprojection error (as `eval/full_vs_live/tools/trackq.py` does with ARKit's poses). It
  shares the camera model's errors with the run, so it is only for comparing runs of one
  recording, not recordings.
- *J3, agreement.* The run whose path, after a similarity fit, is nearest to the other runs
  (the medoid). Needs three runs or more.
- *Known not to work alone:* the number of map losses (`docs/OWN_VIO.md`, "Full pass against
  live on the phone's recordings": it did not pick the better run; and on 74f9907916 the breaks
  are about equal at 30 and 15 frames a second while 15 is a third better: "Settings that follow
  the conditions", step 3).
- *Caution for J1:* the accelerometer fit's residual falls at 15 frames a second whether the
  path gets better or worse (9559250e9a: residual 10.5 to 7.7 mm, path 8.1 to 11.0 cm), so it
  cannot choose between frame rates; it may still compare runs at the same rate.
- Combined: the run with the best mean rank over J1 to J3. Weights only if a plain mean of
  ranks is clearly beaten, and then chosen with one recording held out at a time.

**Step 3: evaluation.** On every recording and five seeds: the standard run alone; the
choice by each judge and by the combination; the choice by ARKit (the upper bound); a random
choice. The figure for the report: the share of the gap between the standard and the upper
bound that each judge closes, as the geometric mean over recordings of the ratio to the
standard run (as in the settings search). Data: the seven phone recordings with ARKit now,
then the team's walks that end on a marked spot (start-to-end distance as the error,
independent of ARKit), and ADVIO with ground truth if the import into the app's format is
done. Rule: becomes the default for "several runs" only if it closes at least half of the
gap on recordings it was not tuned on and is never worse than the standard run by more than
the spread between seeds.

**Step 4: in the app.** A switch "Choose the best of several runs" beside "Use ARKit as
reference", or in its place; the result page names the judge and the kept run, and
`summary.json` stores every run with its scores. Results chosen this way may be reported,
since ARKit is not involved.

**Effort.** Step 1 about a day; step 2 about a day; step 3 a day of runs and analysis.

## Schedule

Submit on Wed 23 Dec. The official deadline (Mon 4 Jan) stays as buffer; the exam is on 7 Jan.
Revised on 26 Nov: the first week's goal (own recordings) was missed, so everything moved by
about a week. The milestones W1-W4 on GitHub carry these dates.

| Due | Milestone | Done when |
|---|---|---|
| Sun 6 Dec | W1 Own recordings and setup | Own recordings from at least two iPhones run end to end. Prebuilt image. Report skeleton. Branch reviewed and merged. |
| Sun 13 Dec | W2 Feature freeze and experiments | No new features. About 10 own loops recorded, all experiments run, two people outside the team tried the demo. |
| Fri 18 Dec | W3 Report draft and README | Figures final, report draft complete, README final. |
| Wed 23 Dec | W4 Submission | Everyone has read it; fresh-user test repeated on the final README; submitted. |

Dropped to make this fit: OpenVINS as a second system, and iPhones without LiDAR (named as a
limitation in the report).

## Settled and open

Settled: the README with the demo counts more than the report; iOS only is fine; testing on
macOS only is enough.

Open, for the team to decide (no requirement given):

1. Rolling shutter: is estimating it and measuring its effect enough, or do we correct the
   images before ORB-SLAM3?
2. Do we want a methodological contribution beyond integration and target-free
   self-calibration?
Kalibr stays the reference we compare against, and ARKit pose stays the accuracy reference.

## Risks

| Risk | Mitigation |
|---|---|
| ORB-SLAM3 inertial initialisation fails on phone data | Recording guide, automatic monocular fallback |
| Our own recordings do not run through | Test first; fix the importers |
| Rolling shutter stays unhandled | Clarify the expectation; at least estimate it, measure its effect and report it |
| Kalibr on Apple Silicon is slow or broken | Run it on an x86 laptop; it is a reference, not on the demo path |
| We do not finish before Christmas | The official deadline is 4 Jan; the time in between is buffer |
