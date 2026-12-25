"""PhoneVIO's final path against ARKit's on phone walks: RMS after SE3 and Sim3 alignment, and the scale.

    uv run python eval/report/walks_arkit.py <walk dir> [<walk dir> ...]

ARKit is not ground truth; this only shows how close the two paths are (Sec. 4.4).
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

from phonevio.evaluate import umeyama


def rms_cm(a: np.ndarray, b: np.ndarray) -> float:
    return 100 * float(np.sqrt(np.mean(np.sum((a - b) ** 2, 1))))


def main() -> None:
    for arg in sys.argv[1:]:
        d = Path(arg)
        final = np.loadtxt(d / "phone_vio" / "trajectory.txt")
        t, p = final[:, 0] / 1e9, final[:, 1:4]
        rows = list(csv.reader(open(d / "odometry.csv")))[1:]
        ta = np.array([float(r[0]) for r in rows])
        arkit = np.array([[float(v) for v in r[2:5]] for r in rows])
        m = (t >= ta[0]) & (t <= ta[-1])
        g = np.stack([np.interp(t[m], ta, arkit[:, k]) for k in range(3)], 1)
        _, R, tr = umeyama(p[m], g, False)
        se3 = rms_cm(p[m] @ R.T + tr, g)
        s, R, tr = umeyama(p[m], g, True)
        sim3 = rms_cm(s * p[m] @ R.T + tr, g)
        print(
            f"{d.name} SE3 {se3:.0f} cm  Sim3 {sim3:.0f} cm  scale {1 / s:.3f}  (ARKit/ours {s:.3f})  n={m.sum()}"
        )


if __name__ == "__main__":
    main()
