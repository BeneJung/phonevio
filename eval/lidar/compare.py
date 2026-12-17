"""LiDAR motion against ARKit's and against a path of ours, pair by pair.

    python compare.py <truth.npz> [<our trajectory.txt>]

Per gap: the length of the camera's step and its turn, LiDAR against ARKit (and ours), as the
median of the absolute difference and of the ratio.
"""
from __future__ import annotations

import sys

import numpy as np
from scipy.spatial.transform import Rotation


def steps(t: np.ndarray, p: np.ndarray, q: np.ndarray, ti: np.ndarray, tj: np.ndarray, tol: float = 0.02):
    """Step length and turn angle between the poses nearest to ti and tj (NaN if none within tol)."""
    def nearest(tq):
        k = np.clip(np.searchsorted(t, tq), 1, len(t) - 1)
        k = np.where(np.abs(t[k - 1] - tq) < np.abs(t[k] - tq), k - 1, k)
        return k, np.abs(t[k] - tq) < tol
    a, oka = nearest(ti)
    b, okb = nearest(tj)
    d = np.linalg.norm(p[b] - p[a], axis=1)
    ang = (Rotation.from_quat(q[a]).inv() * Rotation.from_quat(q[b])).magnitude()
    bad = ~(oka & okb)
    d[bad] = np.nan
    ang[bad] = np.nan
    return d, np.degrees(ang)


def main() -> None:
    w = np.load(sys.argv[1])
    frames, ark = w["frames"], w["arkit"]
    ours = np.loadtxt(sys.argv[2]) if len(sys.argv) > 2 else None
    delay = 0.015
    for key in sorted(k for k in w.files if k.startswith("rel_")):
        rel = w[key]
        if len(rel) == 0:
            continue
        i, j = rel[:, 0].astype(int), rel[:, 1].astype(int)
        d_l = np.linalg.norm(rel[:, 5:8], axis=1)
        a_l = np.degrees(np.linalg.norm(rel[:, 2:5], axis=1))
        d_a = np.linalg.norm(ark[j, 2:5] - ark[i, 2:5], axis=1)
        a_a = np.degrees((Rotation.from_quat(ark[i, 5:9]).inv() * Rotation.from_quat(ark[j, 5:9])).magnitude())
        print(f"{key}: {len(rel)} pairs; LiDAR step median {100 * np.median(d_l):.2f} cm, turn {np.median(a_l):.2f} deg, "
              f"points {np.median(rel[:, 8]):.0f}, rms {np.median(rel[:, 9]):.2f} px")
        print(f"   ARKit - LiDAR: step |diff| median {100 * np.median(np.abs(d_a - d_l)):.2f} cm, p90 {100 * np.percentile(np.abs(d_a - d_l), 90):.2f}; "
              f"ratio of summed steps {d_a.sum() / d_l.sum():.3f}; turn |diff| median {np.median(np.abs(a_a - a_l)):.3f} deg, p90 {np.percentile(np.abs(a_a - a_l), 90):.3f}")
        if ours is not None:
            d_o, a_o = steps(ours[:, 0] * 1e-9, ours[:, 1:4], ours[:, 4:8], frames[i, 1] + delay, frames[j, 1] + delay)
            m = np.isfinite(d_o)
            print(f"   ours - LiDAR ({m.sum()} pairs): step |diff| median {100 * np.median(np.abs(d_o - d_l)[m]):.2f} cm, p90 {100 * np.percentile(np.abs(d_o - d_l)[m], 90):.2f}; "
                  f"ratio of summed steps {d_o[m].sum() / d_l[m].sum():.3f}; turn |diff| median {np.median(np.abs(a_o - a_l)[m]):.3f} deg")
            print(f"   ours - ARKit (same pairs): step |diff| median {100 * np.median(np.abs(d_o - d_a)[m]):.2f} cm; ratio {d_o[m].sum() / d_a[m].sum():.3f}")


if __name__ == "__main__":
    main()
