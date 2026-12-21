"""Score Swift check outputs against a sequence's ground truth (`reference_tum.txt`).

Conventions (4 Dec 2026), as ORB-SLAM3's own evaluation of its inertial modes:
- ATE = RMSE of camera positions after aligning to the ground truth with SE3 (rotation and
  translation, no scale): our method is metric, as ORB-SLAM3's inertial modes, which its own
  evaluation also scores in SE3. Sim3 ATE and the scale (ground truth / ours) for information.
- Ground truth interpolated linearly at our frame times; only times inside both, and none in
  a gap of the ground truth (`near_reference`, 21 Dec 2026).
- Coverage: share of the sequence's images that have a pose.
- Per sequence: median and spread (min-max, and standard deviation) over the seeds;
  precision is that spread.

usage: uv run python -I eval/ground_truth/score.py <export folder> <out1.txt> [out2.txt ...]
       (out files: <time ns> <x y z> ..., as live_check writes them)
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from phonevio.evaluate import near_reference, umeyama


def ate(out: Path, ref: np.ndarray, n_images: int) -> dict:
    d = np.loadtxt(out, ndmin=2)
    if len(d) < 10:
        return {"se3": np.nan, "sim3": np.nan, "scale": np.nan, "coverage": len(d) / n_images}
    t, p = d[:, 0] * 1e-9, d[:, 1:4]
    m = near_reference(t, ref[:, 0]) & (t >= ref[0, 0]) & (t <= ref[-1, 0])   # none across a gap
    g = np.stack([np.interp(t[m], ref[:, 0], ref[:, k]) for k in (1, 2, 3)], 1)
    _, R, tt = umeyama(p[m], g, False)
    se3 = 100 * np.sqrt(np.mean(np.sum((p[m] @ R.T + tt - g) ** 2, axis=1)))
    s, R, tt = umeyama(p[m], g, True)
    sim3 = 100 * np.sqrt(np.mean(np.sum((s * p[m] @ R.T + tt - g) ** 2, axis=1)))
    return {"se3": se3, "sim3": sim3, "scale": s, "coverage": len(d) / n_images}


def summary(export: Path, outs: list[Path]) -> dict:
    ref = np.loadtxt(export / "reference_tum.txt", ndmin=2)
    n_images = sum(1 for _ in open(export / "timestamps.txt"))
    runs = [ate(o, ref, n_images) for o in outs]
    se3 = np.array([r["se3"] for r in runs])
    good = se3[np.isfinite(se3)]
    return {
        "runs": runs,
        "median": float(np.median(good)) if len(good) else np.nan,
        "min": float(good.min()) if len(good) else np.nan,
        "max": float(good.max()) if len(good) else np.nan,
        "std": float(good.std(ddof=1)) if len(good) > 1 else np.nan,
        "failed": int(len(se3) - len(good)),
    }


if __name__ == "__main__":
    export = Path(sys.argv[1])
    res = summary(export, [Path(a) for a in sys.argv[2:]])
    for o, r in zip(sys.argv[2:], res["runs"]):
        print(f"{Path(o).name:40s} SE3 {r['se3']:6.2f} cm  Sim3 {r['sim3']:6.2f} cm  "
              f"scale {r['scale']:.4f}  coverage {100 * r['coverage']:.1f} %")
    print(f"median {res['median']:.2f} cm (range {res['min']:.2f}-{res['max']:.2f}, "
          f"sd {res['std']:.2f}), failed {res['failed']}")
