# How to record so that VIO works

Thirty seconds of reading saves most failed runs.

## Before you press record
1. **Good light, textured scene.** Desks, shelves, posters. Not white walls, floors or sky.
2. **Hold the phone in landscape**, rear camera, with both hands.
3. **Lock focus and exposure** if the app allows it (in MARS Logger tap the screen once on
   the scene). A changing
   focal length cannot be modelled by the VIO. (`phone2vio check` reports whether it changed.)
4. Close other apps. Dropped frames and IMU gaps come from a busy phone.

## While recording (30-120 s)
1. **First 5 seconds: initialise.** Move the phone in a slow figure-eight about 30 cm wide
   while rotating it gently about two axes. The IMU needs changing acceleration to find scale
   and gravity; standing still or pure rotation is not enough.
2. **Then walk slowly.** Rolling shutter and motion blur punish fast rotation. Turn corners
   over two seconds, not half a second.
3. Keep at least part of the view on things 1-5 m away.
4. **End where you started**, pointing the same way. The start-to-end distance is then a free
   accuracy measure, and ORB-SLAM3 can close the loop.

## Afterwards
- AirDrop the recording to the laptop, drag it into the repo's `inbox/` folder, and run
  `uv run phone2vio run`. Zip, folder or loose files all work.
- No AirDrop: `uv run phone2vio receive` shows a QR code for an upload page.
- Android over USB: `uv run phone2vio pull` (USB debugging on), then `uv run phone2vio run data/<session>`.

Every problem found in the recording is named together with what to change.
