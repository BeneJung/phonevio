# diag.py <trajectory.txt> <odometry.csv> <delay>: rigid and similarity error, scale, error over time
import sys, numpy as np
tr = np.loadtxt(sys.argv[1]); delay = float(sys.argv[3])
od = np.genfromtxt(sys.argv[2], delimiter=",", skip_header=1)
ta, pa = od[:, 0], od[:, 2:5]
t = tr[:, 0] * 1e-9 - delay
idx = np.clip(np.searchsorted(ta, t), 1, len(ta) - 1)
idx = np.where(np.abs(ta[idx - 1] - t) < np.abs(ta[idx] - t), idx - 1, idx)
ok = np.abs(ta[idx] - t) < 0.02
P, Q, T = tr[ok, 1:4], pa[idx[ok]], t[ok] - ta[0]
def fit(P, Q, scale):
    mp, mq = P.mean(0), Q.mean(0); X, Y = P - mp, Q - mq
    U, D, Vt = np.linalg.svd(X.T @ Y)
    S = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]); R = (U @ S @ Vt).T
    s = (D * np.diag(S)).sum() / (X ** 2).sum() if scale else 1.0
    return s, R, mq - s * R @ mp
for scale in (False, True):
    s, R, c = fit(P, Q, scale)
    E = np.linalg.norm((s * (R @ P.T)).T + c - Q, axis=1)
    print(("sim3" if scale else "rigid") + f" {100*np.sqrt((E**2).mean()):.1f} cm, scale {s:.3f}", end="; ")
# path length ratio per 10 s window (local scale against ARKit)
print("\nlocal scale per 10 s:", end=" ")
for a in np.arange(0, T[-1], 10):
    m = (T >= a) & (T < a + 10)
    if m.sum() < 20: continue
    lp = np.linalg.norm(np.diff(P[m], axis=0), axis=1).sum(); lq = np.linalg.norm(np.diff(Q[m], axis=0), axis=1).sum()
    print(f"{lp/lq:.2f}", end=" ")
print()
