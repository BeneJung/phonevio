"""LiDAR depth as a measure of truth for the odometry (docs/OWN_VIO.md, "LiDAR as the judge").

For a recording made with LiDAR depth on, looks up the depth at every tracked point and derives
what no part of our pipeline and none of ARKit's poses went into:

- the metric motion of the camera between two frames (points of frame i with their depth, seen
  again in frame j, and the other way round: a two-sided PnP), and
- per tracked point and frame its position in the camera frame, in metres.

Input: the recording folder (depth/, confidence/, odometry.csv) and the tracks of the pass
(`final_check <rec> out.txt tracks=<file>`: <file> and <file>.frames).
Output: <out>.npz with the depth per observation and the relative motions.

    python depth_truth.py <recording> <tracks file> <out.npz> [gap_s ...]
"""
from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

DEPTH_W, DEPTH_H = 256, 192
MIN_CONFIDENCE = 2          # ARKit: 0 low, 1 medium, 2 high
MAX_RELATIVE_RANGE = 0.05   # the four depth pixels around a point may differ by this share
MIN_DEPTH_M, MAX_DEPTH_M = 0.3, 5.0
PNP_PX = 1.0                # reprojection limit at 240 rows
MIN_POINTS = 12
GYRO_SIGMA = 0.002          # rad: how far the points may turn a pair away from the gyro


def load_tracks(path: Path) -> tuple[np.ndarray, np.ndarray]:
    obs = np.loadtxt(path, delimiter=",", skiprows=1)            # frame, id, x, y (working pixels)
    frames = np.loadtxt(str(path) + ".frames", delimiter=",", skiprows=1)  # frame, t, fx, fy, cx, cy
    return obs, frames


def load_arkit(rec: Path) -> np.ndarray:
    rows = []
    for line in (rec / "odometry.csv").read_text().splitlines()[1:]:
        p = [s.strip() for s in line.split(",")]
        rows.append([float(p[0]), int(p[1])] + [float(v) for v in p[2:13]])
    return np.array(rows)   # t, frame, x y z, qx qy qz qw, fx fy cx cy


def depth_at(rec: Path, number: int, xy: np.ndarray, width: int, height: int) -> np.ndarray:
    """Depth in metres at working-pixel positions xy (N, 2); NaN where it is not to be trusted."""
    d = cv2.imread(str(rec / "depth" / f"{number:06d}.png"), cv2.IMREAD_UNCHANGED)
    c = cv2.imread(str(rec / "confidence" / f"{number:06d}.png"), cv2.IMREAD_UNCHANGED)
    out = np.full(len(xy), np.nan)
    if d is None or c is None:
        return out
    d = d.astype(np.float64) / 1000.0
    u = (xy[:, 0] + 0.5) * DEPTH_W / width - 0.5
    v = (xy[:, 1] + 0.5) * DEPTH_H / height - 0.5
    u0 = np.floor(u).astype(int)
    v0 = np.floor(v).astype(int)
    ok = (u0 >= 0) & (v0 >= 0) & (u0 < DEPTH_W - 1) & (v0 < DEPTH_H - 1)
    u0, v0, a, b = u0[ok], v0[ok], (u - np.floor(u))[ok], (v - np.floor(v))[ok]
    q = np.stack([d[v0, u0], d[v0, u0 + 1], d[v0 + 1, u0], d[v0 + 1, u0 + 1]])
    conf = np.stack([c[v0, u0], c[v0, u0 + 1], c[v0 + 1, u0], c[v0 + 1, u0 + 1]]).min(axis=0)
    z = (1 - a) * (1 - b) * q[0] + a * (1 - b) * q[1] + (1 - a) * b * q[2] + a * b * q[3]
    good = (conf >= MIN_CONFIDENCE) & (q.min(axis=0) > MIN_DEPTH_M) & (q.max(axis=0) < MAX_DEPTH_M)
    good &= (q.max(axis=0) - q.min(axis=0)) < MAX_RELATIVE_RANGE * q.min(axis=0)
    idx = np.flatnonzero(ok)
    out[idx[good]] = z[good]
    return out


def _project(X: np.ndarray) -> np.ndarray:
    return X[:, :2] / X[:, 2:3]


def gyro_rotation(imu: np.ndarray, a: float, b: float) -> np.ndarray:
    """Rotation vector of the camera's turn from time a to b (camera j's axes seen from camera i),
    from the gyro samples (t, gx, gy, gz in the camera's axes), each held until the next."""
    t = imu[:, 0]
    k0 = max(int(np.searchsorted(t, a, side="right")) - 1, 0)
    k1 = max(int(np.searchsorted(t, b, side="left")), k0 + 1)
    edges = np.clip(t[k0:k1 + 1], a, b)
    edges[0], edges[-1] = a, b
    R = Rotation.identity()
    for k in range(k0, k1):
        R = R * Rotation.from_rotvec(imu[min(k, len(imu) - 1), 1:4] * (edges[k - k0 + 1] - edges[k - k0]))
    return R.as_rotvec()


def relative_pose(ni: np.ndarray, zi: np.ndarray, nj: np.ndarray, zj: np.ndarray, focal: float,
                  gyro: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, int, float] | None:
    """Motion from frame i to j: X_j = R X_i + t. ni, nj are normalised image points (N, 2) of the
    same tracks, zi, zj their LiDAR depths (NaN where unknown). `gyro`: the camera's turn from i to
    j as a rotation vector; the rotation is then held to it within GYRO_SIGMA and only the
    translation comes from the points. Returns R, t, points used, rms px."""
    has_i, has_j = np.isfinite(zi), np.isfinite(zj)
    if has_i.sum() < MIN_POINTS:
        return None
    Xi = np.column_stack([ni[has_i] * zi[has_i, None], zi[has_i]])
    if gyro is not None:
        # with the rotation known the translation is linear: n_j x (R X_i + t) = 0; 2-point RANSAC
        rvec = -gyro
        Xr = Xi @ Rotation.from_rotvec(rvec).as_matrix().T
        n = nj[has_i]
        A = np.zeros((len(n), 2, 3))
        A[:, 0, 0], A[:, 0, 2], A[:, 1, 1], A[:, 1, 2] = 1, -n[:, 0], 1, -n[:, 1]
        rhs = -np.einsum("nij,nj->ni", A, Xr)
        rng = np.random.default_rng(0)
        best, tvec = -1, np.zeros(3)
        for _ in range(100):
            pick = rng.choice(len(n), 2, replace=False)
            cand = np.linalg.lstsq(A[pick].reshape(4, 3), rhs[pick].ravel(), rcond=None)[0]
            Xc = Xr + cand
            good = (np.linalg.norm(_project(Xc) - n, axis=1) * focal < 2 * PNP_PX) & (Xc[:, 2] > 0)
            if good.sum() > best:
                best, tvec = int(good.sum()), cand
        if best < MIN_POINTS:
            return None
    else:
        ok, rvec, tvec, inl = cv2.solvePnPRansac(Xi, nj[has_i], np.eye(3), None, reprojectionError=PNP_PX / focal,
                                                 iterationsCount=200, flags=cv2.SOLVEPNP_EPNP)
        if not ok or inl is None or len(inl) < MIN_POINTS:
            return None
    Xj = np.column_stack([nj * np.where(has_j, zj, 1.0)[:, None], np.where(has_j, zj, 1.0)])
    Xi_all = np.column_stack([ni * np.where(has_i, zi, 1.0)[:, None], np.where(has_i, zi, 1.0)])

    def residuals(x: np.ndarray) -> np.ndarray:
        R = Rotation.from_rotvec(x[:3]).as_matrix()
        fwd = (_project(Xi_all @ R.T + x[3:]) - nj)[has_i]          # i's points seen in j
        back = (_project((Xj - x[3:]) @ R) - ni)[has_j]             # j's points seen in i
        r = np.concatenate([fwd.ravel(), back.ravel()]) * focal
        if gyro is not None:   # outside the robust loss's reach in practice: sigma of GYRO_SIGMA rad as 1 px
            r = np.concatenate([r, (x[:3] + gyro) / GYRO_SIGMA])
        return r

    x0 = np.concatenate([rvec.ravel(), tvec.ravel()])
    sol = least_squares(residuals, x0, loss="cauchy", f_scale=PNP_PX)
    r = residuals(sol.x)
    r = (r[:-3] if gyro is not None else r).reshape(-1, 2)
    fit = np.hypot(r[:, 0], r[:, 1]) < 2 * PNP_PX
    if fit.sum() < MIN_POINTS:
        return None
    return (Rotation.from_rotvec(sol.x[:3]).as_matrix(), sol.x[3:], int(fit.sum()),
            float(np.sqrt(np.mean(r[fit] ** 2) * 2)))


def main() -> None:
    rec, tracks_path, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    rest = sys.argv[4:]
    imu, delay = None, 0.015
    for a in list(rest):
        if a.startswith("imu="):       # the IMU dump of `final_check dumpOdometry=`: hold the rotation to the gyro
            imu = np.loadtxt(a[4:])
            rest.remove(a)
        elif a.startswith("delay="):   # s, camera behind the IMU
            delay = float(a[6:])
            rest.remove(a)
    gaps_s = [float(a) for a in rest] or [0.1, 0.5, 1.0]
    obs, frames = load_tracks(tracks_path)
    arkit = load_arkit(rec)
    n = len(frames)
    height = 240
    width = 320
    # the recording's frame number of each pass frame, by time stamp
    k = np.searchsorted(arkit[:, 0], frames[:, 1])
    k = np.clip(k, 1, len(arkit) - 1)
    k = np.where(np.abs(arkit[k - 1, 0] - frames[:, 1]) < np.abs(arkit[k, 0] - frames[:, 1]), k - 1, k)
    recorded = np.abs(arkit[k, 0] - frames[:, 1]) < 1e-3   # frames from before the recording have no depth
    number = arkit[k, 1].astype(int)

    order = np.argsort(obs[:, 0], kind="stable")
    obs = obs[order]
    start = np.searchsorted(obs[:, 0], np.arange(n + 1))
    z = np.full(len(obs), np.nan)
    for f in range(n):
        if recorded[f]:
            s = slice(start[f], start[f + 1])
            z[s] = depth_at(rec, number[f], obs[s, 2:4], width, height)
    norm = np.empty((len(obs), 2))
    fr = obs[:, 0].astype(int)
    norm[:, 0] = (obs[:, 2] - frames[fr, 4]) / frames[fr, 2]
    norm[:, 1] = (obs[:, 3] - frames[fr, 5]) / frames[fr, 3]
    print(f"{n} frames, {recorded.sum()} with depth; {len(obs)} observations, {np.isfinite(z).mean():.1%} with a trusted depth")

    rel = {}
    t = frames[:, 1]
    for gap in gaps_s:
        rows = []
        for i in range(n):
            j = int(np.searchsorted(t, t[i] + gap - 1e-3))
            if j >= n or t[j] - t[i] > gap + 0.1 or not (recorded[i] and recorded[j]):
                continue
            si, sj = slice(start[i], start[i + 1]), slice(start[j], start[j + 1])
            _, ia, ja = np.intersect1d(obs[si, 1], obs[sj, 1], return_indices=True)
            if len(ia) < MIN_POINTS:
                continue
            res = relative_pose(norm[si][ia], z[si][ia], norm[sj][ja], z[sj][ja], float(frames[i, 2]),
                                None if imu is None else gyro_rotation(imu, t[i] + delay, t[j] + delay))
            if res is None:
                continue
            R, tv, used, rms = res
            rows.append([i, j, *Rotation.from_matrix(R).as_rotvec(), *tv, used, rms, len(ia)])
        rel[f"rel_{gap:g}"] = np.array(rows)
        print(f"gap {gap:g} s: {len(rows)} pairs of {n}")
    np.savez(out, obs=obs, z=z, norm=norm, frames=frames, number=number, recorded=recorded, arkit=arkit[k], **rel)


if __name__ == "__main__":
    main()
