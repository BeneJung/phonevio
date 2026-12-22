# Baseline of 10 Dec 2026, quick set

`uv run phonevio bench run <scratch> --set quick --seeds 5 --parallel 2 --methods live,pass,port`
on the Mac, Swift checks built from the app's sources of 10 Dec (phonevio-ios `ui-refresh`).

- `cpp` not run: Docker was not running.
- `iphone-pots1` skipped: no raw recording on this Mac.
- `room1 live` skipped: `live_check` has no fisheye model.
- Phone recordings: references are ARKit's, information only.

Plausibility against `docs/OWN_VIO.md`: live MH_01 / V1_01 37.4 / 20.4 cm (as logged); pass 6.3 /
4.6 / room1 4.3 cm (logged 6.0 / 3.6 / 4.3 with the lever arm); port 5.9 / 4.2 / 4.3 cm at 96 % of
the frames (logged for ORB-SLAM3 7.1 at 75 % / 3.5 / 3.85 at 96 %). Moving the port's IMU poses to
the camera centre (`t_imu_cam`) matters: without it MH_01 8.2 and room1 9.3 cm.

**Live columns, 22 Dec 2026:** they are the path with the scale fitted at the stop, not the one
known live, and on MH_01 / V1_01 the tracker got wrongly turned gyro axes. `phonevio bench`
scores the live path since then: do not gate `live` against this baseline (`docs/OWN_VIO.md`,
"Live numbers on datasets corrected"). `pass` and `port` are unaffected.

Use as the gate: `uv run phonevio bench score <out> --set quick --baseline eval/bench/baseline_2026-12-10/scores.json`.
