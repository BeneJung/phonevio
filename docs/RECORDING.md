# How to record so that VIO works

Thirty seconds of reading saves most failed runs.

## Before you press record
1. **Good light, textured scene.** Desks, shelves, posters. Not white walls, floors or sky.
2. **Hold the phone in landscape**, rear camera, with both hands. Use the main (1x) camera,
   not the 0.5x ultra-wide: its lens distortion is not modelled.
3. **Lock focus and exposure** if the app allows it (in MARS Logger tap the screen once on
   the scene). A changing
   focal length cannot be modelled by the VIO. (`phonevio check` reports whether it changed.)
4. Close other apps. Dropped frames and IMU gaps come from a busy phone.
5. **Switch off video stabilisation** if the app has the setting. Stabilisation crops and
   warps every frame (or moves the lens), so the camera model changes from frame to frame and
   no longer matches the IMU.
6. Mark the start point (a piece of tape on the floor) so you can return to it exactly.

## While recording (30-120 s)
1. **Optional, first 3 seconds: put the phone down** on a table, camera facing the scene.
   `phonevio` measures the IMU noise and gyro bias from this
   (`--imu-noise-from-static`).
2. **Next 5 seconds: initialise.** First a slow **sideways** move of 30-50 cm (about a
   tenth of the distance to the scene), then a slow figure-eight while rotating gently about
   two axes. A camera alone needs a baseline to triangulate; the IMU needs changing
   acceleration to find scale and gravity. Turning on the spot, or walking straight ahead,
   gives neither. (`phonevio run` reports the parallax of the first 10 s.)
3. **Then walk slowly.** Rolling shutter and motion blur punish fast rotation. Turn corners
   over two seconds, not half a second.
4. Keep at least part of the view on things 1-5 m away, and keep moving people, screens
   and mirrors out of view.
5. **End where you started**, pointing the same way. The start-to-end distance is then a free
   accuracy measure: run with `--odometry` (loop closure off) and it is the odometry drift.
   `phonevio` matches the first and last image to confirm that you really came back.

## Afterwards
- AirDrop the recording to the laptop, drag it into the repo's `inbox/` folder, and run
  `uv run phonevio run`. Zip, folder or loose files all work.
- No AirDrop: `uv run phonevio receive` shows a QR code for an upload page.
- Android over USB: `uv run phonevio pull` (USB debugging on), then `uv run phonevio run data/<session>`.

Every problem found in the recording is named together with what to change.

## What a recording holds
The PhoneVIO app records with ARKit (the default) or with the camera alone (Settings, "Recorded
with"). Every file of both modes, with its columns, units, clock and the rule that tells the two
apart, is in [RECORDING_FORMAT.md](RECORDING_FORMAT.md): the reference for writing a recorder or
an importer in another language.
