# ADVIO's lens (4 Dec 2026)

advio-15, our own method through `app/scripts/live_check` (five seeds), scored against ARKit's
path (`euroc/reference_tum.txt`) as `scripts/eval_own_vio.py` scores. `summary.txt`: the five
variants, then the gyro test of the lens models on rotation-only frame pairs.

- `tools/score_live.py "LABEL|EUROC FOLDER|GLOB" ...` (run with `uv run python -I` in `code/`)
- `tools/lens_cost.py` (same): error of the gyro-predicted motion per lens model.

Exports: `runs/advio-15-lens` and `runs/advio-15-lens-odometry` (ADVIO's calibration);
`runs/advio-15*` before that day are kept unchanged. The half-strength and self-calibration
variants are copies of `runs/advio-15-lens/euroc` with `distortion` in `calibration.json`
changed.
