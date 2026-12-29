# PhoneVIO

Record a walk with an iPhone and see where you walked, computed on the phone by our own
visual-inertial odometry. No computer, no calibration, no account.

VAMR mini-project 2026, University of Zurich: Benedikt Jung, Benjamin Ohlert, Oscar Thullner,
Peter Lehmann.

| Where | What |
|---|---|
| [App Store](https://apps.apple.com/app/phonevio/id6845967204) | the app |
| [phonevio-app](https://github.com/BeneJung/phonevio-app) | the app's source code (Swift) |
| this repository | the demo below, the laptop tools, the benchmark behind the report, the development log |

The method is called PhoneVIO, as in the report; folders, code and older docs still call it Our VIO.

## The demo (about 5 minutes)

**You need** an iPhone on iOS 18.6 or later, a well-lit place with things in it (furniture,
shelves, posters; not bare walls), and something to mark a spot on the floor. We tested on an
iPhone 16 and a 16 Pro. LiDAR is not needed.

**1. Install.** Get [PhoneVIO from the App Store](https://apps.apple.com/app/phonevio/id6845967204).
The submitted version is **1.1.1 (build 17)**. If the App Store still offers 1.1.0, take it: it computes
the same and only shows the method's older name, Our VIO. You can also
[build 1.1.1 yourself](#build-the-app-yourself).

**2. Start.** Open the app and allow the camera. On the first launch a tutorial leads through one
recording; a few seconds of walking are enough for it. You can open it again in Settings (the gear).

**3. Record a loop.**

1. Mark a spot on the floor. Stand on it, hold the phone upright or sideways and point it at
   objects 1 to 5 m away.
2. Tap **New recording**. Move the phone slowly sideways by 30 to 50 cm until the screen says
   **Ready to record**.
3. Tap the record button and walk a loop of 20 to 60 m, for 30 to 90 seconds. Walk at a normal, calm
   pace and take about two seconds for each corner. The path and the map grow on the screen; after
   some seconds it says **Scale ready**, and from then on the path is in metres.
4. Come back to the marked spot, point the phone the way it pointed at the start, and tap the button
   again to stop.

**4. Wait for the result.** The recording's page opens with the live preview and shows
"Computing the full result: … %". Keep the app open and **do not tap Done yet: Done stops the
computation**. It takes about 1 to 3 minutes for a walk of 1 to 2 minutes.

**5. What you should see.**

- A verdict: *Good result*, *Usable, with weak spots* or *Not reliable*, with the reasons.
- The path in the map of the scene. Turn it with one finger, zoom with two.
- **Path**, the length in metres, and **Start to end**, how far the path ends from where it began.
  You stood on the same spot, so this is the error of the loop. In the report, 10 of 13 such walks
  ended within 5 cm.
- ARKit's path beside ours, for comparison only.

The live preview is much less accurate than the full result, often by metres. That is expected.

**6. Take it with you (optional).** The share button at the top exports the path (TUM, EuRoC or
KITTI) and the map (PLY, PCD or XYZ), or the whole recording.

### If the result is not good

| You see | Why | What to do |
|---|---|---|
| "Move sideways slowly to start the map." does not go away | the phone only turns, or sees little detail | step sideways; point at objects or edges |
| "Tracking lost: …" while recording | too fast, too dark, or a bare wall | follow the hint and go on; the motion sensors bridge short gaps |
| "Too dark for … % of the recording" | tracks stick to the camera's noise and the path comes out too short | record again with more light |
| "No scale: sizes here are unknown" | too little sideways motion | record again and walk, do not only turn |
| The verdict is good, but Start to end is far from 0 | the loop to the start was not found: the view at the end differs from the start, or the walk was long | end on the same spot *and* facing the same way; keep the loop under about 100 m |
| "The full result is not computed yet" | Done was tapped, or the app was closed | open the recording from the list and tap **Compute now** |

In our tests one walk of thirteen did not close its loop on the phone, although the same recording
closes on a computer; computed twice on the phone, it missed its start both times. We have not
found out why. If that happens to you, record a second loop.

### No iPhone at hand

`uv run phonevio demo` runs the laptop pipeline (ORB-SLAM3, not our method) on a public iPhone
recording: see [Quick start](#quick-start). Our own recordings are on
[Polybox](https://polybox.ethz.ch/index.php/s/DyRzDpMrLqCRWHn), and a Mac can compute the app's
result from them: see step 7 of [Reproduce the report](#reproduce-the-report).

### Build the app yourself

20 to 30 minutes the first time. You need a Mac with Xcode 27 (we built with 27.2 and 27.3), an
Apple ID, and the iPhone on a cable. `main` holds build 17, the submitted version.

```bash
git clone https://github.com/BeneJung/phonevio-app.git ../app/PhoneVIO
open ../app/PhoneVIO/PhoneVIO.xcodeproj
```

1. If the build later asks for the Metal Toolchain, install it: Xcode > Settings > Components
   (about 850 MB), or `xcodebuild -downloadComponent MetalToolchain`.
2. In Xcode, click the project "PhoneVIO" on the left, target "PhoneVIO", tab "Signing &
   Capabilities". Choose your Apple ID under "Team" and change "Bundle Identifier" to something of
   your own, for example `com.<your name>.phonevio`.
3. Connect the iPhone, tap Trust on it, and switch on Developer Mode (Settings > Privacy & Security >
   Developer Mode; the phone restarts). Choose the iPhone in the bar at the top of Xcode.
4. Press Run (the triangle).
5. With a free Apple ID the phone first refuses to open the app: Settings > General > VPN & Device
   Management > your Apple ID > Trust. The app then runs for seven days.

## The laptop tools

`phonevio` takes a camera + IMU recording from a smartphone, checks it for everything that
usually makes visual-inertial odometry fail, calibrates what it can without a calibration
target, converts the data, runs ORB-SLAM3 in Docker and plots the result. When something is
wrong it says what and how to fix it. This is where the project started; the demo above does not
need it.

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
   | Any, with or without LiDAR | PhoneVIO, our app | [App Store](https://apps.apple.com/app/phonevio/id6845967204). Guides while recording, and also computes path and map on the phone |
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

## How the app works

- **While recording:** our own visual-inertial odometry (Swift, no library) draws the path
  and the map as they grow, and warns before tracking is lost.
- **After the recording:** the same odometry once more on the stored video at full quality,
  with a local map, loop closing and one fit over the whole recording.

It started from Stray Scanner (MIT). ORB-SLAM3 (our plain 1:1 Swift port, GPLv3) is not in this app; it is
on the app repository's branch `full` (tag `full-1.0.1-b5`). What was measured, on which
recordings, and what is still untested on a phone: [docs/OWN_VIO.md](docs/OWN_VIO.md).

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
Docker. It is not developed further here: the app's PhoneVIO (Swift) has changed since, so the
prototype's numbers are not the app's; numbers for PhoneVIO come from the app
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

State of 23 Dec 2026. The report's numbers for PhoneVIO's final path come from **build 14** of
the app (phonevio-app commit `b0bbd41`). The submitted build 17 (version 1.1.1) computes the
same: only the link to the source code, the version and build number, and the texts that show the
method's name differ. The numbers were computed on a Linux PC from the app's Swift
sources. The commands below run the same sources on a Mac (Xcode command-line tools needed), so
expect small differences. Not everything in the report can be computed again from this repository
yet; [What is still missing](#what-is-still-missing) lists the gaps.

| In the report | From this repository |
|---|---|
| Table 2 and Fig. 6: EuRoC and TUM-VI rooms, PhoneVIO and ORB-SLAM3 | yes, steps 1-4 |
| Table 2 and Fig. 6: TUM-VI corridors, Hilti, DM-VIO | not yet |
| Fig. 4: top views | the trajectories yes (step 4), the plot not yet |
| Fig. 5: relative error; the 4-DoF errors in the text | not yet |
| Live path against ground truth (text, Figs. 4 and 5) | yes, step 5; see the note there |
| Sec. 4.3, ablation | EuRoC and TUM-VI rooms yes, step 6; corridors not yet |
| Table 3: return to start on the corridors | not yet |
| Table 4: walks with our phones | recordings public, computed by the app (step 7); the table's script not yet |
| Sec. 4.5 and Fig. 7: self-calibration, injected time offsets | not yet |

**1. The app's code beside this folder.** The benchmark compiles it.

```bash
git clone https://github.com/BeneJung/phonevio-app.git ../app/PhoneVIO
```

**2. Data.** Unpack outside the repository.

- EuRoC, all eleven flights in ASL format: <https://projects.asl.ethz.ch/datasets/euroc-mav/>
- TUM-VI room1 to room6 at 512 px (`dataset-room1_512_16` and so on):
  <https://cvg.cit.tum.de/data/datasets/visual-inertial-dataset>

**3. Prepare the sequences** into `runs/`. ORB-SLAM3's example settings come from its source code;
ORB-SLAM3 itself runs in the Docker image that `phonevio setup` builds.

```bash
git clone https://github.com/UZ-SLAMLab/ORB_SLAM3.git ../ORB_SLAM3
git -C ../ORB_SLAM3 checkout 4452a3c
for s in <datasets>/euroc/*/; do
  uv run python -I eval/bench/prepare.py euroc "${s%/}" --examples ../ORB_SLAM3/Examples
done
for s in <datasets>/tumvi/dataset-room*_512_16/; do
  uv run python -I eval/bench/prepare.py tumvi "${s%/}" --examples ../ORB_SLAM3/Examples
done
uv run phonevio setup
```

The folders must keep the datasets' names (`MH_01_easy`, `dataset-room1_512_16`).

**4. Final path and ORB-SLAM3** (Table 2), five runs each. `<out>` is a folder outside the
repository; finished runs in it are kept, so a stopped run goes on where it was.

```bash
uv run phonevio bench run <out>/euroc --set euroc --methods pass,cpp --seeds 5
uv run phonevio bench run <out>/rooms --set tumvi --methods pass,cpp --seeds 5
```

`table.md` and `scores.json` in the output folder hold the SE3 and Sim3 errors (median, range)
and the coverage. `pass` is PhoneVIO's final path, `cpp` is upstream ORB-SLAM3 4452a3c. This takes
hours: single runs took from 1 to about 11 minutes on an M2 Pro. Keep at most 3-4 jobs at a time
(`--parallel`, default 2).

**5. Live path.** The measuring tool had a fault until 22 Dec 2026 (gyro axes on datasets). Commit
`14c5318` is build 14 with only that tool fixed, so use it for this step and go back to `main` after.

```bash
git -C ../app/PhoneVIO checkout 14c5318
uv run phonevio bench run <out>/live --set euroc --methods live --seeds 5
git -C ../app/PhoneVIO checkout main
```

**6. Ablation** (Sec. 4.3), one run per sequence. Save as `ablation.yaml`:

```yaml
variants:
  odometry_only: {method: pass, options: "loop=0 wholeFit=0"}
  loop_closing:  {method: pass, options: "wholeFit=0"}
  whole_fit:     {method: pass, options: "loop=0"}
  both:          {method: pass}
```

```bash
uv run phonevio bench run <out>/ablation-euroc --set euroc --variants all --variants-file ablation.yaml --seeds 1
uv run phonevio bench run <out>/ablation-rooms --set tumvi --variants all --variants-file ablation.yaml --seeds 1
```

These are the switches that match the report's description; the exact options of its runs are not
recorded here.

**7. Our own walks** (Table 4). The recordings are on
[Polybox](https://polybox.ethz.ch/index.php/s/DyRzDpMrLqCRWHn): `Recordings Peter` (iPhone 16 Pro)
and `ClosedLoop_rec` (iPhone 16). The report's values were computed on the phones. On a Mac, the
same pass runs on an unzipped recording:

```bash
../app/PhoneVIO/scripts/final_check/build.sh <out>/final_check
<out>/final_check <recording folder> <out>/walk.txt seed=0
```

The result can depend strongly on the random seed: on walk 6 (30 cm in the report) four seeds gave 17, 31, 32 and 107 cm from start to end on a Mac. Run a few seeds before
you compare.

The app goes down to 15 frames per second when more than a fifth of a recording is dim; add `fps=15`
for those.

| Walk | Recording | Walk | Recording |
|---|---|---|---|
| 1 | `256c58cf5e` | 8 | `36b08c6d10` |
| 2 | `4a80cf92c8` | 9 | `6e163475b1` |
| 3 | `5915800990` | 10 | `b9e1ccfab4` |
| 4 | `8be5f9f6f0` | 11 | `5b80f42c8d` |
| 5 | `821489af83` | 12 | `713aadac8f 2` |
| 6 | `96c4f30834` | 13 | `bc064cd029 2` |
| 7 | `3f30e6ac91` | | |

### What is still missing

| Needed for | Missing here |
|---|---|
| All tables and figures | the result files behind the report, and the scripts that turn them into its tables and figures |
| Final path as the report computed it | the Linux build of the app's sources and its video reader |
| DM-VIO in Table 2, Table 3 and Fig. 5 | the scripts and settings that run DM-VIO (commit e306328) |
| TUM-VI corridors (Tables 2 and 3, Sec. 4.3) | corridor support in `eval/bench/prepare.py` and `sets.yaml`; the script for the return-to-start error |
| Hilti in Table 2 | the converter, its sequences in the benchmark, and ORB-SLAM3's settings with 3000 features (branch `bene/4dof-ate` has the first two) |
| 4-DoF error and Fig. 5 | the 4-DoF and relative errors in the benchmark (branch `bene/4dof-ate`) |
| Sec. 4.5 and Fig. 7 | the script that shifts the IMU clock, and the one that compares the estimates with the calibration |
| Table 4 | the script that reads the walks' results, and a README beside the recordings |

## Compare methods on one recording

One command scores PhoneVIO and ORB-SLAM3 on the same recording, aligned the same way, so any two
recordings or versions can always be compared, also without the app:

```bash
uv run phonevio compare ../data/raw/phone-2026-11-30/77140aa721     # a phone session
uv run phonevio compare runs/euroc-MH_01_easy --seeds 3             # a prepared sequence
uv run phonevio compare runs/74f9907916 --methods "" \
    --load app=<recording>/phone_vio/trajectory.txt --load old=<an older run>.txt
```

- `pass`: PhoneVIO after a recording (the app's `scripts/final_check`, built from `app/PhoneVIO`;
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

## Licence

Copyright (C) 2026 Benedikt Jung, Benjamin Ohlert, Oscar Thullner, Peter Lehmann.

This project is licensed under the GNU General Public License v3.0, see [LICENSE](LICENSE).
