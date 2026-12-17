# Oscar – status

**Updated:** 2026-12-16

## Working on
- Evaluating the TestFlight app on own recordings (loops, stairs, elevator)
- Mac fix for the video-pieces tests (this PR)

## Blocked by
- –

## Next
- Issues for the setup gaps below, README fixes (#8)
- More loops with a taped start, in different places (#12)
- Team decision: which engine is the result of the project

## Findings
- 2026-12-16, **TestFlight app, 5 own recordings** (iPhone 16, Our VIO on the phone, one run each;
  error against ARKit, which is a reference and not ground truth). A Mac re-run of `ui-refresh`
  (28ba9c6) reproduces the phone's paths within 2-20 cm
  (0.9 m on the 111 m walk) and finds the same loops.

  | | What | ARKit length | ATE SE3 / Sim3 | Scale | Start-to-end (ARKit) | Loops |
  |---|---|---|---|---|---|---|
  | `3acdf98d40` | loop | 25 m | 0.12 / 0.06 m | 1.03 | 0.09 m (0.22) | 13 |
  | `615923db4d` | loop | 36 m | 0.08 / 0.08 m | 1.00 | 0.19 m (0.21) | 9 |
  | `9d6a43fb44` | elevator, ground floor to 3rd | 22 m | 0.33 / 0.32 m* | 0.96 | 5.8 m (5.3) | 6 |
  | `4a0bc0e51a` | one way, 9 m down | 111 m | 0.62 / 0.56 m | 1.01 | 50.7 m (50.9) | 0 |
  | `5a9cc51702` | one way, 6 m up | 39 m | 0.47 / 0.47 m | 1.01 | 11.1 m (11.8) | 0 |

  \* without the 20 s in the elevator. With loop closing off (Mac), the two loops have
  Sim3 0.14 m each instead of 0.07 m.
- 2026-12-16, **elevator**: the recording starts inside the car; the IMU shows about 1 m/s up for
  about 10 s (about 3 floors), but Our VIO keeps the height within 0.1 m and ARKit jumps +2 m,
  -2.3 m and ends 0.9 m low. The camera sees only the car, which moves with it, so vision says
  "still"; the static-scene assumption breaks. The 6 loops (15 s with 30-35 s) are inside the
  same car. A known limit, for the report.
- 2026-12-16: `tests/test_video_pieces.py` wrote mp4v, which OpenCV 5 cannot write on macOS, so
  its 3 tests failed on Macs before reaching the importer; it now falls back to avc1 like
  `simulate.py`.
- 2026-12-02, **setup** (MacBook Pro M5 Pro, macOS 26.6, no Homebrew; not a clean stopwatch run,
  done with Claude's help): `setup` 7.2 min (README: 20-25), `demo` 99 s incl. download, app
  libraries (`build_all.sh`) 3.7 min, Xcode install and the steps by hand roughly 27 min
  (Oscar's estimate).
- 2026-12-02, **gaps in the README** for the app: Metal Toolchain is a separate download
  (Xcode 27.2, 839 MB); icons need Git LFS, otherwise the build fails; `brew install cmake`
  assumes Homebrew; the StrayScanner target asks for iOS 18.6, the README says 15.
- 2026-12-02, **demo** (ADVIO-15, one run): ATE 11.5 cm (SE3), scale 1.068, 92 % of frames.
- 2026-12-02, **two own recordings** (iPhone 16, Bene's app, one run each, error against ARKit,
  which is a reference and not ground truth; "use ARKit as reference" left no mark in the results):

  | | `131a6f06a3` (87 s, 49 m) | `87a8d65a1a` (68 s, 29 m) |
  |---|---|---|
  | Own odometry, phone, metric RMSE | 0.21 m | 0.18 m |
  | ORB-SLAM3, Mac: ATE SE3 / Sim3 | 0.67 / 0.41 m | 0.67 / 0.32 m |
  | ORB-SLAM3, Mac: scale to ARKit, frames | 0.860, 76 % | 1.261, 83 % |
  | ORB-SLAM3, phone | 2.01 m | not in the export |
  | Time offset `td` (Mac) | 20.0 ms | 16.0 ms |
  | ARKit start-to-end | 0.40 m | 0.07 m |

- 2026-12-02: `run` compares the last image with the first *tracked* one (21.4 s and 11.4 s into
  the recordings), so its start-to-end distance and "did not end where it started" mislead here.
- 2026-12-02: `trajectory.png` is drawn after Sim3 alignment, so it hides the scale error.
- 2026-12-02: ARKit's path jumps by about 0.2 m within one frame in both recordings.
- 2026-12-02: simulated recording, one run: `td` 41.3 ms (true 40.0), stated +-0.19 ms, so the
  stated uncertainty looks too small.
- 2026-11-26: The macOS wheels of OpenCV 5 (in uv.lock) cannot write mp4v video, so the
  simulator-based tests failed on Macs; `simulate.py` now falls back to avc1.
- 2026-11-26: Ruff 0.17 enables many more rules by default (33 findings on our code);
  `pyproject.toml` now pins the core rule set.
