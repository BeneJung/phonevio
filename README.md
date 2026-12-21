# phonevio

Record with your phone, run one command, see a VIO/SLAM trajectory.

`phonevio` takes a camera + IMU recording from a smartphone, checks it for everything that
usually makes visual-inertial odometry fail, calibrates what it can without a calibration
target, converts the data, runs ORB-SLAM3 in Docker and plots the result. When something is
wrong it says what and how to fix it.

VAMR mini-project 2026, University of Zurich. Status and open work: [docs/PLAN.md](docs/PLAN.md).

## Reproduce it step by step

(To compute the report's numbers again, see [Reproduce the report](#reproduce-the-report).)

Three stages; each works without the next. Times are from a MacBook Pro M2 Pro unless noted.

| Stage | You need | Time | What you should see at the end |
|---|---|---|---|
| 1 The pipeline on a public recording | A Mac or Linux computer, Docker, uv | 10-25 min the first time (most of it builds the ORB-SLAM3 image: 20-25 min on an M2 Pro, about 7 min on an M5 Pro), 2 min after | A trajectory plot opens; the terminal prints the error against ARKit (6-16 cm) |
| 2 Your own recording through the pipeline | Stage 1 and an iPhone with the app of stage 3, or a Pro iPhone with Stray Scanner from the App Store | 5 min | `runs/<session>/viewer.html` with your path |
| 3 Everything on the phone | A Mac with Xcode, an Apple ID (a free one will do), an iPhone on iOS 18.6 or later, a cable | 20-30 min the first time | The map grows on the screen while you record; a result page with the path in metres afterwards |

1. **Stage 1** is [Quick start](#quick-start) below: five commands, no phone.
2. **Stage 2** is [Your own recording](#your-own-recording).
3. **Stage 3** is [The app: everything on the phone](#the-app-everything-on-the-phone).

If a command stops with a message, [When something goes wrong](#when-something-goes-wrong)
lists the common ones.

## Quick start

You need [Docker](https://docs.docker.com/get-docker/) (running), [uv](https://docs.astral.sh/uv/)
and git. macOS (Apple Silicon or Intel) and Linux; Windows through WSL2 is untested.

```bash
git clone https://github.com/BeneJung/phonevio.git phonevio && cd phonevio
uv sync                      # Python environment, about 30 s
uv run phonevio doctor      # checks Docker, memory, disk, tools
uv run phonevio setup       # builds the ORB-SLAM3 image, once, 20-25 min on an M2 Pro, ~7 on an M5 Pro
uv run phonevio demo        # downloads a public iPhone recording (55 MB) and runs everything
```

`demo` needs no phone. If it ends with a trajectory plot, your computer is ready.

![ORB-SLAM3 on the demo sequence against ARKit](docs/img/advio15.png)

What `demo` produced on a MacBook Pro M2 Pro (11 Nov 2026): monocular-inertial ORB-SLAM3 on a
52 s iPhone 6s office walk, 85-100 s from command to plot. Over four runs: 6-16 cm RMSE
against ARKit on a 17-21 m path, metric scale off by 0.3-10 %, 70-95 % of frames tracked. The
spread comes from ORB-SLAM3 being multi-threaded (it initialises at a different moment each
run); making this repeatable is open work.

Five public iPhone 15 Pro recordings (15 s object scans, Zenodo 10848124) also
run monocular-inertial, in about 26 s each with 84-90 % of frames tracked. They have no
reference trajectory, so there is no accuracy figure; self-calibration finds a time offset
within 2 ms of zero and the expected mounting.

The same sequence shows why the pipeline exists: its camera timestamps are 317 ms late
relative to the IMU. Self-calibration finds and removes that. With `--no-selfcalib`,
the inertial mode resets its map 17-18 times and never produces a trajectory; the pipeline
reports that and falls back to monocular (no metric scale, 0.35-0.40 m error after scale
alignment).

## Your own recording

1. **Record 30-120 s** on the phone ([docs/RECORDING.md](docs/RECORDING.md) has the 30-second
   guide: landscape, slow figure-eight first, walk slowly, end where you started).

   | iPhone | App | Install |
   |---|---|---|
   | With LiDAR (Pro models) | Stray Scanner (open source, MIT) | [App Store](https://apps.apple.com/us/app/stray-scanner/id1557051662). Also logs ARKit's trajectory, so the result comes with an accuracy figure |
   | Without LiDAR | MARS Logger (open source) | Build [marslogger_ios](https://github.com/OSUPCVLab/marslogger_ios) with Xcode 16+ |
   | Any, with or without LiDAR | Our app (a fork of Stray Scanner) | Built with Xcode, see [The app](#the-app-everything-on-the-phone). Records without LiDAR, guides while recording, and also computes path and map on the phone |
   | Any, nothing installed | The browser | `uv run phonevio receive`, experimental, see below |

   Only open-source recording apps are part of this workflow.

2. **Get it into the `inbox/` folder** of this repo. AirDrop the recording to the laptop and
   drag it into `inbox/`. A zip, the session folder, or the loose
   files all work.

3. **Run**

   ```bash
   uv run phonevio run
   ```

   Every recording in `inbox/` that has no result yet is checked, calibrated and run, and the
   trajectory plot opens. Run it again after dropping the next recording.

Output goes to `runs/<session>/`: `viewer.html` (open it in any browser: image, feature
counts, local and full trajectory on a time slider, everything embedded in the one file),
`trajectory.png`, the trajectory in TUM format
(`f_inertial.txt`), the converted EuRoC dataset, the calibration that was used and where
each value came from (`euroc/calibration.json`), the ORB-SLAM3 log, and `timing.json`.
A folder elsewhere: `uv run phonevio run <folder>`. Android over USB: `uv run phonevio pull`.

**Without a cable or AirDrop:** `uv run phonevio receive` shows a QR code; the phone opens
the page, uploads the recording, and the laptop runs it and sends the plot back to the phone.
Phone and laptop must be on the same network (university Wi-Fi usually blocks this; use the
phone's hotspot). The same page can record in the browser with no app at all. That part is
experimental and has not run on a real phone: certificate warning once, motion sensors at
about 60 Hz, no focus lock, and no camera intrinsics, so the focal length is a guess.

## The app: everything on the phone

The app is a fork of Stray Scanner (MIT). It records video, camera intrinsics and motion
sensors on any iPhone, without LiDAR and without a calibration step, and computes on the
phone:

- **While recording:** our own visual-inertial odometry (Swift, no library) draws the path
  and the map as they grow, and warns before tracking is lost.
- **After the recording:** the same odometry once more on the stored video at full quality,
  with loop closing and the whole-recording fit. The recording's page shows the path in
  metres, the map and the distance between start and end, with ARKit's path beside it for
  comparison. ORB-SLAM3 (our plain 1:1 Swift port of upstream ORB-SLAM3, GPLv3) is not in the
  submitted app; it is on the app repository's branch `full` (tag `full-1.0.1-b5`).
- **Export:** path as TUM, EuRoC or KITTI, map as PLY, PCD or XYZ, z up; or the whole
  recording for `phonevio run` on the computer.

### Build and install (20-30 min the first time)

You need a Mac with Xcode 16 or later (built here with Xcode 27.2). The app is all Swift; no
library has to be built first.

```bash
mkdir phonevio-app && cd phonevio-app
git clone https://github.com/BeneJung/phonevio-app.git app/PhoneVIO
app/PhoneVIO/scripts/make_vocabulary/build.sh   # vocabulary/ORBvoc.bin (49 MB, not in git), once
open app/PhoneVIO/PhoneVIO.xcodeproj
```

ORB-SLAM3 needs its vocabulary as `ORBvoc.bin`, a binary form of upstream's `ORBvoc.txt`. The
script downloads `ORBvoc.txt` from upstream ORB-SLAM3 and converts it (a minute or two); the
Xcode project expects the result in `app/PhoneVIO/vocabulary/`, so build it before the
first Run.

In Xcode:

1. Click the project "PhoneVIO" in the left column, target "PhoneVIO", tab "Signing
   & Capabilities". Choose your Apple ID under "Team", and change "Bundle Identifier" to
   something of your own (for example `com.<your name>.phonevio`).
2. Connect the iPhone by cable and choose it in the bar at the top. The first time the
   phone asks to trust the computer; on iOS 16 or later it also needs Developer Mode
   (Settings > Privacy & Security > Developer Mode, then restart).
3. Press Run (the triangle). With a free Apple ID the phone refuses to open the app the
   first time: Settings > General > VPN & Device Management > your Apple ID > Trust. The app
   then runs for seven days before it must be installed again.

### First recording (3 min)

1. Open the app, tap "New recording". Hold the phone in landscape.
2. Move sideways by 30-50 cm until the screen says "Ready to record" and the record button
   lights up (hold the button to record without waiting). Press record and move slowly
   around the scene. The map
   appears in the lower left corner after a few seconds; the scale bar appears once the
   path is in metres (about 6 s). Tap the map to enlarge it.
3. Come back to where you started and stop. The recording's page shows the preview at
   once; the full result and ORB-SLAM3 follow by themselves (each roughly as long as the
   recording). "Start to end 0.12 m" is the drift of that loop. The same page opens later
   from the list, with the video below the map.
4. The arrow at the top exports. "Recording" gives the folder that `phonevio run` reads
   (stage 2).

Settings (the gear on the start page): the focus lock, whether the two computations start
by themselves, loop closing of each engine (switch it off to measure drift), ARKit as the
reference, and, on iPhones with a LiDAR scanner, whether its depth is recorded (off by
default).

To try things out: "Try other settings" (in the settings, or on a recording's page) lists
the values inside our own odometry, each with what it does and what was measured when it is
moved. A recording's page then computes a "Variant" with them and shows it beside the
standard result, in numbers and as a second path in the same map.

What was measured, on which recordings, and what is still untested on a phone:
[docs/OWN_VIO.md](docs/OWN_VIO.md).

## What `run` does

| Step | What happens | Why |
|---|---|---|
| 1 Check | Frame count vs. timestamps, dropped frames, IMU rate and gaps, shared clock, accelerometer units and gravity, motion excitation, IMU noise and gyro bias if the phone lay still, autofocus drift, plausibility of the intrinsics (square pixels, principal point, field of view), exposure, motion blur and rolling-shutter skew predicted from the gyro (pixels, with the time spans that are too fast), image noise (low light), texture count and coverage, repetitive texture, blur (measured after smoothing, so that noise does not pass for sharpness) | Most failed VIO runs are bad recordings. Each finding comes with a fix |
| 2 Image motion + self-calibrate | KLT tracking checks the VO assumptions that need motion: overlap between frames, a static scene, parallax at the start. Then camera-IMU time offset, mounting rotation and gyro bias from gyro vs. image motion (rotation-only or essential-matrix model per frame pair); rolling-shutter readout time when observable | No calibration target needed. ORB-SLAM3 models neither time offset nor rolling shutter, so the offset must be removed beforehand |
| 3 Convert | EuRoC/ASL folder; image timestamps shifted onto the IMU clock; frames resized; with `--on rs_correction` every image is warped to a global shutter at its centre row using the gyro | Standard input for ORB-SLAM3 and other systems |
| 4 ORB-SLAM3 | Monocular-inertial in Docker, headless; falls back to monocular if inertial initialisation fails. `--odometry` switches loop closure off | No ROS, no local build |
| 5 Result | Path length, start-to-end distance and its share of the path, a check that the first and last image show the same place, plot; ATE against the phone's own tracker or ground truth when the recording has one | |

The checks end with one line for the four assumptions visual odometry rests on (VAMR
lecture 1): illumination, static scene, texture, overlap.

Single steps: `phonevio check <session>`, `phonevio selfcalib <session>`.
Thresholds, acceptance rules, the run folder and how each step was checked:
[docs/PIPELINE.md](docs/PIPELINE.md).

**Which odometry** (`--engine`). `orbslam3` (the default) runs ORB-SLAM3 in Docker. `own`
runs `src/phonevio/vio`, the Python prototype of our own odometry as of 27 Nov 2026, without
Docker. It is not developed further here: the app's Our VIO (Swift) has changed since, so the
prototype's numbers are not the app's; numbers for Our VIO come from the app
([docs/OWN_VIO.md](docs/OWN_VIO.md)).

**Measuring drift.** Record a loop that ends at the start, then
`uv run phonevio run <session> --odometry`: with loop closure off, the start-to-end
distance is the odometry drift (visual odometry typically drifts 0.1-2 % of the distance
travelled). ORB-SLAM3 is not deterministic, so for numbers in a report use
`uv run phonevio repeat runs/<session> -n 5 --odometry`, which runs it five times and
writes the median, the range and a boxplot to `runs/<session>/repeat-odometry/`.

**Switching features on and off.** Every optional step has a switch, so each one can be
measured on its own: `uv run phonevio features` lists them with their defaults, and
`uv run phonevio run <session> --off distortion,readout --on rs_correction` changes only
those (the set in use is saved as `features.json` in the run folder).
`uv run phonevio ablate <session> -n 6` runs the defaults and then each feature switched
alone, six ORB-SLAM3 runs per variant, and writes a table and a boxplot to
`runs/<session>/ablation/`. A difference only counts if it is larger than the spread
between runs of the same variant.

**Rolling-shutter correction** (`--on rs_correction`, off by default until measured). Row
x of an image is taken at  t_centre + (x - 0.5) * readout; the gyro says how far the camera
turned in between, and each pixel is rotated back to the centre-row time (rotation only;
translation during the 20-30 ms readout is neglected). It needs the readout time and its
direction: from the metadata (Android), from the self-calibration when the recording has
fast rotations, or given with `--readout-ms 30 --readout-axis +v`. Without them the step
is skipped with a warning. On a simulated rolling-shutter recording the corrected images
match the global-shutter images to 0.07 px (median; 8 px before).

## Supported recordings

| Source | Status |
|---|---|
| ADVIO dataset (iPhone 6s, with ARKit trajectory) | Tested; used by `demo` |
| Stray Scanner (iOS, LiDAR models) | Written from the format documentation and the app's source; **not yet on a real recording** |
| MARS Logger Android, legacy format | Tested on the authors' sample recordings |
| MARS Logger Android (current) and iOS | Parser tested on synthetic files only |
| Spectacular Rec data format | Importer for the openly documented format, used only to test on public iPhone 15 Pro recordings ([Zenodo 10848124](https://zenodo.org/records/10848124)): five sessions run monocular-inertial end to end. The app itself is closed source and not part of our workflow |
| Browser recording (`receive`) | Receiver and importer tested with a simulated phone; the page itself has not run on a real phone |

## When something goes wrong

Run `uv run phonevio doctor` (computer) and `uv run phonevio check <session>` (recording).
Common cases:

| Message | Meaning and fix |
|---|---|
| Docker is not running | Start Docker Desktop and wait until it is ready |
| The phone cannot open the address `receive` shows | Phone and laptop are not on the same network, or the network isolates devices: use the phone's hotspot. A firewall prompt on the laptop must be allowed |
| These files are not a complete recording | The upload missed a file; the message lists what each app's session needs |
| Build failed / compiler killed | Docker has too little memory: `phonevio setup --jobs 1`, or raise Docker's memory limit to 8 GB |
| Video has N frames but there are M timestamps | The video was re-encoded or trimmed, or belongs to another session |
| Camera and IMU time ranges do not overlap | The phone stamps camera and IMU with different clocks |
| Focal length varying (autofocus) | Tap to lock focus before recording |
| Little excitation | Start the recording with a figure-eight motion |
| No trajectory: the system never initialised | See [docs/RECORDING.md](docs/RECORDING.md); try `--mono` to confirm the video itself is trackable |

## How the self-calibration works

Angular velocity is measured twice: by the gyroscope, and by the camera (KLT tracks between
frames, then the rotation: a 2-point rotation-only model, because over 66 ms the camera
mostly rotates and the essential matrix is degenerate for pure rotation, or the essential
matrix when it explains clearly more tracks). The magnitude of angular velocity does not depend on how
the camera is mounted relative to the IMU, so cross-correlating the two magnitudes gives the
time offset; if a second correlation peak comes within 90 % of the best one (periodic motion),
the offset counts as ambiguous and is not used. With the offset known, an orthogonal Procrustes fit between the two 3-D signals
gives the mounting rotation and the gyro bias, and the offset is refined on the full residual.
Phones mount camera and IMU axis-aligned, so the rotation is snapped to the nearest of the 24
axis-aligned rotations; this also detects portrait-encoded video and front cameras. For the
rolling shutter, every tracked feature is assigned its own row time and the readout time is
fitted so that gyro-predicted and observed feature motion agree.

Convention, same as Kalibr: `t_imu = t_cam + td`.

## Reproduce the report

Every number in the report comes with its measurement in [docs/OWN_VIO.md](docs/OWN_VIO.md).
To compute them again:

**1. Data.**
- Our own iPhone recordings, as the app stores them, with a README of what each one is and
  which table it belongs to:
  [Polybox](https://polybox.ethz.ch/index.php/s/DyRzDpMrLqCRWHn). Unzip so that the
  recordings lie in `../data/raw/` beside this folder (e.g.
  `../data/raw/<day>/<id>/rgb.mp4`).
- EuRoC MH_01_easy and V1_01_easy (ASL format) from
  <https://projects.asl.ethz.ch/datasets/euroc-mav/>; TUM-VI room1 at 512 px
  (`dataset-room1_512_16`) from <https://cvg.cit.tum.de/data/datasets/visual-inertial-dataset>.
  Unpack them outside the repository.
- ADVIO 15 (Fig. 1 of the report) is downloaded by `uv run phonevio demo`.

**2. The app's code beside this folder** (the Swift checks run Our VIO's sources from it; macOS
with Xcode command-line tools):

```bash
git clone https://github.com/BeneJung/phonevio-app.git ../app/PhoneVIO
git -C ../app/PhoneVIO checkout full   # only for the ORB-SLAM3 columns: our Swift port is on this branch
```

**3. Prepare the sequences** into `runs/` (`eval/bench/prepare.py`; EuRoC and TUM-VI also need
upstream ORB-SLAM3's example settings in `~/.orbslam3-upstream`, or `--examples`):

```bash
uv run python -I eval/bench/prepare.py euroc <datasets>/MH_01_easy
uv run python -I eval/bench/prepare.py euroc <datasets>/V1_01_easy
uv run python -I eval/bench/prepare.py tumvi <datasets>/dataset-room1_512_16
uv run python -I eval/bench/prepare.py phone ../data/raw/<day>/<id>             # each phone recording
```

**4. Run.**

| In the report | Command | Where the measurement is |
|---|---|---|
| Table "ATE against ground truth" and the trajectory figure | `uv run phonevio bench run <out> --set quick --methods pass,port --seeds 5`, then `uv run phonevio bench score <out> --set quick` (writes `table.md`) | `eval/bench/README.md`, OWN_VIO.md (16 Dec) |
| Ablation (stage by stage on MH_01) | the live chain and the pass with switches, seeds 0-4: `eval/ground_truth/README.md` gives each setting | `eval/ground_truth/README.md` |
| A phone recording: Our VIO and ORB-SLAM3 against ARKit | `uv run phonevio compare ../data/raw/<day>/<id>` | `runs/<id>/compare/table.md` |
| The laptop pipeline (checks, self-calibration, ORB-SLAM3 in Docker) | `uv run phonevio run ../data/raw/<day>/<id>` | `runs/<id>/` |

Our VIO is not deterministic across seeds; the report gives the median and range of five.
ORB-SLAM3's Swift port is deterministic. Results land outside the repository (`<out>`); keep
at most 3-4 heavy jobs on one machine (`--parallel`, default 2).

## Compare methods on one recording

One command scores Our VIO and ORB-SLAM3 on the same recording, aligned the same way, so any two
recordings or versions can always be compared, also without the app:

```bash
uv run phonevio compare ../data/raw/phone-2026-11-30/77140aa721     # a phone session
uv run phonevio compare runs/euroc-MH_01_easy --seeds 3             # a prepared sequence
uv run phonevio compare runs/74f9907916 --methods "" \
    --load app=<recording>/phone_vio/trajectory.txt --load old=<an older run>.txt
```

- `pass`: Our VIO after a recording (the app's `scripts/final_check`, built from `app/PhoneVIO`;
  `--pass-binary` takes one built from another app branch).
- `cpp`: upstream C++ ORB-SLAM3, mono-inertial: the native Mac build in
  `~/.orbslam3-upstream/reference/bin` when it is there, else the Docker image (`phonevio setup`).
- `--load name=file`: any trajectory (`time[ns] x y z qx qy qz qw`), scored the same way.

A phone session is prepared once into `runs/<session>/` (EuRoC export by `phonevio run`). The
reference is `reference_tum.txt`: ground truth for EuRoC/TUM-VI, **ARKit** for phone recordings
(so there it says how close each method comes to ARKit). Printed and written to
`<out>/table.md` (default `<sequence>/compare/`): ATE after SE3 and Sim3 alignment (cm), scale,
tracked share of the frames, maps, runtime. A failed run shows as `failed (exit N)`. It reuses
`phonevio bench` (`src/phonevio/bench.py`), which runs whole sets with seeds and a regression gate.

## Development

```bash
uv sync --extra dev
uv run pytest                                    # includes a simulated rolling-shutter recording
uv run phonevio simulate /tmp/sim --td-ms 30    # synthetic session with known ground truth
```

Layout: `src/phonevio/importers` (one file per app or format), `checks.py`, `selfcalib/`, `export/`,
`configs/`, `runners/`, `evaluate.py`, `doctor.py`, `webrec/` (server behind `receive`), `cli.py`; `docker/orbslam3`; `docs/`.
Background and sources: [docs/RESEARCH.md](docs/RESEARCH.md).

## Limitations

- ORB-SLAM3 has no rolling-shutter model. `rs_correction` removes the rotational part before
  ORB-SLAM3; translation during readout remains. On ADVIO, the iPhone 15 Pro and the Android
  sample recordings the readout was not observable (too little fast rotation), so there it
  must be given by hand.
- Video stabilisation (electronic: per-frame crop and warp; optical: moving lens) is not
  modelled: the camera model is assumed fixed. Whether Stray Scanner's ARKit video is stabilised
  is untested; the recording guide asks to switch stabilisation off where possible.
- The camera-IMU translation is assumed zero (ADVIO's Kalibr calibration puts it at 7.6 cm).
- Lens distortion: the self-calibration estimates the radial coefficient k1 from
  gyro-predicted feature motion (recovered within 0.01 in simulation) but uses it only when both
  halves of the recording agree. On ADVIO-15 it finds the right sign and size (24 px at the
  corner vs. 17 px from Kalibr) but not consistently, so zero is used there.
- Monocular fallback: metric scale is estimated from the accelerometer over 2 s windows
  (loosely coupled) and applied only when both halves agree. Monocular ORB-SLAM3 drifts in
  scale (10 % between the halves of ADVIO-15), and on ADVIO-15 the second half is off, so the
  estimate is reported but not used there.
- IMU noise values are generic phone values, not per device.
- Readout-time estimation needs fast rotation and an IMU rate of 100 Hz or more.
- The parallax check cannot tell translation from rolling-shutter skew, so during fast
  rotation it can report parallax that is not there.
- The Kalibr path (target-based reference calibration) is not implemented yet.
