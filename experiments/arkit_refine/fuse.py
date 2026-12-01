"""Prototype: refine ARKit's poses with our own tracks over the whole recording.

usage: fuse.py <recording folder> <tracks.csv> [every=3] [minlen=6] [st=...] [sr=...]
Evaluation without ground truth: tracks are split 80/20 by id; the 20 % never enter the
optimisation. For a set of poses, each held-back track gets its best 3D point (poses fixed)
and the remaining reprojection error is what the poses cannot explain.
"""
import sys, time
import numpy as np
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
from scipy.spatial.transform import Rotation as Rot


def load(rec, tracks_file, every, dt=0.0, od=None):
    fr = np.genfromtxt(tracks_file + ".frames", delimiter=",", skip_header=1)
    if od is None: od = np.genfromtxt(rec + "/odometry.csv", delimiter=",", skip_header=1, usecols=range(13))
    idx = np.searchsorted(od[:, 0], fr[:, 1] - 1e-5)
    idx = np.clip(idx, 0, len(od) - 1)
    assert np.max(np.abs(od[idx, 0] - fr[:, 1])) < 1e-4, "frame times do not match odometry.csv"
    tr = np.loadtxt(tracks_file, delimiter=",", skiprows=1)
    keep = np.arange(0, len(fr), every)
    newindex = -np.ones(len(fr), int); newindex[keep] = np.arange(len(keep))
    f = tr[:, 0].astype(int)
    m = newindex[f] >= 0
    tr = tr[m]; f = newindex[tr[:, 0].astype(int)]
    K = fr[keep][:, 2:6]
    rays = np.stack([(tr[:, 2] - K[f, 2]) / K[f, 0], (tr[:, 3] - K[f, 3]) / K[f, 1]], 1)
    # ARKit's pose for the moment the picture was taken: `dt` after the frame's timestamp.
    from scipy.spatial.transform import Slerp
    tq = np.clip(fr[keep, 1] + dt, od[0, 0], od[-1, 0])
    Rq = Slerp(od[:, 0], Rot.from_quat(od[:, 5:9]))(tq)
    pq = np.stack([np.interp(tq, od[:, 0], od[:, 2 + k]) for k in range(3)], 1)
    # Jumps, on ARKit's own poses (every camera frame): a step that would need more than
    # 40 m/s^2, which a hand does not do. Each as (edge between the poses used, shift, turn).
    jumps = []
    P = od[:, 2:5]; T = od[:, 0]; Q = Rot.from_quat(od[:, 5:9])
    v = (P[1:] - P[:-1])
    for k in range(2, len(v) - 2):
        h = np.median(T[k - 1:k + 3] - T[k - 2:k + 2])
        dp = v[k] - 0.5 * (v[k - 1] + v[k + 1])
        if np.linalg.norm(dp) / h ** 2 > 40 and np.linalg.norm(v[k - 1] - v[k + 1]) / h ** 2 < 40:
            before = (Q[k - 1].inv() * Q[k]).as_rotvec(); after = (Q[k + 1].inv() * Q[k + 2]).as_rotvec()
            dR = (Q[k + 1] * Rot.from_rotvec(-0.5 * (before + after)) * Q[k].inv()).as_rotvec()
            edge = int(np.searchsorted(tq, T[k + 1]) - 1)        # between poses edge and edge + 1
            if 0 <= edge < len(tq) - 1: jumps.append((edge, dp, dR))
    return dict(jumps=jumps, t=fr[keep, 1], p=pq, R=Rq, f=f, id=tr[:, 1].astype(int),
                xy=rays, focal=float(np.median(K[:, 0])))


def triangulate(Rm, p, f, xy):
    """Midpoint of the rays of one track. Rm: (n,3,3) world<-camera."""
    d = np.concatenate([xy, np.ones((len(xy), 1))], 1)
    d /= np.linalg.norm(d, axis=1)[:, None]
    dw = np.einsum("nij,nj->ni", Rm[f], d)
    A = np.eye(3)[None] - dw[:, :, None] * dw[:, None, :]
    try:
        return np.linalg.solve(A.sum(0), np.einsum("nij,nj->ni", A, p[f]).sum(0))
    except np.linalg.LinAlgError:
        return None


def project(Rm, p, f, X):
    """Normalised image coordinates of points X (one per observation) in cameras f."""
    c = np.einsum("nji,nj->ni", Rm[f], X - p[f])
    return c[:, :2] / c[:, 2:3], c[:, 2]


def refine_points(Rm, p, f, xy, pt, X, iters=5):
    """Gauss-Newton on the points alone, poses fixed. pt: index of the point per observation."""
    X = X.copy()
    for _ in range(iters):
        c = np.einsum("nji,nj->ni", Rm[f], X[pt] - p[f])
        z = np.maximum(c[:, 2], 1e-3)
        r = c[:, :2] / z[:, None] - xy
        Rt = np.transpose(Rm[f], (0, 2, 1))
        J = (Rt[:, :2, :] - (c[:, :2] / z[:, None])[:, :, None] * Rt[:, 2:3, :]) / z[:, None, None]
        w = 1.0 / np.maximum(1.0, np.linalg.norm(r, axis=1) / 0.002)  # Huber at about 1.4 px
        H = np.zeros((len(X), 3, 3)); g = np.zeros((len(X), 3))
        np.add.at(H, pt, np.einsum("n,nki,nkj->nij", w, J, J))
        np.add.at(g, pt, np.einsum("n,nki,nk->ni", w, J, r))
        H += 1e-9 * np.eye(3)[None]
        X -= np.linalg.solve(H, g[:, :, None])[:, :, 0]
    return X


def prepare(d, minlen):
    """Tracks as points: index per observation, first guess by triangulation, bad ones dropped."""
    Rm = d["R"].as_matrix()
    ids, inv, counts = np.unique(d["id"], return_inverse=True, return_counts=True)
    ok = counts[inv] >= minlen
    f, xy, tid = d["f"][ok], d["xy"][ok], d["id"][ok]
    ids, pt = np.unique(tid, return_inverse=True)
    order = np.argsort(pt, kind="stable"); f, xy, pt = f[order], xy[order], pt[order]
    starts = np.r_[0, np.cumsum(np.bincount(pt))]
    X = np.zeros((len(ids), 3)); good = np.zeros(len(ids), bool)
    for k in range(len(ids)):
        s = slice(starts[k], starts[k + 1])
        x = triangulate(Rm, d["p"], f[s], xy[s])
        if x is None: continue
        uv, z = project(Rm, d["p"], f[s], np.repeat(x[None], s.stop - s.start, 0))
        base = np.linalg.norm(np.ptp(d["p"][f[s]], axis=0))
        if z.min() > 0.05 and base / max(np.median(z), 1e-6) > 0.02 and np.median(np.linalg.norm(uv - xy[s], axis=1)) < 0.02:
            X[k] = x; good[k] = True
    m = good[pt]
    remap = -np.ones(len(ids), int); remap[good] = np.arange(good.sum())
    return f[m], xy[m], remap[pt[m]], X[good], ids[good]


def spread_jumps(d):
    """First guess: each jump is the correction of a drift that grew evenly since the last
    anchor (the start or the jump before), so it is taken back out of the poses before it."""
    p = d["p"].copy(); rv = np.zeros((len(p), 3))
    last = 0
    for k, dp, dR in sorted(d["jumps"], key=lambda j: j[0]):
        ramp = np.zeros(len(p)); ramp[last:k + 1] = np.linspace(0, 1, k + 1 - last)
        p += ramp[:, None] * dp
        rv += ramp[:, None] * dR
        last = k + 1
    out = dict(d); out["p"] = p; out["R"] = Rot.from_rotvec(rv) * d["R"]
    return out


def heldout(Rm, p, f, xy, pt, X, focal):
    X = refine_points(Rm, p, f, xy, pt, X, 8)
    uv, z = project(Rm, p, f, X[pt])
    e = np.linalg.norm(uv - xy, axis=1) * focal
    e = e[z > 0]
    return np.median(e), np.sqrt(np.mean(np.sort(e ** 2)[: int(0.95 * len(e))])), np.mean(e > 2)


def bundle(d, f, xy, pt, X, st=0.003, sr=0.001, spx=0.5, sa=0.01, sp=0.05, verbose=1, jumps=None, prior=None):
    """`prior`: the poses ARKit's motion between neighbours is taken from (d if None; d may be a first guess).
    With `jumps`: no prior across those edges, and the absolute prior only in the second after each."""
    """Poses (all but the first) and points; ARKit's motion between neighbours as a robust prior."""
    n = len(d["t"]); m = len(X)
    R0 = d["R"]; p0 = d["p"]
    pr = prior or d
    relR = (pr["R"][:-1].inv() * pr["R"][1:])             # ARKit: rotation from k to k+1
    relp = pr["R"][:-1].inv().apply(pr["p"][1:] - pr["p"][:-1])   # and the step, in camera k
    wrel = np.ones(n - 1); wabs = np.ones(n - 1)
    if jumps is not None:
        wabs[:] = 0.0                                     # ARKit's place counts only right after it corrected itself
        for k in jumps:
            wrel[k] = 0.1
            wabs[k:min(n - 1, k + 10)] = 1.0
        Ra, pa = pr["R"], pr["p"]
    else:
        Ra, pa = R0, p0
    step = np.linalg.norm(relp, axis=1)
    sig_t = st + 0.02 * step                              # m
    spn = spx / d["focal"]

    def unpack(x):
        w = np.vstack([np.zeros(3), x[: 3 * (n - 1)].reshape(-1, 3)])
        dp = np.vstack([np.zeros(3), x[3 * (n - 1): 6 * (n - 1)].reshape(-1, 3)])
        return R0 * Rot.from_rotvec(w), p0 + dp, x[6 * (n - 1):].reshape(-1, 3)

    def fun(x):
        R, p, Xp = unpack(x)
        Rm = R.as_matrix()
        c = np.einsum("nji,nj->ni", Rm[f], Xp[pt] - p[f])
        z = np.where(np.abs(c[:, 2]) < 1e-3, 1e-3, c[:, 2])
        r1 = ((c[:, :2] / z[:, None]) - xy) / spn
        r2 = (relR.inv() * (R[:-1].inv() * R[1:])).as_rotvec() / sr * wrel[:, None]
        r3 = (R[:-1].inv().apply(p[1:] - p[:-1]) - relp) / sig_t[:, None] * wrel[:, None]
        # ARKit's absolute pose, weakly: it knows gravity, and the path must not wander off.
        r4 = (Ra[1:].inv() * R[1:]).as_rotvec() / sa * wabs[:, None]
        r5 = (p[1:] - pa[1:]) / sp * wabs[:, None]
        return np.concatenate([r1.ravel(), r2.ravel(), r3.ravel(), r4.ravel(), r5.ravel()])

    no = len(f)
    S = lil_matrix((2 * no + 12 * (n - 1), 6 * (n - 1) + 3 * m), dtype=int)
    rows = np.arange(no)
    for a in range(2):
        for b in range(3):
            cam = f > 0
            S[2 * rows[cam] + a, 3 * (f[cam] - 1) + b] = 1
            S[2 * rows[cam] + a, 3 * (n - 1) + 3 * (f[cam] - 1) + b] = 1
            S[2 * rows + a, 6 * (n - 1) + 3 * pt + b] = 1
    for k in range(n - 1):
        base2 = 2 * no + 3 * k; base3 = 2 * no + 3 * (n - 1) + 3 * k
        for cam in (k, k + 1):
            if cam == 0: continue
            S[base2:base2 + 3, 3 * (cam - 1):3 * cam] = 1
            S[base3:base3 + 3, 3 * (cam - 1):3 * cam] = 1
            S[base3:base3 + 3, 3 * (n - 1) + 3 * (cam - 1):3 * (n - 1) + 3 * cam] = 1
    for k in range(n - 1):
        b4 = 2 * no + 6 * (n - 1) + 3 * k; b5 = 2 * no + 9 * (n - 1) + 3 * k
        S[b4:b4 + 3, 3 * k:3 * k + 3] = 1
        S[b5:b5 + 3, 3 * (n - 1) + 3 * k:3 * (n - 1) + 3 * k + 3] = 1
    x0 = np.concatenate([np.zeros(6 * (n - 1)), X.ravel()])
    tic = time.time()
    res = least_squares(fun, x0, jac_sparsity=S, loss="soft_l1", f_scale=2.0, x_scale="jac", method="trf",
                        max_nfev=40, verbose=0, ftol=1e-5, xtol=1e-7)
    if verbose: print(f"  bundle: {n} poses, {m} points, {no} observations, cost {res.cost:.0f}, {res.nfev} steps, {time.time() - tic:.0f} s")
    return unpack(res.x)


if __name__ == "__main__":
    rec, tracks = sys.argv[1], sys.argv[2]
    opt = dict(a.split("=") for a in sys.argv[3:])
    d = load(rec, tracks, int(opt.get("every", 3)), float(opt.get("dt", 0)))
    f, xy, pt, X, ids = prepare(d, int(opt.get("minlen", 6)))
    test = (ids * 2654435761 % 5) == 0
    tm = test[pt]
    def sub(mask_pts, mask_obs):
        remap = -np.ones(len(ids), int); remap[mask_pts] = np.arange(mask_pts.sum())
        return f[mask_obs], xy[mask_obs], remap[pt[mask_obs]], X[mask_pts]
    ftr, xytr, pttr, Xtr = sub(~test, ~tm)
    fte, xyte, ptte, Xte = sub(test, tm)
    print(f"{rec[-10:]}: {len(d['t'])} poses, {len(ids)} tracks ({test.sum()} held back), {len(f)} observations, focal {d['focal']:.0f} px")
    Rm = d["R"].as_matrix()
    a = heldout(Rm, d["p"], fte, xyte, ptte, Xte, d["focal"])
    print(f"  ARKit as recorded:  held-back error median {a[0]:.3f} px, rms(95%) {a[1]:.3f} px, over 2 px {100 * a[2]:.1f} %")
    R, p, _ = bundle(d, ftr, xytr, pttr, Xtr, st=float(opt.get("st", 0.003)), sr=float(opt.get("sr", 0.001)),
                     sa=float(opt.get("sa", 0.01)), sp=float(opt.get("sp", 0.05)))
    import gyrocheck
    print("  gyro: ARKit %.4f, refined %.4f deg per step (rotation between neighbours against the gyro)" % (
        gyrocheck.check(rec, d["t"] + float(opt.get("dt", 0)), d["R"]), gyrocheck.check(rec, d["t"] + float(opt.get("dt", 0)), R)))
    b = heldout(R.as_matrix(), p, fte, xyte, ptte, Xte, d["focal"])
    print(f"  refined:            held-back error median {b[0]:.3f} px, rms(95%) {b[1]:.3f} px, over 2 px {100 * b[2]:.1f} %")
    moved = np.linalg.norm(p - d["p"], axis=1)
    turned = np.degrees((d["R"].inv() * R).magnitude())
    print(f"  moved from ARKit: median {100 * np.median(moved):.1f} cm, max {100 * moved.max():.1f} cm; turned median {np.median(turned):.2f} deg, max {turned.max():.2f} deg")
    if "out" in opt:
        q = R.as_quat()
        np.savetxt(opt["out"], np.column_stack([d["t"] * 1e9, p, q]), fmt="%.0f %.7f %.7f %.7f %.7f %.7f %.7f %.7f")
