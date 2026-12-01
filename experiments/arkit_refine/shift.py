import sys, numpy as np
from scipy.spatial.transform import Rotation as Rot, Slerp
import fuse
rec, tracks = sys.argv[1], sys.argv[2]
d = fuse.load(rec, tracks, 3)
od = np.genfromtxt(rec + "/odometry.csv", delimiter=",", skip_header=1, usecols=range(13))
sl = Slerp(od[:, 0], Rot.from_quat(od[:, 5:9]))
f, xy, pt, X, ids = fuse.prepare(d, 6)
out = []
for dt in [float(a) for a in sys.argv[3:]]:
    t = np.clip(d["t"] + dt, od[0, 0], od[-1, 0])
    R = sl(t); p = np.stack([np.interp(t, od[:, 0], od[:, 2 + k]) for k in range(3)], 1)
    e = fuse.heldout(R.as_matrix(), p, f, xy, pt, X, d["focal"])
    out.append(f"{1000*dt:+.0f} ms: {e[0]:.2f}")
print(rec[-10:], " | ".join(out))
