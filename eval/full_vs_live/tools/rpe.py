# rpe.py <odometry.csv> <bin s> <label:traj:delay> ...: error of the 2-s displacement against ARKit, per time bin (cm)
import sys, numpy as np
od = np.genfromtxt(sys.argv[1], delimiter=",", skip_header=1); ta, pa = od[:, 0], od[:, 2:5]
B = float(sys.argv[2]); span = 2.0
def series(path, delay):
    tr = np.loadtxt(path); t = tr[:, 0] * 1e-9 - delay; p = tr[:, 1:4]
    g = np.stack([np.interp(t, ta, pa[:, k]) for k in range(3)], 1)
    # rigid alignment of the whole path (rotation only matters for direction of displacements)
    mp, mq = p.mean(0), g.mean(0); U, _, Vt = np.linalg.svd((p - mp).T @ (g - mq))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]); R = (U @ D @ Vt).T
    j = np.searchsorted(t, t + span); ok = j < len(t)
    e = np.full(len(t), np.nan)
    e[ok] = np.linalg.norm((R @ (p[j[ok]] - p[ok]).T).T - (g[j[ok]] - g[ok]), axis=1)
    return t - ta[0], e
rows = {}
for arg in sys.argv[3:]:
    label, path, d = arg.split(":")
    t, e = series(path, float(d))
    rows.setdefault(label, []).append((t, e))
T = max(max(t[-1] for t, _ in v) for v in rows.values())
bins = np.arange(0, T, B)
print("from s  " + "".join(f"{b:6.0f}" for b in bins))
for label, v in rows.items():
    vals = []
    for b in bins:
        per = [np.nanmedian(e[(t >= b) & (t < b + B)]) if ((t >= b) & (t < b + B)).sum() else np.nan for t, e in v]
        vals.append(100 * np.nanmean(per))
    print(f"{label:7s} " + "".join(f"{x:6.1f}" for x in vals))
