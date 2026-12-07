# radial.py <tracks.csv> <odometry.csv> [delay s]: does lens distortion show in the tracks?
#
# Each track is triangulated with ARKit's camera poses, read `delay` after the frame's timestamp
# (docs/OWN_VIO.md, "Refining ARKit's path": the stored pose belongs to the timestamp, the picture
# is taken about 16 ms later). The residual of every observation is split into its radial part
# (signed: + if the point is seen farther from the centre than predicted) and the rest. Lens
# distortion is a radial error that grows with the distance from the centre; errors of timing and
# motion are not radial on average. Then one radial term k1 (x_d = x_u (1 + k1 r^2), r in focal
# lengths) is fitted on half of the tracks, with the points triangulated again, and judged on
# the other half.
# Tracks from `final_check <rec> <out> tracks=<tracks.csv>` (writes <tracks.csv>.frames as well).
import sys
import numpy as np

tracks = np.genfromtxt(sys.argv[1], delimiter=",", skip_header=1)
frames = np.genfromtxt(sys.argv[1] + ".frames", delimiter=",", skip_header=1)
od = np.genfromtxt(sys.argv[2], delimiter=",", names=True)
delay = float(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith('-') else 0.016

ta = od["timestamp"]
pa = np.stack([od["x"], od["y"], od["z"]], 1)
qa = np.stack([od["qx"], od["qy"], od["qz"], od["qw"]], 1)


def rot(q):
    x, y, z, w = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def pose(t):
    i = np.searchsorted(ta, t)
    if i <= 0 or i >= len(ta):
        return None
    a = (t - ta[i - 1]) / (ta[i] - ta[i - 1])
    q0, q1 = qa[i - 1], qa[i]
    if q0 @ q1 < 0:
        q1 = -q1
    return rot((1 - a) * q0 + a * q1), (1 - a) * pa[i - 1] + a * pa[i]   # poses in image axes


F = {}
for f in frames:
    P = pose(f[1] + delay)
    if P is not None:
        F[int(f[0])] = (P[0], P[1], f[2], f[3], f[4], f[5])   # R, c, fx, fy, cx, cy
by = {}
for fr, i, x, y in tracks:
    if int(fr) in F:
        by.setdefault(int(i), []).append((int(fr), x, y))
rows = 2 * np.median([F[k][5] for k in F])   # image height ~ 2 cy
to480 = 480.0 / rows

# per observation: normalised image coordinates (distorted, as measured), and the track's frames
obs = []   # (track, R, c, xn, yn, f)
for i, o in by.items():
    if len(o) < 5:
        continue
    for fr, x, y in o:
        R, c, fx, fy, cx, cy = F[fr]
        obs.append((i, R, c, (x - cx) / fx, (y - cy) / fy, fx))
tid = np.array([o[0] for o in obs])
xn = np.array([o[3] for o in obs])
yn = np.array([o[4] for o in obs])
fpx = np.array([o[5] for o in obs])


def residuals(k1, k2=0.0):
    """Undistort with k1, triangulate each track, return per observation (radius, radial px, other px)."""
    r2 = xn * xn + yn * yn
    s = np.ones_like(r2)
    for _ in range(5):
        ru = r2 * s * s
        s = 1 / (1 + k1 * ru + k2 * ru * ru)
    ux, uy = xn * s, yn * s
    out_r, out_rad, out_tan, out_id = [], [], [], []
    start = 0
    ids = tid
    bounds = np.flatnonzero(np.diff(ids)) + 1
    for a, b in zip(np.r_[0, bounds], np.r_[bounds, len(ids)]):
        Rs = [obs[j][1] for j in range(a, b)]
        Cs = [obs[j][2] for j in range(a, b)]
        D = [R @ np.array([ux[j], uy[j], 1.0]) for R, j in zip(Rs, range(a, b))]
        D = [d / np.linalg.norm(d) for d in D]
        if np.degrees(np.arccos(np.clip(D[0] @ D[-1], -1, 1))) < 2:
            continue
        A = np.zeros((3, 3))
        bb = np.zeros(3)
        for c, d in zip(Cs, D):
            P = np.eye(3) - np.outer(d, d)
            A += P
            bb += P @ c
        X = np.linalg.solve(A, bb)
        for R, c, j in zip(Rs, Cs, range(a, b)):
            p = R.T @ (X - c)
            if p[2] <= 0:
                continue
            u = np.array([p[0] / p[2], p[1] / p[2]])            # predicted, undistorted
            r2u = u @ u
            pd = u * (1 + k1 * r2u + k2 * r2u * r2u)                               # predicted, distorted
            m = np.array([xn[j], yn[j]])                          # measured
            e = (m - pd) * fpx[j] * to480
            rr = np.linalg.norm(pd)
            if rr < 1e-6:
                continue
            radial = e @ (pd / rr)
            out_r.append(rr)
            out_rad.append(radial)
            out_tan.append(np.sqrt(max(e @ e - radial * radial, 0)))
            out_id.append(tid[a])
        start = b
    return np.array(out_r), np.array(out_rad), np.array(out_tan), np.array(out_id)


r, rad, tan, ids = residuals(0.0)
keep = np.hypot(rad, tan) < 5   # leave out gross mismatches
print(f"{len(by)} tracks, {keep.sum()} observations under 5 px; median residual {np.median(np.hypot(rad, tan)[keep]):.2f} px at 480 rows")
print("signed radial residual by distance from the centre (focal lengths): mean px [count]")
for a, b in [(0, .1), (.1, .2), (.2, .3), (.3, .4), (.4, .5), (.5, .6), (.6, .8)]:
    m = keep & (r >= a) & (r < b)
    if m.sum() > 30:
        print(f"  {a:.1f}-{b:.1f}: {rad[m].mean():+.3f} [{m.sum()}]   other part {tan[m].mean():.3f}")

# k1 by a one-dimensional search, chosen on even tracks, judged on odd ones
even = ids % 2 == 0
best = None
for k1 in np.linspace(-0.15, 0.15, 31):
    r_, rad_, tan_, ids_ = residuals(k1)
    e = np.hypot(rad_, tan_)
    ok = e < 5
    sel = ok & (ids_ % 2 == 0)
    held = ok & (ids_ % 2 == 1)
    cost_sel, cost_held = np.mean(e[sel] ** 2), np.mean(e[held] ** 2)
    if best is None or cost_sel < best[1]:
        best = (k1, cost_sel, cost_held)
    if abs(k1) < 1e-9:
        zero = (cost_sel, cost_held)
print(f"k1 chosen on even tracks: {best[0]:+.3f}; mean square residual on odd (held-out) tracks "
      f"{zero[1]:.3f} -> {best[2]:.3f} px^2 ({100 * (1 - best[2] / zero[1]):+.1f} %)")

# two terms, chosen on even tracks, judged on odd ones
if "--two" in sys.argv:
    best2 = None
    for k1 in np.linspace(-0.1, 0.2, 13):
        for k2 in np.linspace(-0.4, 0.2, 13):
            r_, rad_, tan_, ids_ = residuals(k1, k2)
            e = np.hypot(rad_, tan_); ok = e < 5
            cs, ch = np.mean(e[ok & (ids_ % 2 == 0)] ** 2), np.mean(e[ok & (ids_ % 2 == 1)] ** 2)
            if best2 is None or cs < best2[2]:
                best2 = (k1, k2, cs, ch)
    print(f"k1, k2 chosen on even tracks: {best2[0]:+.3f}, {best2[1]:+.3f}; held-out {zero[1]:.3f} -> {best2[3]:.3f} px^2 "
          f"({100 * (1 - best2[3] / zero[1]):+.1f} %)")
