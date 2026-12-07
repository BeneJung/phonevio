# Full pass against live: analysis tools

The tools behind `docs/OWN_VIO.md`, "Full pass against live: where it loses" (1 Dec 2026).
They were written in a Claude Code scratchpad on the night of 30 Nov and copied here
unchanged on 1 Dec, so that the numbers of that section can be traced. One-off scripts:
not linted, not tested, paths given on the command line.

| Tool | What it gives | Called as |
|---|---|---|
| `tools/ate.py` | rigid fit (no scale) to ARKit's path: RMS in cm, poses used, share of the recording covered | `ate.py <trajectory.txt> <odometry.csv> [delay s]` |
| `tools/diag.py` | error with and without a free scale, and the path length against ARKit's per 10 s (step 1, "shape or scale?") | `diag.py <trajectory.txt> <odometry.csv> <delay s>` |
| `tools/rpe.py` | error of the 2-s displacement against ARKit per time bin, several runs side by side (step 4, "when does it lose?") | `rpe.py <odometry.csv> <bin s> <label:trajectory:delay> ...` |
| `tools/trackq.py` | each track triangulated with ARKit's poses; residual per observation in px at 480 rows, by the track's age (step 3) | `trackq.py <tracks.csv> <odometry.csv> [rows]`; needs `<tracks.csv>.frames` from `final_check tracks=` |
| `tools/score.py` | table of `ate.py` over the five phone recordings, three seeds per variant | `score.py <dir with ate.py and fvl2/> <data/raw> <variant,variant,...>` |

`trajectory.txt` is the app's `phone_vio/trajectory.txt` or `final_check`'s output (time in
ns on the IMU clock); `odometry.csv` is ARKit's path as the app stores it.

**Known flaw, kept as it was.** `ate.py` and `diag.py` subtract the camera delay from the
trajectory's times before looking up ARKit's pose. "Refining ARKit's path with our own
points" (1 Dec) showed that ARKit's stored pose already belongs to the frame's timestamp on
the IMU clock, so the lookup should not subtract it. At walking speed this moves the
distances by under a millimetre; the app's comparison (`ArkitReference.swift`) was
corrected, these scripts were not.

`score.py` and `local.py` in `../four_improvements/tools/` are later versions of the same
idea for the next day's work.
