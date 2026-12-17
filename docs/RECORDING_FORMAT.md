# Recording format of the PhoneVIO app

What one recording of the PhoneVIO iOS app holds, file by file, so that a recorder or an
importer can be written in any language. Written 5 Dec 2026.

The app records in one of two modes (Settings, "Recorded with"):

- **ARKit** (the default): ARKit's world tracking delivers the camera frames, with ARKit's pose
  of each frame. The files are those of Stray Scanner, which the app grew from, plus a few of its
  own. Taken here from the app's writers (`Helpers/*Encoder.swift`, `DatasetEncoder.swift`,
  `CameraControl.swift`, `VideoEncoder.swift`, `PrerollRecorder.swift`, `Guidance/LiveGuidance.swift`).
- **Camera only** ("direct"): an `AVCaptureSession` on the rear wide camera, no ARKit at all.
  There is no pose of any kind; the camera settings are written into the recording
  (`capture.json`). Taken from the design of 5 Dec 2026
  (`results/capture_without_arkit_2026-12-05/DESIGN.md`, section 3), built the same day and not
  yet confirmed on a phone.

The Python importer is `src/phonevio/importers/stray.py` (`load_stray`); the test
`tests/test_direct_capture.py` builds both kinds of folder.

## Telling the modes apart

**ARKit poses exist only if** `odometry.csv`'s header has all of `x, y, z, qx, qy, qz, qw`
**and** the recording has no `capture.json` whose `"source"` is `"direct"`. Otherwise there is
no ARKit path: no reference trajectory, nothing ARKit-assisted, and no pose may be made up in its
place (phonevio's `Recording.ref_poses` is None then).

- `capture.json` with `"source": "direct"`: recorded with the camera alone.
- No `capture.json`: recorded with ARKit (or by Stray Scanner, or an older app version). All of
  these have the pose columns.
- A camera-only recording never has `frames.csv` (the MARS Logger importer would claim the
  folder).

## One recording's folder

The folder's name is the first 10 hex digits of the SHA-256 of a random UUID (e.g. `5027634d8d`).

| Path | ARKit mode | Camera only |
|---|---|---|
| `rgb.mp4` (or `rgb.parts/`) | always | always |
| `odometry.csv` | always, with pose columns | always, without pose columns |
| `imu.csv` | always | always |
| `camera_matrix.csv` | if a frame was saved | if a frame was saved |
| `camera.csv`, `guidance.csv`, `marks.csv` | always | always |
| `depth/` | folder always; files with LiDAR depth on | folder always; files with depth on |
| `confidence/` | folder always; files with LiDAR depth on | never |
| `depth.csv` | never | with depth on |
| `distortion/` | only if ARKit gives a lookup table (never on the rear camera) | with depth on, for frames with a depth picture of their own, if AVFoundation gives a table |
| `capture.json` | never | always |
| `recorder.json` | only if the recording lost something | the same |
| `preroll/000`, `001`, ... | if something was kept from before the record button | the same (each piece with its own `capture.json`) |
| `recording.open` / `recording.recovered` | while recording / after a recovery | the same |
| `phone_vio/` | once a method has run on the phone | the same |

## Conventions shared by every file

### Clock

Every time in every file is in **seconds of the host clock**: the time since the phone started,
based on `mach_absolute_time` (it does not advance while the phone sleeps). It is the clock of
Core Motion (`CMLogItem.timestamp`), of `ARFrame.timestamp` and of
`ProcessInfo.systemUptime`. Camera frames and IMU samples are on it directly; nothing has to be
shifted between them by the importer (a small camera-IMU delay is estimated later, as for any
phone).

- ARKit mode: `ARFrame.timestamp`.
- Camera only: the presentation time of each sample buffer, converted from the capture
  session's `synchronizationClock` to the host time clock
  (`CMSyncConvertTime(pts, from: session.synchronizationClock, to: CMClockGetHostTimeClock())`).

### Numbers

CSV files are written by the app with Swift string interpolation:

- Cells are separated by `", "` (comma and one space); lines end with `\n`; the first line is
  the header, whose names are separated the same way. Read columns **by name** after trimming
  spaces; never by position.
- A `Double` or `Float` is printed with Swift's default description: the shortest text that
  reads back to the same value (`1234.5678`, `0.0`, `1e-05`, `-3.2e-07`). A `Float` (32 bit)
  is printed with the digits a 32-bit value needs. Readers must accept exponents.
- Frame numbers are zero-padded to six digits (`%06d`: `000042`).
- An **empty cell** means unknown. Never 0 in its place.

### Pictures

- The camera's picture as the sensor delivers it: **landscape**, upright when the phone is held
  with its **top to the left** (on its side when the phone is held in portrait). It is never
  rotated or mirrored, and the video carries no rotation flag (OpenCV would apply one without
  being asked). How the phone was held is in `guidance.csv` (`orientation`).
- Pixel format from the camera: `420f` (`kCVPixelFormatType_420YpCbCr8BiPlanarFullRange`,
  8-bit Y plane and interleaved CbCr at half size, full range). ARKit's `capturedImage` and the
  camera-only source deliver the same. Size: ARKit's video format, by default 1920 x 1440 at
  60 fps; camera only: the chosen format, by default the one closest to 1920 x 1440 at 60 fps.
- Camera axes for every pose and intrinsic matrix: as in OpenCV, x right, y down, z forward
  (into the scene), in the picture as stored.
- Relation to the IMU's device axes (x right, y up, z out of the screen, phone in portrait):
  `p_device = R @ p_camera` with `R = [[0, -1, 0], [-1, 0, 0], [0, 0, -1]]` for the rear camera
  (`camera.R_IMU_CAM_REAR`); the true one differs by the factory's mounting and is calibrated.

### Pairing rows and pictures

Row k of `odometry.csv` (k = 0, 1, ...) belongs to the k-th picture that can be decoded from the
video: pair them by order. Since 4 Dec 2026 a row is written only for a picture the video took,
so rows and pictures stay paired also when the writer refused one. The `frame` cell is the saved
frame's number, the name of its files in `depth/`, `confidence/` and `distortion/`; it equals k
unless the video refused a picture before (`recorder.json`, `pictures_refused`), whose number is
then skipped.

Recordings made before 2 Dec 2026 (and Stray Scanner's) lose the first picture: the video's
first frame has the time -1/60 s, before the start of the file's edit list, and no decoder
returns it. Their first row then has no picture, and decoded picture j belongs to row j + 1. It
can be told from the file alone: the video track's edit list starts after the time at which its
first frame is shown (`video.first_frame_lost`). A video in pieces never loses one.

Frames left out by the frame-rate setting (only every n-th camera frame kept) or because the
encoder was behind have no row and no picture.

## The files

### rgb.mp4

The video: HEVC in an MP4 file, one picture per saved frame, at the camera's size (ARKit mode:
the video format's, e.g. 1920 x 1440; camera only: the chosen format's). Presentation time of a
picture: the number of the camera frame (counting every frame the camera delivered while
recording, saved or not) divided by 60 s, in both modes. So the gaps in it show frames left out,
and the video's own times are not the frames' times: those are in `odometry.csv`. Camera only at
a frame rate other than 60 (`capture.json` `format.frame_rate`, e.g. 30), the
video therefore plays at rate / 60 of real time: a reader that maps video time to recording time
multiplies by 60 / rate (the app's result page does). With "compute
during the recording" on, the file is written in fragments of 2 s, so that it can be read if the
app ends before the stop.

### rgb.parts/

Only if the video was written in pieces ("Video in pieces", settings) and their join into
`rgb.mp4` failed or found no room; otherwise the pieces are joined and removed. Pieces
`000000.mp4`, `000001.mp4`, ..., each a small video of its own whose presentation times start at
0 (in 1/60 s), and `index.csv`, one line per closed piece:

| Column | Meaning |
|---|---|
| `piece` | number of the piece (its file name) |
| `first_frame` | pictures in the pieces before it: the row of `odometry.csv` its first picture belongs to |
| `frames` | pictures in it |
| `first_pts_60` | where it starts in the whole video, in 1/60 s (camera frame counter) |
| `first_time`, `last_time` | host-clock s of its first and last picture |

Picture k of piece P belongs to row `first_frame + k`. A piece that is missing (not closed) is not
listed; its rows have no picture. A line with `frames` 0 is left out by readers.

### odometry.csv

One row per picture in the video.

**ARKit mode** header (exactly):

```
timestamp, frame, x, y, z, qx, qy, qz, qw, fx, fy, cx, cy, distortion_center_x, distortion_center_y
```

| Column | Type | Meaning |
|---|---|---|
| `timestamp` | Double, s | host clock (`ARFrame.timestamp`) |
| `frame` | `%06d` | saved frame number (see Pairing) |
| `x, y, z` | Float, m | camera position in ARKit's world (translation column of `ARFrame.camera.transform`); the world's y is up (gravity), its origin and heading where ARKit started |
| `qx, qy, qz, qw` | Float | rotation **world from camera**, camera axes x right, y down, z forward: ARKit's camera rotation times a half turn about x, `q = q_WA * q_AC` with `q_AC = (x 1, y 0, z 0, w 0)` (ARKit's camera has y up and z backwards). Hamilton convention, w last |
| `fx, fy, cx, cy` | Float, px | `ARFrame.camera.intrinsics` (columns 0.x, 1.y, 2.x, 2.y), in pixels of the camera's picture (not of a smaller preroll video) |
| `distortion_center_x`, `distortion_center_y` | CGFloat, px | `capturedDepthData.cameraCalibrationData.lensDistortionCenter`, in pixels of the calibration's reference dimensions; empty when ARKit gives no depth data (always on the rear camera) |

**Camera-only** header (exactly):

```
timestamp, frame, fx, fy, cx, cy, distortion_center_x, distortion_center_y, exposure_s, iso, lens_position
```

| Column | Type | Meaning |
|---|---|---|
| `timestamp` | Double, s | host clock (see Clock) |
| `frame` | `%06d` | saved frame number (see Pairing) |
| `fx, fy, cx, cy` | Float, px | per picture, in pixels of the picture: from the sample buffer's camera intrinsic matrix (`kCMSampleBufferAttachmentKey_CameraIntrinsicMatrix`), else the depth calibration's scaled to the picture, else from the field of view (`capture.json` `per_frame.intrinsics` and `counts` say which) |
| `distortion_center_x`, `distortion_center_y` | CGFloat, px | from the depth data's calibration, only on frames that carry a depth picture of their own (see `depth.csv`); empty on the others and without depth |
| `exposure_s` | Double, s | exposure time of the picture (Exif of the sample buffer, else the device's current value), empty if unknown |
| `iso` | Float | ISO of the picture, empty if unknown |
| `lens_position` | Float, 0 to 1 | `AVCaptureDevice.lensPosition` (no unit; 0 is the nearest focus), empty if unknown |

No pose columns at all, so nothing can read a pose from it.

### imu.csv

Same in both modes (Core Motion, unchanged since Stray Scanner):

```
timestamp, a_x, a_y, a_z, alpha_x, alpha_y, alpha_z
```

| Column | Unit | Meaning |
|---|---|---|
| `timestamp` | s | host clock: the later of the two samples' times |
| `a_x, a_y, a_z` | g | `CMAccelerometerData.acceleration` unchanged: **Core Motion's sign**, i.e. minus the specific force (lying face up reads z = -1). Specific force in m/s² = `-a * 9.80665` |
| `alpha_x, alpha_y, alpha_z` | rad/s | `CMGyroData.rotationRate` unchanged (raw, bias not removed) |

Device axes: x to the right of the screen, y to its top, z out of the screen (phone in portrait).
Both sensors are asked for 1200 Hz and deliver at the phone's own rate. **Pairing**: the app keeps
the latest accelerometer and the latest gyroscope sample; as soon as both are there, one row is
written with the later timestamp and both are forgotten. So each row holds one sample of each,
one of them up to a sample period older than the row's time.

### camera_matrix.csv

The intrinsic matrix of the last saved frame, three lines of three Floats (row by row, no
header): `fx, 0.0, cx` / `0.0, fy, cy` / `0.0, 0.0, 1.0`. Missing if no frame was saved. The
per-frame values in `odometry.csv` are the ones to use.

### camera.csv

How the camera was set, once per second while recording and once at the stop:

```
timestamp, focus_locked, exposure_locked, lens_position, exposure_s, iso, memory_mb, dropped_frames
```

`timestamp` host-clock s; `focus_locked`, `exposure_locked` 1 or 0 (`focusMode` /
`exposureMode` is `.locked`); `lens_position` 0 to 1; `exposure_s` s; `iso`; `memory_mb` the
memory the system counts against the app; `dropped_frames` frames the encoder left out so far.
The four camera cells are empty if the camera device is not known. ARKit mode: ARKit's
configurable capture device; camera only: the device recorded from.

### guidance.csv

What the live tracker and odometry on the phone saw, one line per frame they looked at while
recording (not every frame):

```
timestamp, level, code, tracked, established, mappable, turn_rate, flow, brightness, seconds, orientation, collected_s, odometry_s, fitting, fitting_least, maps, exposure_s
```

| Column | Meaning |
|---|---|
| `timestamp` | host-clock s of the frame |
| `level` | hint level: 0 fine, 1 warning, 2 problem |
| `code` | the hint's stable name (`ok`, ...) |
| `tracked`, `established`, `mappable` | points followed into the frame; of those followed long enough; of those seen from two places |
| `turn_rate` | rad/s since the frame before |
| `flow` | median image motion, px at the tracker's working size |
| `brightness` | mean grey value 0 to 255 |
| `seconds` | time the tracker took on the frame |
| `orientation` | how the phone was held: `portrait`, `landscape` (top to the left), `landscape_flipped` |
| `collected_s` | s of good motion collected so far |
| `odometry_s` | time the live odometry took on the frame |
| `fitting`, `fitting_least`, `maps` | the live fit's state (0 before there is one) |
| `exposure_s` | exposure time of the frame in s; camera only: empty if unknown |

### marks.csv

```
timestamp
```

The first line is the record button (time of the last frame before it), then one line per tap on
"Back at the mark": the time of the latest frame. Each is a moment at which the phone was back
on the same marked spot as at the start.

### depth/

LiDAR depth, one file per saved frame that has depth, named by the frame number (the `frame`
cell of `odometry.csv`). Millimetres; 0 means no depth. Values beyond 65.535 m are 65535.

- `NNNNNN.png`: 16-bit greyscale PNG, no alpha, one value per pixel.
- `NNNNNN.d16z` (setting "Depth as compressed numbers"): the same millimetres packed. All
  integers little endian:

  | Bytes | Content |
  |---|---|
  | 0-3 | `P2VD` |
  | 4 | version, 1 |
  | 5 | packing: 1 = one raw LZ4 block (no frame header; Apple's `COMPRESSION_LZ4_RAW`) |
  | 6 | filter: 1 (below) |
  | 7 | bytes per value, 2 |
  | 8-11, 12-15, 16-19 | width, height, packed size in bytes (uint32) |
  | 20- | the packed bytes |

  Unpacked: 2 x width x height bytes. Filter 1: per row, each value minus its left neighbour
  (0 before the first column), modulo 65536; all high bytes first, then all low bytes. To read:
  `value = (high << 8) | low`, then a running sum along each row modulo 65536
  (`importers/stray.py`, `read_depth_mm`, decodes LZ4 in plain Python).

ARKit mode: `ARFrame.sceneDepth.depthMap` (256 x 192 on current iPhones). Camera only:
`AVDepthData` of the LiDAR camera converted to Float32 metres, at the depth format's size (e.g.
320 x 240). A frame whose depth was dropped (or written too late) has no file. The `depth/`
folder exists in every recording, empty without depth.

### confidence/

ARKit mode only: `ARFrame.sceneDepth.confidenceMap`, one 8-bit greyscale PNG per depth file,
same name and size, values 0 (low), 1 (medium), 2 (high). A camera-only recording has none:
`AVDepthData` gives no per-pixel confidence, and none is made up.

### depth.csv

Camera only, with depth on. One line per depth picture handed to the writer (a picture whose
file then could not be written keeps its line):

```
frame, timestamp, depth_timestamp, accuracy_absolute, quality_high, filtered
```

`frame` `%06d` (the depth file's number); `timestamp` the picture's host-clock s;
`depth_timestamp` the depth's host-clock s (LiDAR depth may come at a lower rate than the
pictures); `accuracy_absolute` 1 if `AVDepthData.depthDataAccuracy` is absolute, else 0;
`quality_high` 1 if `depthDataQuality` is high; `filtered` 1 if `isDepthDataFiltered`; empty if
unknown.

### distortion/

`NNNNNN.bin` per saved frame: the raw bytes of
`AVCameraCalibrationData.lensDistortionLookupTable`, an array of float32 values (native, i.e.
little endian). Apple's definition: the radial distortion as a magnification, from the
distortion centre (first value) to the largest radius, the distance from the centre to the
farthest corner of the reference dimensions (last value), evenly spaced; a point at radius r is
distorted to `centre + (point - centre) * (1 + m(r))`. The centre is `distortion_center_x/y` in
`odometry.csv`. ARKit mode: only if ARKit gives depth data with a calibration (never on the rear
camera). Camera only: with depth on, from the depth data's calibration, if given, and only for
frames that carry a depth picture of their own (see `depth.csv`); no file for the others.

### capture.json

Camera only (an ARKit recording has none). Written when the recording starts and again at its
end, with the final counts. JSON object, pretty-printed with sorted keys; `null` where a value
does not apply or is not supported, except in `settings`, which always holds the stored values
(see there). Version 1:

| Key | Meaning |
|---|---|
| `format_version` | 1 |
| `source` | `"direct"`: recorded with the camera alone |
| `clock` | `"host"`: all times on the host clock |
| `timestamps` | how frame times were made (text) |
| `app` | `version`, `build` of the app |
| `phone` | `model` (e.g. `iPhone17,1`), `system_version` |
| `device` | the camera: `type` (`AVCaptureDeviceType` raw value), `position` (`back`), `name`, `unique_id`, `lidar` (the LiDAR depth camera) |
| `format` | the active format: `width`, `height` (sensor orientation), `pixel_format` (four characters, `420f`), `frame_rate`, `frame_rate_ranges` (`[[min, max], ...]`), `field_of_view_deg` (horizontal), `binned`, `video_hdr_supported`, `exposure_range_s` (`[min, max]`), `iso_range`, `depth_format` (`width`, `height`, `pixel_format`; `null` without depth) |
| `settings` | what was chosen in Settings: `focus` (`locked_at_record_start`, `auto`, `manual`), `lens_position` (0 to 1, for `manual`), `exposure` (`auto`, `auto_capped`, `manual`), `max_exposure_s` (the cap of `auto_capped`, `null` without), `exposure_duration_s` and `iso` (for `manual`), `exposure_bias_ev`, `white_balance` (`auto`, `locked_at_record_start`), `width`, `height` (0: the default format), `frame_rate` (0: 60), `depth`. Always the stored value (or its default: 0.8, 1/250 s, ISO 400) as a number, also when its mode is not the named one (`lens_position` with automatic focus, say); it matters only for that mode, and `applied` has `null` where it was not used |
| `applied` | what the camera was set to, after clamping to the format's ranges and to what it supports: `focus_mode`, `lens_position`, `exposure_mode`, `max_exposure_s`, `exposure_duration_s`, `iso`, `exposure_bias_ev`, `white_balance_mode`, `video_stabilization` (`off`), `geometric_distortion_correction`, `video_hdr`, `low_light_boost`, `intrinsics_delivery`, `depth_filtering`, `color_space`, `rotation_angle` (0), `mirrored` (false) |
| `per_frame` | where the per-frame values came from: `intrinsics` (`attachment`, `depth_calibration`, `field_of_view` or `mixed`), `exposure` (`exif`, `device` or `mixed`) |
| `counts` | from the moment the camera started (the recording screen opened), not from the record button: `frames_delivered`, `frames_dropped_by_camera`, `frames_dropped_main_busy` (the app was still busy with two frames), `depth_dropped`, `interruptions`, and how often each source of intrinsics and exposure was used (`intrinsics_from_attachment`, `intrinsics_from_depth_calibration`, `intrinsics_from_field_of_view`, `exposure_from_exif`, `exposure_from_device`) |
| `notes` | plain sentences on anything not applied as chosen, and on events while the camera ran: each interruption of the capture session with its reason and host time (and its end), and each change of the camera's system pressure level (heat, power) with its factors and host time (the frame rate is kept) |
| `recording` | added by the recorder: `fps_divider` (every n-th camera frame saved), `video_width`, `video_height` (the encoded video), `frames_saved` (0 at the start, final at the end) |

"Held at the record button" (`locked_at_record_start`): automatic until the record button, then
held where it was once the camera stopped adjusting (at most 1.5 s).

### recorder.json

Only if the recording lost something. JSON object: `pictures_refused` (pictures the video did
not take; their rows are left out too), `first_refused_s`, `last_refused_s`, `camera_gaps_s`
(`[[from, to], ...]`, host-clock s, gaps of more than 0.5 s between camera frames, e.g. the app
in the background), `video_failed`, `frames_saved`, `note`; and, if the video's pieces were not
joined, `video_join_failed` (why) and `video_in_pieces`.

### preroll/

What the camera and IMU delivered before the record button, so that a pass over the recording
can start from what the live odometry started from. Folders `preroll/000`, `001`, ..., oldest
first, each about 5 s, at most 60 s in all; only what the live odometry still built on is kept.
Each is a small recording of its own: `rgb.mp4` smaller than the camera picture (the camera's
height divided by a whole number to about 480 rows, e.g. 640 x 480), at most 30 frames a second;
`odometry.csv` (same header as the recording's, intrinsics of the **camera's** picture: scale
them by the video's height over the camera's), `imu.csv`, `camera_matrix.csv`; no depth (an
empty `depth/` folder). Camera only: also `capture.json`. Their times come before the
recording's; results start at the record button all the same.

### recording.open, recording.recovered

`recording.open` is in the folder from the start of a recording until the app has put it in its
list: JSON `{"id": "<UUID>", "started": <Unix time s>}`. If the app ended before (a crash), it
finds the folder later, lists it and renames the mark to `recording.recovered`, which stays as a
sign. Readers can ignore both.

### phone_vio/

Results of the methods run on the phone, written after the recording (not part of the
recording itself): `trajectory.txt` (one line per frame with a position:
`t_ns x y z qx qy qz qw`, space separated, time in ns on the frames' clock, pose world from
camera with OpenCV axes), `map.ply` (points, ASCII PLY) and `summary.json` of our own method;
the same with the prefixes `orbslam3_`, `variant_`, `camera_frames_` for other runs, and
`live_trajectory.txt`, `live_map.ply` from the odometry during the recording.
