# Oscar – status

**Updated:** 2026-12-02

## Working on
- Fresh-Mac setup of pipeline and app, first recordings with an iPhone 16 (#1, #4, #8)

## Blocked by
- –

## Next
- Issues for the setup gaps below, README fixes (#8)
- More loops with a taped start, in different places (#12)
- Team decision: which engine is the result of the project

## Findings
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
