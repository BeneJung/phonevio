# ate.py <trajectory.txt (ns IMU clock)> <odometry.csv> [delay]: rigid fit (no scale) to ARKit, RMS in cm; coverage
import sys, numpy as np
tr = np.loadtxt(sys.argv[1]); delay = float(sys.argv[3]) if len(sys.argv) > 3 else 0.015
od = np.genfromtxt(sys.argv[2], delimiter=",", skip_header=1)
ta, pa = od[:, 0], od[:, 2:5]
t = tr[:, 0] * 1e-9 - delay
idx = np.clip(np.searchsorted(ta, t), 1, len(ta) - 1)
idx = np.where(np.abs(ta[idx - 1] - t) < np.abs(ta[idx] - t), idx - 1, idx)
ok = np.abs(ta[idx] - t) < 0.02
P, Q = tr[ok, 1:4], pa[idx[ok]]
mp, mq = P.mean(0), Q.mean(0)
U, _, Vt = np.linalg.svd((P - mp).T @ (Q - mq))
D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
R = (U @ D @ Vt).T
E = (R @ (P - mp).T).T + mq - Q
rms = np.sqrt((E ** 2).sum(1).mean())
span = ta[-1] - ta[0]
cov = (t[ok][-1] - t[ok][0]) / span if ok.sum() > 1 else 0
print(f"ATE {100*rms:.1f} cm, poses {ok.sum()}, covers {100*cov:.0f} %, starts {t[ok][0]-ta[0]:.1f} s after the recording's start")
