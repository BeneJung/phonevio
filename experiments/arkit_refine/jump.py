import sys, numpy as np
from scipy.spatial.transform import Rotation as Rot
import fuse
rec, tracks = sys.argv[1], sys.argv[2]
opt = dict(a.split("=") for a in sys.argv[3:])
def rmse(a, b):
    A, B = a - a.mean(0), b - b.mean(0)
    U, s, Vt = np.linalg.svd(A.T @ B); D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    return 100 * np.sqrt(np.mean(np.sum((A @ (Vt.T @ D @ U.T).T - B) ** 2, 1)))
kw = dict(sa=float(opt.get("sa", 0.01)), sp=float(opt.get("sp", 0.05)), verbose=0)
od = np.genfromtxt(rec + "/odometry.csv", delimiter=",", skip_header=1, usecols=range(13))
d = fuse.load(rec, tracks, 3, 0.016)
f, xy, pt, X, ids = fuse.prepare(d, 6)
R0, p0, _ = fuse.bundle(d, f, xy, pt, X, **kw)
n = len(od); a, b = int(0.35 * n), int(0.7 * n)
size = float(opt.get("cm", 19)) / 19
drift = np.zeros(n); drift[a:b] = np.linspace(0, 1, b - a) ** float(opt.get("shape", 1))
bad_od = od.copy()
bad_od[:, 2:5] += drift[:, None] * size * np.array([0.15, 0.05, 0.10])
bad_od[:, 5:9] = (Rot.from_rotvec(drift[:, None] * size * np.radians([0, 3.0, 0])) * Rot.from_quat(od[:, 5:9])).as_quat()
bad = fuse.load(rec, tracks, 3, 0.016, od=bad_od)
print(rec[-10:], f"drift to {19*size:.0f} cm and {3*size:.1f} deg, then a jump back; shape {opt.get('shape', 1)}")
print(f"  jumps found in clean ARKit: {[j[0] for j in d['jumps']]}; in the one with the jump: {[(j[0], round(100*float(np.linalg.norm(j[1])),1)) for j in bad['jumps']]}")
print(f"  ARKit with drift and jump, against ARKit:      {rmse(bad['p'], d['p']):.1f} cm")
f1, xy1, pt1, X1, _ = fuse.prepare(bad, 6)
R1, p1, _ = fuse.bundle(bad, f1, xy1, pt1, X1, **kw)
print(f"  refined without jump handling, against clean refined: {rmse(p1, p0):.1f} cm")
guess = fuse.spread_jumps(bad)
print(f"  first guess (jump spread back), against ARKit: {rmse(guess['p'], d['p']):.1f} cm")
f2, xy2, pt2, X2, _ = fuse.prepare(guess, 6)
R2, p2, _ = fuse.bundle(guess, f2, xy2, pt2, X2, jumps=[j[0] for j in bad["jumps"]], **kw)
print(f"  refined with jump handling, against clean refined:    {rmse(p2, p0):.1f} cm   (clean refined against ARKit: {rmse(p0, d['p']):.1f} cm)")
