# Research notes (state: 11 Nov 2026)

What exists, what is broken, and what that means for our design. "Verified" means checked
against the repository, release page or API on the date above; nothing here was taken from
memory unless marked.

## 1. Recording apps

### MARS Logger (the tool named in the project description)

| | Android | iOS |
|---|---|---|
| Repo | [marslogger_android](https://github.com/OSUPCVLab/marslogger_android), active (last commit 7 Nov 2026) | [marslogger_ios](https://github.com/OSUPCVLab/marslogger_ios), rewritten Aug 2026 |
| Install | APK from releases: **v2.2** (Sep 2026, 5.6 MB) is the camera+IMU build; v2.1/v3.1 are 154 MB lidar builds. Needs Android 11+ | No App Store build. Build from source with Xcode 16+, free Apple ID gives 7-day signing |
| Files | `movie.mp4`, `frame_timestamps.txt`, `movie_metadata.csv`, `gyro_accel.csv`, `edge_epochs.txt` | `camera.mov`, `frames.csv`, `imu.csv` |
| Per-frame metadata | focal length, exposure, **rolling-shutter readout**, ISO, focus distance; newer builds add sensor orientation, lens facing, crop | ARKit pose, intrinsics, tracking state. No exposure, no readout time |
| Export | Settings > Export Recording Data > `Documents/MarsLogger/<session>` (old builds: `Android/data/edu.osu.pcv.marslogger/files/data`, hidden on Android 11+) | Share Last Capture (AirDrop / Files) |

Findings that matter:

- **The file format changed three times** and the [wiki](https://github.com/OSUPCVLab/mobile-ar-sensor-logger/wiki)
  only documents the oldest. Legacy Android uses integer nanoseconds; current Android uses
  seconds and 20 more columns; legacy iOS has different columns; current iOS has different
  files altogether. Our importer reads all four by column name.
- **The parent repo is stale** (last push Jan 2022) and its submodules point at 2021 commits,
  so `git clone --recurse-submodules` gives five-year-old apps. The current code is in the two
  repos linked above.
- **The current iOS app logs fused device motion, not raw IMU**: `userAcceleration` and
  `gravity` in g, and a bias-compensated gyro. Specific force has to be rebuilt as
  `-(user + gravity) * 9.80665`. The authors of the rewrite state it was "checked structurally,
  not compiled", so expect to debug it on a device. *Not yet tested by us.*
- On Android, camera and IMU share a clock only if the camera reports
  `SENSOR_INFO_TIMESTAMP_SOURCE_REALTIME`. Otherwise `edge_epochs.txt` holds the clock
  difference; we apply it automatically.
- Android's `SENSOR_ROLLING_SHUTTER_SKEW` is known to be unreliable on some devices
  ([Camera ITS note](https://android.googlesource.com/platform/cts/+/1b2f853d5a3d835dc74fb09088f3536d22574ca3/apps/CameraITS/tests/rolling_shutter_skew/RollingShutterSkew.pdf)); treat it as a prior.
- The wiki's conversion path (`vio_common/kalibr_bagcreater.py`) needs a ROS 1 installation.

### Alternatives

| App | Platform | Why it matters |
|---|---|---|
| [Stray Scanner](https://github.com/StrayRobots/scanner) | iOS (LiDAR devices, iOS 18.6+), App Store, MIT | Zero install friction on iPhone. `rgb.mp4`, `imu.csv`, `odometry.csv` with ARKit pose and per-frame intrinsics. Importer written, not yet tested on a real session |
| [Sensor Logger](https://github.com/tszheichoi/awesome-sensor-logger) | iOS + Android, store app | Video with per-frame timestamps on the sensor clock, but no intrinsics or exposure |
| [Spectacular Rec](https://apps.apple.com/us/app/spectacular-rec/id6473188128) | iOS 17+ and Android, free store app, **closed source** | Not used: we do not depend on closed-source software. Its [data format](https://github.com/SpectacularAI/docs/blob/main/other/DATA_FORMAT.md) is open, and public recordings in it (Zenodo 10848124, iPhone 15 Pro, CC BY-SA 4.0) serve as test data |
| [OpenCamera Sensors](https://github.com/MobileRoboticsSkoltech/OpenCamera-Sensors) | Android | Archived, last APK 2022 |
| [VideoIMUCapture](https://github.com/DavidGillsjo/VideoIMUCapture-Android) | Android | Logs OIS data; last push 2023 |

No iOS app exposes rolling-shutter readout time.

### Data available without a phone

- MARS sample folder ([Drive](https://drive.google.com/open?id=1ryBXpcrpTsou-7HJDcHhq6sDI2zGCpFT)):
  mostly CSVs only; one complete 8 s Honor V10 session with video.
- [ADVIO](https://github.com/AaltoVision/ADVIO) ([Zenodo](https://zenodo.org/record/1476931)):
  iPhone 6s, 23 sequences, 55-255 MB each, with ground truth and a Kalibr calibration. We use
  it as the regression test. **Its iPhone frame timestamps are about 315 ms late relative to
  the IMU** on sequence 15 (our estimate: -317 ms from images, -314 ms from the dataset's own
  ARKit orientations, correlation 1.00).
- [TUM RS-VIO](https://cvg.cit.tum.de/data/datasets/rolling-shutter-dataset): rolling shutter
  with mocap ground truth, industrial camera.
- [Zenodo 10848124](https://zenodo.org/records/10848124): iPhone 15 Pro, Pixel 5, Galaxy S20 FE
  recordings with exposure and readout times.

## 2. VIO / SLAM systems

| System | Runs on Apple Silicon | Rolling shutter | Time offset | Notes |
|---|---|---|---|---|
| [ORB-SLAM3](https://github.com/UZ-SLAMLab/ORB_SLAM3) | Own Dockerfile (no usable prebuilt multi-arch image exists) | no | no | No ROS, reads EuRoC folders. Needs patches: C++14, viewer off. **Our default.** |
| [OpenVINS](https://github.com/rpng/open_vins) | ROS 1 container on `ros:noetic-perception` (arm64 base exists; build unverified) | no | yes, online, plus extrinsics and intrinsics | Needs a ROS bag. Best comparison system |
| [VINS-Mono](https://github.com/HKUST-Aerial-Robotics/VINS-Mono) | ROS 1, old dependencies | **yes** (`rolling_shutter_tr`, fixed input) | yes (`estimate_td`) | Only public system with both; real porting effort |
| Basalt | Binary installers incl. macOS arm64 | no | no | Mono-inertial unconfirmed |
| OKVIS2 | builds on macOS | no | fixed parameter | |
| DROID-SLAM, MASt3R-SLAM, DPVO | need CUDA | | | Not feasible on our laptops |

Consequence: since the default system models neither effect, **the converter has to remove
the time offset before the VIO sees the data**, and rolling shutter can only be mitigated
(slow motion, short readout modes) or handled by switching to VINS-Mono.

## 3. Calibration

- [Kalibr](https://github.com/ethz-asl/kalibr): the official Dockerfile is amd64-only
  ([issue #714](https://github.com/ethz-asl/kalibr/issues/714)). A native arm64 image exists:
  [`prehensile/kalibr:arm64`](https://hub.docker.com/r/prehensile/kalibr) (untested by us).
  Run headless with `--dont-show-report` and `xvfb-run`.
- Upstream camera-IMU calibration assumes a global shutter. The rolling-shutter tool
  (`kalibr_calibrate_rs_cameras`) is camera-only. The MARS author's fork
  [JzHuai0108/kalibr](https://github.com/JzHuai0108/kalibr) adds `--estimate-line-delay` to the
  camera-IMU calibration.
- Output convention: `timeshift_cam_imu` means `t_imu = t_cam + shift`; we use the same sign.
- ROS bags without ROS: the pure-Python [`rosbags`](https://pypi.org/project/rosbags/) package
  writes ROS 1 bags; alternatively write PNGs + CSV and run `kalibr_bagcreater` in the container.
- AprilGrid on a monitor is accepted practice
  ([Spectacular AI docs](https://spectacularai.github.io/docs/sdk/tools/calibration.html)):
  measure the displayed size with a ruler.
- IMU noise: no public per-phone database. The MARS wiki values (gyro 2.4e-3, accel 1.6e-2,
  walks 2e-5 / 5.5e-5, continuous time) are our defaults.
- Readout times reported for phones range from 5 ms (stacked sensors) to 33 ms
  ([table](https://github.com/JzHuai0108/kalibr/blob/master/doc/rolling-shutter-table.md)).

## 4. Prior work to cite and differentiate from

- MARS Logger wiki pipeline: ROS 1 + manual Kalibr + manual config.
- [Twist-n-Sync](https://github.com/MobileRoboticsSkoltech/twist-n-sync): gyro-based time sync
  between devices. Kalibr's `--imu-delay-by-correlation` and Mair et al. / Kelly & Sukhatme use
  the same idea for camera-IMU offset.
- Spectacular AI `sai-cli`: closest to zero friction, but closed source.
- [HybVIO](https://github.com/SpectacularAI/HybVIO): open VIO for phones, manual calibration.

We found no maintained open repository that goes from a phone recording to a running open VIO
with automatic calibration and problem reporting. That is the gap this project fills.
