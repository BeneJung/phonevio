import sys, numpy as np
import fuse
rec, tracks = sys.argv[1], sys.argv[2]
imu = np.genfromtxt(rec + "/imu.csv", delimiter=",", skip_header=1)
w_all = np.stack([-imu[:, 5], -imu[:, 4], -imu[:, 6]], 1)
fr = np.genfromtxt(tracks + ".frames", delimiter=",", skip_header=1)
H = 2 * np.median(fr[:, 5])   # about the image height in working pixels
def run(dt, T):
    d = fuse.load(rec, tracks, 3, dt)
    w = np.stack([np.interp(d["t"] + dt, imu[:, 0], w_all[:, k]) for k in range(3)], 1)
    # row of each observation, from its normalised y
    K = fr[::3][:, 2:6]
    y = d["xy"][:, 1] * K[d["f"], 1] + K[d["f"], 3]
    tau = (y / H - 0.5) * T
    ray = np.concatenate([d["xy"], np.ones((len(y), 1))], 1)
    ray = ray + tau[:, None] * np.cross(w[d["f"]], ray)
    d["xy"] = ray[:, :2] / ray[:, 2:3]
    f, xy, pt, X, ids = fuse.prepare(d, 6)
    return fuse.heldout(d["R"].as_matrix(), d["p"], f, xy, pt, X, d["focal"])[0]
for dt in (0.010, 0.016, 0.022):
    print(rec[-10:], f"dt {1000*dt:.0f} ms:", " | ".join(f"T {1000*T:+.0f}: {run(dt, T):.2f}" for T in (-0.02, -0.01, 0, 0.01, 0.02, 0.03)), flush=True)
