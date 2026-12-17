"""A path against ARKit's: rigid fit (cm), with the size freed (cm, and the size), and where it goes wrong.

    python score.py <trajectory.txt (ns, IMU clock)> <odometry.csv> <delay s> [window s]

Per window: the ratio of our path length to ARKit's (the local size) and the heading error in
degrees after the one rigid fit.
"""
from __future__ import annotations

import sys

import numpy as np


def fit(P: np.ndarray, Q: np.ndarray, scale: bool) -> tuple[np.ndarray, float, np.ndarray]:
    mp, mq = P.mean(0), Q.mean(0)
    U, S, Vt = np.linalg.svd((P - mp).T @ (Q - mq))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = (U @ D @ Vt).T
    s = float((S * np.diag(D)).sum() / ((P - mp) ** 2).sum()) if scale else 1.0
    return R, s, mq - s * R @ mp


def main() -> None:
    tr = np.loadtxt(sys.argv[1])
    od = np.genfromtxt(sys.argv[2], delimiter=",", skip_header=1)
    delay = float(sys.argv[3])
    window = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
    ta, pa = od[:, 0], od[:, 2:5]
    t = tr[:, 0] * 1e-9 - delay
    idx = np.clip(np.searchsorted(ta, t), 1, len(ta) - 1)
    idx = np.where(np.abs(ta[idx - 1] - t) < np.abs(ta[idx] - t), idx - 1, idx)
    ok = np.abs(ta[idx] - t) < 0.02
    P, Q, tt = tr[ok, 1:4], pa[idx[ok]], t[ok]
    R, _, sh = fit(P, Q, False)
    E = P @ R.T + sh - Q
    Rs, s, shs = fit(P, Q, True)
    Es = s * P @ Rs.T + shs - Q
    print(f"rigid {100 * np.sqrt((E ** 2).sum(1).mean()):.1f} cm; size freed {100 * np.sqrt((Es ** 2).sum(1).mean()):.1f} cm at size {s:.3f}; "
          f"path ours {np.linalg.norm(np.diff(P, axis=0), axis=1).sum():.2f} m, ARKit {np.linalg.norm(np.diff(Q, axis=0), axis=1).sum():.2f} m")
    if window > 0:
        line = []
        for a in np.arange(tt[0], tt[-1], window):
            m = (tt >= a) & (tt < a + window)
            if m.sum() < 5:
                continue
            lo = np.linalg.norm(np.diff(P[m][::5], axis=0), axis=1).sum()
            la = np.linalg.norm(np.diff(Q[m][::5], axis=0), axis=1).sum()
            line.append(f"{a - tt[0]:.0f}s:{lo / max(la, 1e-6):.2f}/{100 * np.linalg.norm(E[m], axis=1).mean():.0f}")
        print("  local size / error cm: " + " ".join(line))


if __name__ == "__main__":
    main()
