# trackq.py <tracks.csv> <odometry.csv> [rows]: quality of the tracks against ARKit's poses.
# Each track is triangulated with ARKit's camera poses; the distance of each observation from
# the reprojected point (px, scaled to 480 rows) is reported against the track's age.
import sys, numpy as np
tracks = np.genfromtxt(sys.argv[1], delimiter=",", skip_header=1)
frames = np.genfromtxt(sys.argv[1] + ".frames", delimiter=",", skip_header=1)
od = np.genfromtxt(sys.argv[2], delimiter=",", names=True)
rows = float(sys.argv[3]) if len(sys.argv) > 3 else 480
to480 = 480.0 / rows
def quat(qx, qy, qz, qw):
    return np.array([[1-2*(qy*qy+qz*qz), 2*(qx*qy-qz*qw), 2*(qx*qz+qy*qw)],
                     [2*(qx*qy+qz*qw), 1-2*(qx*qx+qz*qz), 2*(qy*qz-qx*qw)],
                     [2*(qx*qz-qy*qw), 2*(qy*qz+qx*qw), 1-2*(qx*qx+qy*qy)]])
flip = np.eye(3)   # odometry.csv already holds the pose of the image camera (x right, y down, z forward)
pose = {}
for r in od:
    pose[round(float(r["timestamp"]), 6)] = (quat(r["qx"], r["qy"], r["qz"], r["qw"]) @ flip, np.array([r["x"], r["y"], r["z"]]))
F = {}
for f in frames:
    key = round(float(f[1]), 6)
    if key in pose: F[int(f[0])] = (f[1], *pose[key], f[2], f[3], f[4], f[5])
by = {}
for fr, i, x, y in tracks:
    if int(fr) in F: by.setdefault(int(i), []).append((int(fr), x, y))
ages, res = [], []
used = 0
for i, obs in by.items():
    if len(obs) < 5: continue
    t0 = F[obs[0][0]][0]
    if F[obs[-1][0]][0] - t0 < 0.5: continue
    C, D = [], []
    for fr, x, y in obs:
        t, R, c, fx, fy, cx, cy = F[fr]
        d = R @ np.array([(x - cx) / fx, (y - cy) / fy, 1.0]); D.append(d / np.linalg.norm(d)); C.append(c)
    C, D = np.array(C), np.array(D)
    # enough parallax between first and last ray
    if np.degrees(np.arccos(np.clip(D[0] @ D[-1], -1, 1))) < 2: continue
    A = np.zeros((3, 3)); b = np.zeros(3)
    for c, d in zip(C, D):
        P = np.eye(3) - np.outer(d, d); A += P; b += P @ c
    X = np.linalg.solve(A, b)
    for (fr, x, y) in obs:
        t, R, c, fx, fy, cx, cy = F[fr]
        p = R.T @ (X - c)
        if p[2] <= 0: break
        u, v = fx * p[0] / p[2] + cx, fy * p[1] / p[2] + cy
        ages.append(t - t0); res.append(np.hypot(u - x, v - y) * to480)
    used += 1
ages, res = np.array(ages), np.array(res)
print(f"tracks used {used}, observations {len(res)}; median residual {np.median(res):.2f} px, share over 3 px {100*np.mean(res>3):.1f} %")
print("by age [s]: " + "  ".join(f"{a}-{b}: {np.median(res[(ages>=a)&(ages<b)]):.2f}" for a, b in [(0,.25),(.25,.5),(.5,1),(1,2),(2,4)] if ((ages>=a)&(ages<b)).sum() > 50))
