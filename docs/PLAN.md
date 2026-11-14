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
| Scripts that automate setup and deployment | `phone2vio doctor`, `setup`, `run` (processes everything new in `inbox/`), `receive` (upload page by QR code, in-browser recorder), `pull` |
| Detecting problems and reporting them clearly | `phone2vio check` (recording) and `doctor` (computer); every failure has a hint |
| Camera-IMU time synchronisation | Clock check + target-free offset estimation (`selfcalib`), applied during conversion |
| Calibration | Intrinsics from app metadata; mounting rotation from `selfcalib`; Kalibr track as reference |
| Rolling shutter | Readout time from metadata or estimated; documented limitation of ORB-SLAM3; VINS-Mono as stretch |
| Build on MARS Logger and Kalibr | Importer for all four MARS formats; automated Kalibr wrapper (WP-C) |
| Foundation for future students | Tested Python package, simulator with ground truth, research notes |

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
- Prebuilt Docker image; second VIO system; experiments; report.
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
- Keep `phone2vio run` working end to end; integrate the other packages; validate
  self-calibration against Kalibr (WP-C).

### WP-B Phones and recording
- Get first recordings from the team's iPhones through the pipeline (Stray Scanner on Pro
  models). Log every obstacle with the time it cost (this is data for the report).
- Fix the importers where a real device differs from the source code we read.
- Record the dataset: per phone, 3 scenes (desk loop, corridor loop, outdoor loop) x 2 styles
  (careful, careless), each ending at the start point. Target 20+ sessions.
- Own `docs/RECORDING.md` and the device compatibility table.
- Afterwards: the open-source route for iPhones without LiDAR.

### WP-C Kalibr reference calibration
- `phone2vio kalibr`: export a ROS 1 bag (pure-Python `rosbags`), run Kalibr in Docker
  (`prehensile/kalibr:arm64` on Apple Silicon, official image on x86), parse the result into
  `calibration.json`.
- AprilGrid shown on a monitor; document the procedure and its pitfalls.
- Sanity checks on the result: reprojection error, offset pinned at the padding limit,
  translation over 10 cm, rotation far from nominal.
- Rolling shutter: `kalibr_calibrate_rs_cameras` for the line delay; try the JzHuai0108 fork's
  `--estimate-line-delay`.
- Output: one Kalibr calibration per phone, to compare with self-calibration and to measure
  how much accuracy the zero-calibration path gives up.

### WP-D Packaging, second system, evaluation
- Prebuilt multi-arch image on GHCR via GitHub Actions, so `setup` becomes a pull; CI running
  the tests.
- Test the whole flow on the team's Macs; fix what breaks. Linux and Windows are not tested.
- Second VIO system for comparison: OpenVINS (online calibration) first; VINS-Mono (rolling
  shutter model) if time allows.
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

## Schedule

| Date | Milestone |
|---|---|
| Sun 22 Nov | **M1** Everyone has access to the repo and runs `doctor` and the ADVIO demo. First recordings from at least two of our iPhone models run through `phone2vio run`. Kalibr runs in Docker on one laptop. |
| Sun 6 Dec | **M2** Kalibr wrapper done; one Kalibr calibration per phone. Rolling shutter examined on real data. Prebuilt image. Dataset recorded. |
| Sun 20 Dec | **M3** All experiments done, figures final. Feature freeze. Report draft complete. |
| Mon 28 Dec | Report and README reviewed by everyone; fresh-user test repeated on the final README. |
| Sat 2 Jan | **M4** Submission package ready (two days of buffer; exam on 7 Jan). |
| Mon 4 Jan | Submit. |

Weekly 20-minute sync; work tracked as GitHub issues, one per bullet above.

## Settled and open

Settled: the README with the demo counts more than the report; iOS only is fine; testing on
macOS only is enough.

Open, for the team to decide (no requirement given):

1. Rolling shutter: is estimating it and measuring its effect enough, or do we correct the
   images before ORB-SLAM3?
2. Do we want a methodological contribution beyond integration and target-free
   self-calibration?
3. iPhones without LiDAR: support Pro models only, get Stray Scanner changed, MARS Logger via
   Xcode, or the browser recorder?

Kalibr stays the reference we compare against, and ARKit pose stays the accuracy reference.

## Risks

| Risk | Mitigation |
|---|---|
| ORB-SLAM3 inertial initialisation fails on phone data | Recording guide, automatic monocular fallback, OpenVINS as second system |
| Our own recordings do not run through | Test first; fix the importers |
| Rolling shutter stays unhandled | Clarify the expectation; at least estimate it, measure its effect and report it |
| No convenient open-source route for iPhones without LiDAR | Pull request to Stray Scanner; until then MARS Logger via Xcode or the browser recorder; name it as a limitation |
| Kalibr on Apple Silicon is slow or broken | Run it on an x86 laptop; it is a reference, not on the demo path |
| Exam preparation collides with the project | Feature freeze on 20 Dec, submission package on 2 Jan |
