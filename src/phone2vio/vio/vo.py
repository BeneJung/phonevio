"""Monocular visual odometry that takes the rotation from the gyro.

First principles. A hand-held phone's orientation over a few seconds is known from the gyro
far better than vision could find it. With the rotation known, what is left is linear:

    a point X seen from position p along the world direction d satisfies  d x (X - p) = 0.

So the translation direction between two views needs 2 points (not 5), a camera position
needs 2 mapped points (not 3), and a point is triangulated by one 3x3 solve. The steps are
those of PTAM (VAMR L10): initialise from two views, localise each frame against the map,
add points at keyframes, refine a window of keyframes by bundle adjustment. The bundle
adjustment also corrects the keyframe orientations, with the gyro as a prior between them.

Rotation without translation is a normal state here, not a failure: the orientation keeps
coming from the gyro, points are kept as directions until the phone moves, and if all
mapped points have left the image the position is held ("coasting") and a new map segment
starts once there is parallax again. The scale of a new segment cannot come from one
camera; it is set from the speed before the gap and marked, and is the accelerometer's job
(stage 3).

Units: positions are in "baseline of the first two keyframes = 1" until a metric scale is
applied.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
from scipy.spatial.transform import Rotation

from .frontend import FrontendResult, GyroRotation, Sequence


@dataclass
class VOConfig:
    init_parallax_deg: float = 1.5  # median rotation-compensated parallax to initialise
    init_min_tracks: int = 40
    tri_parallax_deg: float = 1.0  # per point, before it is triangulated
    reproj_px: float = 2.0
    min_pose_inliers: int = 12
    kf_parallax_deg: float = 2.0
    kf_min_shared: float = 0.6  # share of the last keyframe's tracks still visible
    kf_max_gap: int = 20  # frames
    window: int = 8  # keyframes per bundle adjustment
    rot_sigma_rad: float = 0.002  # gyro prior between keyframes: fixed part
    rot_sigma_rate: float = 0.002  # ... plus this per second
    bundle_adjust: bool = True
    ransac_iters: int = 40
    # Rolling shutter: a point in row v is seen at t_frame + (v / height - 0.5) * readout
    # (axis "+v"; "-v", "+u", "-u" for other sensor orientations). Its ray is turned by the
    # gyro rotation over that time, so that all rays of a frame refer to the frame time.
    readout_s: float = 0.0
    # The gyro bias is not known in advance (about 0.01 rad/s on phones, and it changes with
    # temperature). Vision corrects the orientation of every frame, with the gyro as a prior
    # of this width per second, and the corrections are averaged into a bias estimate.
    refine_rotation: bool = True
    bias_sigma: float = 0.01  # rad/s
    bias_gain: float = 0.02  # share of one frame's correction that enters the estimate
    # Accelerometer inside the bundle adjustment ("tight coupling", VAMR L13). A camera
    # alone drifts in scale; the accelerometer measures how positions change in metres.
    # Once a first scale and gravity are known (inertial.align on the frames so far), the
    # map is put in metres and every keyframe also gets a velocity; between consecutive
    # keyframes the accelerometer predicts the change of position and velocity.
    # On by default since stage 3f: with the switch to metres after 12 s (metric_min_s) it
    # is ahead of aligning afterwards (inertial.align) over five seeds on eight recordings
    # (mean 4.7 against 5.0 cm, worst seed 5.9 against 6.5 cm). The bundle adjustment takes
    # twice as long. With the earlier switch after 6 s it was worse (7.2 cm), because it
    # started from a scale about 5 % too large and held it; see docs/OWN_VIO.md, 3e and 3f.
    inertial: bool = True
    # Located time, over all map segments, before the first attempt. With 6 s of data the
    # scale found is about 5 % too large on most recordings, with 12 s it is not.
    metric_min_s: float = 12.0
    accel_sigma: float = 0.03  # m/s^2: how far the accelerometer prediction is trusted
    vel_prior_sigma: float = 0.03  # m/s, on the oldest keyframe of the window
    accel_bias_step_sigma: float = 0.003  # m/s^2 between two bundle adjustments
    accel_bias_sigma: float = 0.1  # m/s^2: the bias itself stays this close to zero
    gravity_step_sigma: float = 0.02  # m/s^2 (0.1 degrees of tilt)
    # Memory beyond the window (both off: measured over five seeds they did not help, see
    # docs/OWN_VIO.md, stage 3e).
    # inertial_memory: when the oldest keyframe leaves, its accelerometer term and the old
    # prior are reduced to a prior on velocity, bias and gravity at the next keyframe
    # (marginalisation), widened by how much bias and gravity may change in the meantime.
    # It replaces the three fixed step priors above.
    inertial_memory: bool = False
    accel_bias_walk: float = 0.002  # m/s^2 per sqrt(s)
    gravity_walk: float = 0.02  # m/s^2 per sqrt(s): the odometry frame tilts slowly
    # scale_step_sigma: with only the oldest keyframe fixed, the window can rescale about
    # it without changing any image residual; this holds the longest already estimated
    # distance in the window to the given share per bundle adjustment (0: off).
    scale_step_sigma: float = 0.0
    readout_axis: str = "+v"
    seed: int = 0  # of the random sampling (RANSAC); results vary with it, see docs/OWN_VIO.md


@dataclass
class VOResult:
    t: np.ndarray  # (N,) frame times [s] (sequence clock)
    R: list  # world <- camera, per frame (scipy Rotation)
    p: np.ndarray  # (N, 3)
    posed: np.ndarray  # (N,) bool: position estimated from the map
    segment: np.ndarray  # (N,) map segment of each frame (-1 before the first map)
    keyframes: list[int]
    points: np.ndarray  # (M, 3) final map
    point_ids: np.ndarray = field(default_factory=lambda: np.zeros(0, int))  # their tracks
    metric_from: int = -1  # frame at which the accelerometer was switched on (-1: never)
    v: np.ndarray | None = None  # (N, 3) velocity of keyframes [m/s] once metric
    gravity: np.ndarray | None = None  # world frame, last estimate
    accel_bias: np.ndarray | None = None
    log: list[str] = field(default_factory=list)


def _proj(d: np.ndarray) -> np.ndarray:
    """I - d d^T for unit rows d: (n, 3, 3)."""
    return np.eye(3)[None] - d[:, :, None] * d[:, None, :]


def translation_direction(d1: np.ndarray, d2: np.ndarray, thr: float, rng, iters: int = 60):
    """Direction of p2 - p1 from world directions of the same points (rotation known).

    Each point gives t . (d1 x d2) = 0; two points fix the direction (VAMR L09: 2-point
    RANSAC instead of 5 points). Returns (unit t, inlier mask) with the sign that puts the
    points in front of both cameras, or (None, mask) if nothing moved."""
    n = np.cross(d1, d2)
    nn = np.linalg.norm(n, axis=1)
    moving = np.flatnonzero(nn > 0.3 * thr)
    best_t, best = None, np.zeros(len(d1), bool)
    if len(moving) < 8:
        return None, best
    for _ in range(iters):
        a, b = rng.choice(moving, 2, replace=False)
        t = np.cross(n[a], n[b])
        tn = np.linalg.norm(t)
        if tn < 1e-12:
            continue
        t /= tn
        plane = np.cross(t, d1)
        pn = np.linalg.norm(plane, axis=1)
        err = np.abs(np.sum(plane * d2, axis=1)) / np.maximum(pn, 1e-9)
        ok = (err < thr) & (pn > 1e-6)
        if ok.sum() > best.sum():
            best_t, best = t, ok
    if best_t is None or best.sum() < 8:
        return None, best
    # Least squares on the inliers: t is orthogonal to all normals.
    _, _, Vt = np.linalg.svd(n[best] / nn[best, None] * np.minimum(nn[best, None] / thr, 3.0))
    t = Vt[-1]
    # Sign: depths l1 d1 - l2 d2 = t must be positive.
    pos = 0
    for s in (1.0, -1.0):
        A = np.stack([d1[best], -d2[best]], axis=2)  # (n, 3, 2)
        lam = np.einsum("nij,nj->ni", np.linalg.pinv(A), np.tile(s * t, (best.sum(), 1)))
        cnt = int(((lam[:, 0] > 0) & (lam[:, 1] > 0)).sum())
        if cnt > pos:
            pos, sign = cnt, s
    if pos == 0:
        return None, best
    return sign * t, best


def triangulate(d: np.ndarray, p: np.ndarray):
    """Point closest to the rays p_k + l d_k. Returns (X, depths along each ray)."""
    P = _proj(d)
    A = P.sum(0)
    b = np.einsum("nij,nj->i", P, p)
    try:
        X = np.linalg.solve(A, b)
    except np.linalg.LinAlgError:
        return None, None
    return X, np.sum((X[None] - p) * d, axis=1)


def _angle(d: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Angle between unit rows d and rows v [rad]."""
    vn = v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)
    return np.linalg.norm(np.cross(d, vn), axis=1) + (np.sum(d * vn, axis=1) < 0) * np.pi


def locate(d: np.ndarray, X: np.ndarray, thr: float, rng, iters: int, p0: np.ndarray):
    """Camera position from world directions d to known points X (rotation known).

    Linear in p: (I - d d^T)(X - p) = 0. 2-point RANSAC, then robust least squares weighted
    by 1/depth so that the residual is an angle."""
    n = len(d)
    P = _proj(d)
    PX = np.einsum("nij,nj->ni", P, X)
    best = _angle(d, X - p0) < thr
    for _ in range(iters):
        a, b = rng.choice(n, 2, replace=False)
        A = P[a] + P[b]
        if np.linalg.cond(A) > 1e6:
            continue
        p = np.linalg.solve(A, PX[a] + PX[b])
        ok = _angle(d, X - p) < thr
        if ok.sum() > best.sum():
            best = ok
    if best.sum() < 2:
        return None, best
    p = p0
    for _ in range(4):
        w = best / np.maximum(np.sum((X - p) * d, axis=1), 1e-3) ** 2
        A = np.einsum("n,nij->ij", w, P)
        if np.linalg.cond(A) > 1e8:
            return None, best
        p = np.linalg.solve(A, np.einsum("n,ni->i", w, PX))
        best = _angle(d, X - p) < thr
        if best.sum() < 2:
            return None, best
    return p, best


def refine_pose(rays: np.ndarray, X: np.ndarray, R0: Rotation, p0: np.ndarray,
                sigma_rot: float, sigma_ray: float):
    """Orientation and position of one frame from mapped points, started at (R0, p0).

    Minimises the angle between each ray and the direction to its point, with a prior that
    keeps the orientation near R0 (the gyro prediction). Returns (rotation vector w with
    R = R0 exp(w), p)."""

    def res(x):
        u = X - x[3:]
        u /= np.linalg.norm(u, axis=1, keepdims=True)
        d = (R0 * Rotation.from_rotvec(x[:3])).apply(rays)
        return np.r_[np.cross(d, u).ravel() / sigma_ray, x[:3] / sigma_rot]

    sol = least_squares(res, np.r_[np.zeros(3), p0], loss="huber", f_scale=1.5,
                        x_scale="jac", max_nfev=15)
    return sol.x[:3], sol.x[3:]


def refine_two_view(d1: np.ndarray, rays2: np.ndarray, R2: Rotation, t: np.ndarray,
                    sigma_rot: float, sigma_ray: float):
    """Orientation of the second view and translation direction from epipolar geometry,
    started at the gyro orientation R2 and the 2-point direction t (VAMR L08: 5 degrees of
    freedom; here solved locally because the gyro gives the start). Returns (w, unit t)."""
    a = np.cross(t, [1.0, 0, 0] if abs(t[0]) < 0.9 else [0, 1.0, 0])
    a /= np.linalg.norm(a)
    b = np.cross(t, a)

    def direction(x):
        v = t + x[3] * a + x[4] * b
        return v / np.linalg.norm(v)

    def res(x):
        n = np.cross(direction(x), d1)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        d2 = (R2 * Rotation.from_rotvec(x[:3])).apply(rays2)
        return np.r_[np.sum(n * d2, axis=1) / sigma_ray, x[:3] / sigma_rot]

    sol = least_squares(res, np.zeros(5), loss="huber", f_scale=1.5, x_scale="jac",
                        max_nfev=15)
    return sol.x[:3], direction(sol.x)


def advance_inertial_prior(cov: np.ndarray, dt: float, RA: np.ndarray, RB: np.ndarray,
                           accel_sigma: float, bias_walk: float, gravity_walk: float) -> np.ndarray:
    """What is known about (velocity, accelerometer bias, gravity) one keyframe later.

    cov is the 9x9 covariance at keyframe i. The accelerometer between i and j gives two
    equations that are linear in z = (v_i, v_j, bias, gravity), with the positions and
    orientations taken as estimated (RA, RB: how the bias enters, in the world frame):
        p_j - p_i - R_i alpha = v_i dt + g dt^2 / 2 - RA b      (position)
        - R_i beta            = v_i - v_j + g dt - RB b         (velocity)
    Together with the prior on (v_i, b, g) they define a Gaussian on z. Dropping v_i from it
    (marginalising) leaves what is known about (v_j, b, g); bias and gravity are then
    widened by how much they may change over dt."""
    sig_p = 0.5 * accel_sigma * dt**2 + 1e-3
    sig_v = accel_sigma * dt + 5e-3
    I3, O3 = np.eye(3), np.zeros((3, 3))
    Jp = np.hstack([dt * I3, O3, -RA, 0.5 * dt**2 * I3]) / sig_p
    Jv = np.hstack([I3, -I3, -RB, dt * I3]) / sig_v
    Jpr = np.zeros((9, 12))
    Jpr[:3, :3], Jpr[3:, 6:] = I3, np.eye(6)
    info = Jp.T @ Jp + Jv.T @ Jv + Jpr.T @ np.linalg.solve(cov, Jpr)
    out = np.linalg.inv(info)[3:, 3:]
    out[3:6, 3:6] += bias_walk**2 * dt * I3
    out[6:, 6:] += gravity_walk**2 * dt * I3
    return 0.5 * (out + out.T)


class VisualOdometry:
    def __init__(self, seq: Sequence, tracks: FrontendResult, cfg: VOConfig | None = None):
        self.seq, self.cfg = seq, cfg or VOConfig()
        self.f_px = float(np.sqrt(seq.K[0, 0] * seq.K[1, 1]))
        Kinv = np.linalg.inv(seq.K)
        n = len(seq.images)
        ids = [[] for _ in range(n)]
        xy = [[] for _ in range(n)]
        for i, obs in tracks.tracks.items():
            for k, x, y in obs:
                ids[k].append(i)
                xy[k].append((x, y))
        self.ids = [np.array(v, int) for v in ids]
        self.gyro = GyroRotation(seq.imu_t, seq.gyro_cam)
        self.Rg = self.gyro.at(seq.t)  # gyro orientation at every frame
        ro, ax = self.cfg.readout_s, self.cfg.readout_axis
        sign = -1.0 if ax.startswith("-") else 1.0
        self.rays = []
        for k, v in enumerate(xy):
            a = np.array(v, float).reshape(-1, 2)
            h = np.c_[a, np.ones(len(a))] @ Kinv.T
            h /= np.linalg.norm(h, axis=1, keepdims=True)
            if ro != 0.0 and len(a):
                frac = a[:, 1] / seq.size[1] if ax.endswith("v") else a[:, 0] / seq.size[0]
                t_row = seq.t[k] + sign * (frac - 0.5) * ro
                h = (self.Rg[k].inv() * self.gyro.at(t_row)).apply(h)
            self.rays.append(h)
        self.index = [dict(zip(i.tolist(), range(len(i)))) for i in self.ids]
        # Accelerometer integrals in the gyro's own frame, sampled at the frame times; from
        # them the motion between any two frames follows without touching the IMU again.
        self.has_accel = seq.accel_cam is not None and self.cfg.inertial
        if self.has_accel:
            g = self.gyro
            keep = np.r_[True, np.diff(seq.imu_t) > 0]
            Rg = g.R
            a = Rg.apply(seq.accel_cam[keep])
            V = cumulative_trapezoid(a, g.t, axis=0, initial=0)
            W = cumulative_trapezoid(V, g.t, axis=0, initial=0)
            VB = cumulative_trapezoid(Rg.as_matrix(), g.t, axis=0, initial=0)
            WB = cumulative_trapezoid(VB, g.t, axis=0, initial=0)

            def at(arr):
                flat = arr.reshape(len(arr), -1)
                out = np.stack([np.interp(seq.t, g.t, flat[:, c]) for c in range(flat.shape[1])], 1)
                return out.reshape((len(seq.t),) + arr.shape[1:])

            self.iV, self.iW, self.iVB, self.iWB = at(V), at(W), at(VB), at(WB)
            self.Rg_m = self.Rg.as_matrix()
        self.n = n
        self.rng = np.random.default_rng(self.cfg.seed)

    # -- helpers ---------------------------------------------------------------------
    def _dirs(self, k: int, ids: np.ndarray) -> np.ndarray:
        idx = [self.index[k][i] for i in ids.tolist()]
        return self.R[k].apply(self.rays[k][idx])

    def _common(self, a: int, b: int) -> np.ndarray:
        return np.intersect1d(self.ids[a], self.ids[b], assume_unique=True)

    def _pre(self, i: int, j: int):
        """Accelerometer between frames i and j, in the camera frame of i: time, position
        and velocity change (alpha, beta) and how the bias enters them (A, B):
            p_j = p_i + v_i dt + g dt^2 / 2 + R_i (alpha - A b)
            v_j = v_i + g dt + R_i (beta - B b)"""
        dt = self.seq.t[j] - self.seq.t[i]
        Ri = self.Rg_m[i].T
        alpha = Ri @ (self.iW[j] - self.iW[i] - self.iV[i] * dt)
        beta = Ri @ (self.iV[j] - self.iV[i])
        A = Ri @ (self.iWB[j] - self.iWB[i] - self.iVB[i] * dt)
        B = Ri @ (self.iVB[j] - self.iVB[i])
        return dt, alpha, beta, A, B

    def _carry(self, i: int, j: int):
        """Position and velocity of frame j predicted from frame i by the accelerometer."""
        dt, alpha, beta, A, B = self._pre(i, j)
        p = self.p[i] + self.v[i] * dt + 0.5 * self.g * dt**2 + self.R[i].apply(alpha - A @ self.ba)
        v = self.v[i] + self.g * dt + self.R[i].apply(beta - B @ self.ba)
        return p, v

    def _go_metric(self, k: int) -> bool:
        """Put the map in metres: scale, gravity and accelerometer bias from the frames so
        far (inertial.align), velocities from the scaled positions."""
        from .inertial import align  # here: inertial.py imports this module

        part = VOResult(t=self.seq.t[:k + 1], R=self.R[:k + 1], p=self.p[:k + 1],
                        posed=self.posed[:k + 1], segment=self.segment[:k + 1],
                        keyframes=[], points=np.zeros((0, 3)))
        try:
            ir = align(self.seq, part)
        except ValueError:
            return False
        seg = self.segment[k]
        recent = np.flatnonzero(self.posed[:k + 1] & (self.segment[:k + 1] == seg)
                                & (self.seq.t[:k + 1] > self.seq.t[k] - 1.0))
        s = float(np.nanmedian(ir.scale[recent])) if len(recent) else np.nan
        if not (np.isfinite(s) and s > 0 and ir.stencils[seg] >= 40
                and 9.3 < ir.gravity_free_norm < 10.3):
            return False
        # Frames of the bundle adjustment window keep their shape (one scale); older frames
        # take the aligned trajectory, joined at the oldest keyframe of the window.
        j0 = self.kfs[-self.cfg.window:][0]
        old0, new0 = self.p[j0].copy(), ir.p[j0].copy()
        self.p[j0:] = new0 + s * (self.p[j0:] - old0)
        self.p[:j0] = ir.p[:j0]
        self.X = {i: new0 + s * (X - old0) for i, X in self.X.items()}
        self.g = ir.gravity[k].copy()
        self.ba = np.clip(ir.accel_bias, -self.cfg.accel_bias_sigma, self.cfg.accel_bias_sigma)
        t = self.seq.t
        for j in range(k + 1):
            a, b = max(0, j - 3), min(k, j + 3)
            self.v[j] = (self.p[b] - self.p[a]) / max(t[b] - t[a], 1e-3)
        self.metric, self.metric_from = True, k
        self.log.append(f"frame {k} ({t[k]:.2f} s): accelerometer switched on, "
                        f"{s:.4f} m per unit, accelerometer bias {np.round(self.ba, 2)}")
        return True

    def _advance_prior(self, i: int, j: int, cov: np.ndarray) -> np.ndarray:
        """Covariance of (velocity at j, bias, gravity) from that at keyframe i and the
        accelerometer between i and j, with the orientations as estimated."""
        cfg = self.cfg
        dt, _, _, A, B = self._pre(i, j)
        Ri = self.R[i].as_matrix()
        return advance_inertial_prior(cov, dt, Ri @ A, Ri @ B, cfg.accel_sigma,
                                      cfg.accel_bias_walk, cfg.gravity_walk)

    def _prior_for(self, k0: int) -> tuple[np.ndarray, np.ndarray]:
        """Prior on (velocity, bias, gravity) at keyframe k0: the stored one, moved along
        the keyframes that have left the window since."""
        cfg = self.cfg
        if self.prior is None:
            cov = np.diag(np.r_[np.full(3, 0.1**2), np.full(3, cfg.accel_bias_sigma**2),
                                np.full(3, 0.2**2)])
            self.prior = (k0, np.r_[self.v[k0], self.ba, self.g], cov)
        j, mean, cov = self.prior
        chain = [q for q in self.kfs if j <= q <= k0]
        if not chain or chain[0] != j or chain[-1] != k0:
            chain = [k0]  # the stored keyframe is not on the way: keep the widths only
        for a, b in zip(chain[:-1], chain[1:]):
            if self.seq.t[b] - self.seq.t[a] > 1.0 or not (self.posed[a] and self.posed[b]):
                # Across a stretch without a map the positions came from the accelerometer
                # themselves and say nothing new about the velocity.
                cov = cov.copy()
                cov[:3] = cov[:, :3] = 0.0
                cov[:3, :3] = 0.5**2 * np.eye(3)
                continue
            cov = self._advance_prior(a, b, cov)
        if k0 <= self.vel_unsure_until:
            cov = cov.copy()
            cov[:3, :3] += 0.5**2 * np.eye(3)
        mean = np.r_[self.v[k0], self.ba, self.g]
        self.prior = (k0, mean, cov)
        return mean, cov

    def _propagate(self, a: int, b: int) -> None:
        """Orientation of frame b from frame a with the gyro."""
        self.R[b] = self.R[a] * self._gyro_rel(a, b)

    def _gyro_rel(self, a: int, b: int) -> Rotation:
        """Rotation from frame a to b measured by the gyro, less the estimated bias."""
        dt = self.seq.t[b] - self.seq.t[a]
        return self.Rg[a].inv() * self.Rg[b] * Rotation.from_rotvec(-self.bias * dt)

    # -- main loop -------------------------------------------------------------------
    def run(self) -> VOResult:
        cfg, n = self.cfg, self.n
        thr = cfg.reproj_px / self.f_px
        self.R = [Rotation.identity() for _ in range(n)]
        self.bias = np.zeros(3)  # gyro bias still left in the data, camera frame [rad/s]
        for k in range(1, n):
            self._propagate(k - 1, k)
        self.p = np.zeros((n, 3))
        self.posed = np.zeros(n, bool)
        self.segment = np.full(n, -1)
        self.X: dict[int, np.ndarray] = {}
        self.kfs: list[int] = []
        self.log: list[str] = []
        self.metric, self.metric_from = False, -1
        self.v = np.zeros((n, 3))
        self.g, self.ba = np.zeros(3), np.zeros(3)
        self.vel_unsure_until = -1
        self.prior = None  # (keyframe, mean (9,), covariance (9, 9)) of velocity, bias, gravity
        last_try = 0
        located_s = 0.0  # time with a position from the map, all segments together
        seg = -1
        anchor = 0  # frame a new map would start from
        mapped = False
        speed = 0.0
        for k in range(1, n):
            if mapped:
                self._propagate(k - 1, k)
                ok = self._localise(k, thr)
                if ok:
                    self.posed[k], self.segment[k] = True, seg
                    located_s += self.seq.t[k] - self.seq.t[k - 1]
                    self._grow(k, thr)
                    if self._is_keyframe(k):
                        self._add_keyframe(k, thr)
                    if (self.has_accel and not self.metric and k - last_try >= 30
                            and located_s >= cfg.metric_min_s):
                        last_try = k
                        self._go_metric(k)
                    continue
                # Lost the map: keep the orientation from the gyro; the position is held,
                # or carried by the accelerometer from the last keyframe once in metres.
                self.p[k] = self.p[k - 1]
                if self.metric:
                    self.p[k], self.v[k] = self._carry(self.kfs[-1], k)
                recent = [j for j in range(max(0, k - 30), k) if self.posed[j]]
                if len(recent) >= 2:
                    dt = self.seq.t[recent[-1]] - self.seq.t[recent[0]]
                    path = np.linalg.norm(np.diff(self.p[recent], axis=0), axis=1).sum()
                    speed = path / dt if dt > 0 else speed
                self.log.append(f"frame {k} ({self.seq.t[k]:.2f} s): map lost, coasting")
                mapped, anchor = False, k
                continue
            self._propagate(k - 1, k)
            self.p[k] = self.p[k - 1]
            if self.metric:
                self.p[k], self.v[k] = self._carry(self.kfs[-1], k)
            # The anchor must still share enough tracks with the current frame.
            while anchor < k - 1 and len(self._common(anchor, k)) < cfg.init_min_tracks:
                anchor += 1
            base = 1.0 if seg < 0 else max(speed * (self.seq.t[k] - self.seq.t[anchor]), 1e-3)
            if self.metric:  # the accelerometer knows how far the phone moved meanwhile
                base = max(float(np.linalg.norm(self.p[k] - self.p[anchor])), 1e-3)
            if self._initialise(anchor, k, thr, base):
                if self.metric:
                    self.vel_unsure_until = k
                seg += 1
                mapped = True
                located_s += self.seq.t[k] - self.seq.t[anchor]
                self.segment[anchor:k + 1] = seg
                self.log.append(f"frame {k} ({self.seq.t[k]:.2f} s): map segment {seg} started "
                                f"from frame {anchor} with {len(self.X_seg)} points")
        pts = np.array(list(self.X.values())).reshape(-1, 3)
        return VOResult(t=self.seq.t[:n].copy(), R=self.R, p=self.p, posed=self.posed,
                        segment=self.segment, keyframes=self.kfs, points=pts, log=self.log,
                        point_ids=np.array(list(self.X.keys()), int),
                        metric_from=self.metric_from, v=self.v,
                        gravity=self.g if self.metric else None,
                        accel_bias=self.ba if self.metric else None)

    def _initialise(self, a: int, b: int, thr: float, baseline: float) -> bool:
        cfg = self.cfg
        ids = self._common(a, b)
        if len(ids) < cfg.init_min_tracks:
            return False
        d1, d2 = self._dirs(a, ids), self._dirs(b, ids)
        par = np.degrees(np.arcsin(np.clip(np.linalg.norm(np.cross(d1, d2), axis=1), 0, 1)))
        if np.median(par) < cfg.init_parallax_deg:
            return False
        t, inl = translation_direction(d1, d2, thr, self.rng)
        if t is None or inl.sum() < cfg.init_min_tracks * 0.6:
            return False
        if cfg.refine_rotation:
            dt = self.seq.t[b] - self.seq.t[a]
            idx = [self.index[b][i] for i in ids[inl].tolist()]
            w, t2 = refine_two_view(d1[inl], self.rays[b][idx], self.R[b], t,
                                    cfg.bias_sigma * dt + 1e-4, 1.0 / self.f_px)
            R_new = self.R[b] * Rotation.from_rotvec(w)
            d2_new = R_new.apply(self.rays[b][[self.index[b][i] for i in ids.tolist()]])
            plane = np.cross(t2, d1)
            err = np.abs(np.sum(plane * d2_new, axis=1)) / np.maximum(
                np.linalg.norm(plane, axis=1), 1e-9)
            if (err < thr).sum() >= inl.sum():
                self.R[b], d2, t, inl = R_new, d2_new, t2, err < thr
                self.bias -= 0.5 * w / dt
                self.log.append(f"frame {b}: orientation corrected by "
                                f"{np.degrees(np.linalg.norm(w)):.2f} deg over {dt:.2f} s")
        pa = self.p[a].copy()
        pb = pa + baseline * t
        new = {}
        for i, da, db, ok in zip(ids.tolist(), d1, d2, inl):
            if not ok:
                continue
            X, depth = triangulate(np.stack([da, db]), np.stack([pa, pb]))
            if X is None or depth.min() <= 0:
                continue
            if max(_angle(da[None], (X - pa)[None])[0], _angle(db[None], (X - pb)[None])[0]) < thr:
                new[i] = X
        if len(new) < cfg.init_min_tracks * 0.5:
            return False
        self.X_seg = new
        self.X.update(new)
        self.p[b] = pb
        self.posed[a] = self.posed[b] = True
        self.kfs += [a, b] if not self.kfs or self.kfs[-1] != a else [b]
        # Frames in between: locate against the new points, and map further tracks from
        # them (tracks that started after frame a or ended before frame b).
        self.first = {i: a for i in self.ids[a].tolist()}
        for j in range(a + 1, b):
            self._propagate(j - 1, j)
            self.posed[j] = self._localise(j, thr)
            if self.posed[j]:
                self._grow(j, thr)
            else:
                self.p[j] = self.p[j - 1]
        self._grow(b, thr)
        return True

    def _localise(self, k: int, thr: float) -> bool:
        ids = np.array([i for i in self.ids[k].tolist() if i in self.X], int)
        if len(ids) < self.cfg.min_pose_inliers:
            return False
        d = self._dirs(k, ids)
        X = np.array([self.X[i] for i in ids.tolist()])
        p, inl = locate(d, X, thr, self.rng, self.cfg.ransac_iters, self.p[k - 1])
        if p is None or inl.sum() < self.cfg.min_pose_inliers:
            return False
        if self.cfg.refine_rotation:
            dt = max(self.seq.t[k] - self.seq.t[k - 1], 1e-3)
            idx = [self.index[k][i] for i in ids[inl].tolist()]
            w, p = refine_pose(self.rays[k][idx], X[inl], self.R[k], p,
                               self.cfg.bias_sigma * dt + 1e-4, 1.0 / self.f_px)
            self.R[k] = self.R[k] * Rotation.from_rotvec(w)
            self.bias -= self.cfg.bias_gain * w / dt
        self.p[k] = p
        return True

    def _is_keyframe(self, k: int) -> bool:
        cfg, last = self.cfg, self.kfs[-1]
        if k - last >= cfg.kf_max_gap:
            return True
        ids = np.array([i for i in self._common(last, k).tolist() if i in self.X], int)
        if len(ids) < cfg.kf_min_shared * max(1, sum(i in self.X for i in self.ids[last].tolist())):
            return True
        X = np.array([self.X[i] for i in ids.tolist()])
        a, b = X - self.p[last], X - self.p[k]
        a /= np.linalg.norm(a, axis=1, keepdims=True)
        par = np.degrees(_angle(a, b))
        return bool(np.median(par) > cfg.kf_parallax_deg)

    def _grow(self, k: int, thr: float) -> None:
        """Triangulate tracks that have no 3D point yet, at every located frame.

        A track is mapped as soon as its ray from an earlier located frame and its ray from
        this frame open a large enough angle. Waiting for keyframes instead starves the map
        when the phone turns: tracks then cross the image in fewer frames than lie between
        two keyframes. The earlier frame is the most recent one with enough angle (the
        first sighting or a keyframe since): KLT tracks and poses both drift, so an old
        reference that once failed would otherwise block the track for good."""
        cfg = self.cfg
        ids = [i for i in self.ids[k].tolist() if i not in self.X]
        old = [i for i in ids if i in self.first]
        for i in ids:
            self.first.setdefault(i, k)
        if not old:
            return
        old = np.array(old, int)
        f = np.array([self.first[i] for i in old.tolist()])
        dk = self._dirs(k, old)
        df = np.stack([self.R[j].apply(self.rays[j][self.index[j][i]])
                       for i, j in zip(old.tolist(), f.tolist())])
        par = np.degrees(np.linalg.norm(np.cross(df, dk), axis=1))
        recent = [j for j in self.kfs[-cfg.window:] if self.posed[j] and j < k][::-1]
        for c in np.flatnonzero(par >= cfg.tri_parallax_deg):
            i = int(old[c])
            for j in [q for q in recent if q > f[c] and i in self.index[q]] + [int(f[c])]:
                dj = self.R[j].apply(self.rays[j][self.index[j][i]])
                if np.degrees(np.linalg.norm(np.cross(dj, dk[c]))) < cfg.tri_parallax_deg:
                    continue
                frames, d = [j], [dj]
                m = (j + k) // 2  # a third ray in between, if the track was seen there
                if j < m < k and self.posed[m] and i in self.index[m]:
                    frames.append(m)
                    d.append(self.R[m].apply(self.rays[m][self.index[m][i]]))
                frames.append(k)
                d.append(dk[c])
                d, pk = np.stack(d), self.p[frames]
                X, depth = triangulate(d, pk)
                if X is None or depth.min() <= 0:
                    continue
                if _angle(d, X[None] - pk).max() < thr:
                    self.X[i] = X
                    break

    def _add_keyframe(self, k: int, thr: float) -> None:
        cfg = self.cfg
        if self.metric:
            self.v[k] = self._carry(self.kfs[-1], k)[1]
        self.kfs.append(k)
        if cfg.bundle_adjust and len(self.kfs) >= 3:
            self._bundle_adjust(self.kfs[-cfg.window:])

    # -- bundle adjustment -------------------------------------------------------------
    def _bundle_adjust(self, kfs: list[int]) -> None:
        """Refine the keyframes in the window and the points they see.

        Vision only: positions and orientations; the two oldest keyframes stay fixed (they
        set position and scale) and the gyro constrains the relative orientation of
        consecutive keyframes.
        In metres: only the oldest keyframe stays fixed. Every keyframe has a velocity, and
        the accelerometer predicts position and velocity of each keyframe from the one
        before; gravity and accelerometer bias are estimated along, starting from their
        last values. The scale is then held by the accelerometer, not by the map."""
        cfg = self.cfg
        inertial = self.metric
        nfix = 1 if inertial else 2
        nk = len(kfs)
        free = kfs[nfix:]
        if not free:
            return
        obs = []  # (keyframe position in kfs, point id, ray index)
        count: dict[int, int] = {}
        for a, j in enumerate(kfs):
            for i in self.ids[j].tolist():
                if i in self.X:
                    obs.append((a, i, self.index[j][i]))
                    count[i] = count.get(i, 0) + 1
        pid = sorted(i for i, c in count.items() if c >= 2)
        if len(pid) < 10:
            return
        col = {i: c for c, i in enumerate(pid)}
        obs = [(a, col[i], r) for a, i, r in obs if i in col]
        oa = np.array([o[0] for o in obs])
        oc = np.array([o[1] for o in obs])
        rays = np.stack([self.rays[kfs[a]][r] for a, _, r in obs])
        uv = rays[:, :2] / rays[:, 2:3]
        nf, npts = len(free), len(pid)
        R0 = Rotation.concatenate([self.R[j] for j in kfs])
        p0 = self.p[kfs].copy()
        X0 = np.array([self.X[i] for i in pid])
        rel_gyro = [self._gyro_rel(kfs[a], kfs[a + 1]) for a in range(nk - 1)]
        dts = np.diff(self.seq.t[kfs])
        sig = cfg.rot_sigma_rad + cfg.rot_sigma_rate * dts
        ox = 6 * nf  # points
        ov = ox + 3 * npts  # velocities, then accelerometer bias, then gravity
        nvar = ov + (3 * nk + 6 if inertial else 0)
        if inertial:
            pre = [self._pre(kfs[a], kfs[a + 1]) for a in range(nk - 1)]
            v0, ba0, g0 = self.v[kfs].copy(), self.ba.copy(), self.g.copy()
            sig_p = 0.5 * cfg.accel_sigma * dts**2 + 1e-3
            sig_v = cfg.accel_sigma * dts + 5e-3
            # After a stretch without a map the carried velocity is only a guess.
            vel_sigma = 0.5 if kfs[0] <= self.vel_unsure_until else cfg.vel_prior_sigma
            memory = cfg.inertial_memory
            if memory:
                pr_mean, pr_cov = self._prior_for(kfs[0])
                # Whitening: residual = W (y - mean) with W^T W = inverse covariance.
                pr_W = np.linalg.cholesky(np.linalg.inv(pr_cov)).T
            # Scale: the largest distance from the fixed keyframe among the keyframes that
            # were already estimated the last time should keep its length.
            sc_ref = -1
            if cfg.scale_step_sigma > 0 and nk >= 4:
                dist = np.linalg.norm(p0[1:nk - 1] - p0[0], axis=1)
                if dist.max() > 1e-3:
                    sc_ref, sc_len = 1 + int(np.argmax(dist)), float(dist.max())

        def unpack(x):
            p = p0.copy()
            p[nfix:] = x[:3 * nf].reshape(nf, 3)
            rot = np.zeros((nk, 3))
            rot[nfix:] = x[3 * nf:6 * nf].reshape(nf, 3)
            R = R0 * Rotation.from_rotvec(rot)
            return p, R, x[ox:ov].reshape(npts, 3)

        def unpack_inertial(x):
            g = x[ov + 3 * nk + 3:]
            return x[ov:ov + 3 * nk].reshape(nk, 3), x[ov + 3 * nk:ov + 3 * nk + 3], \
                g / np.linalg.norm(g) * 9.81

        def residuals(x):
            p, R, X = unpack(x)
            pc = R[oa].inv().apply(X[oc] - p[oa])
            z = np.where(np.abs(pc[:, 2]) < 1e-6, 1e-6, pc[:, 2])
            r = (pc[:, :2] / z[:, None] - uv) * self.f_px
            r[pc[:, 2] <= 0] = 50.0
            r = r.ravel()
            if inertial:
                # Huber on the image residuals only, by hand: scipy's loss would also apply
                # to the accelerometer terms, which could then be ignored as outliers (a
                # wrong velocity survived that way).
                big = np.abs(r) > 1.0
                r[big] = np.sign(r[big]) * np.sqrt(2.0 * np.abs(r[big]) - 1.0)
            out = [r]
            for a in range(nk - 1):
                err = (rel_gyro[a].inv() * (R[a].inv() * R[a + 1])).as_rotvec()
                out.append(err / sig[a])
            if inertial:
                v, ba, g = unpack_inertial(x)
                Rm = R.as_matrix()
                for a in range(nk - 1):
                    dt, alpha, beta, A, B = pre[a]
                    rp = p[a + 1] - p[a] - v[a] * dt - 0.5 * g * dt**2 - Rm[a] @ (alpha - A @ ba)
                    rv = v[a + 1] - v[a] - g * dt - Rm[a] @ (beta - B @ ba)
                    out += [rp / sig_p[a], rv / sig_v[a]]
                graw = x[ov + 3 * nk + 3:]
                if memory:
                    out += [pr_W @ (np.r_[v[0], ba, graw] - pr_mean), ba / cfg.accel_bias_sigma]
                else:
                    out += [(v[0] - v0[0]) / vel_sigma,
                            (ba - ba0) / cfg.accel_bias_step_sigma, ba / cfg.accel_bias_sigma,
                            (graw - g0) / cfg.gravity_step_sigma]
                if sc_ref > 0:
                    out.append([(np.linalg.norm(p[sc_ref] - p[0]) / sc_len - 1.0)
                                / cfg.scale_step_sigma])
            return np.concatenate(out)

        m = 2 * len(obs) + 3 * (nk - 1) + (6 * (nk - 1) + 12 if inertial else 0)
        if inertial and sc_ref > 0:
            m += 1
        S = lil_matrix((m, nvar), dtype=int)

        def pcols(a):
            return slice(3 * (a - nfix), 3 * (a - nfix) + 3)

        def rcols(a):
            return slice(3 * nf + 3 * (a - nfix), 3 * nf + 3 * (a - nfix) + 3)

        for o, (a, c, _) in enumerate(obs):
            for rr in (2 * o, 2 * o + 1):
                if a >= nfix:
                    S[rr, pcols(a)] = 1
                    S[rr, rcols(a)] = 1
                S[rr, ox + 3 * c:ox + 3 * c + 3] = 1
        row = 2 * len(obs)
        for a in range(nk - 1):
            for b in (a, a + 1):
                if b >= nfix:
                    S[row:row + 3, rcols(b)] = 1
            row += 3
        if inertial:
            og = ov + 3 * nk
            for a in range(nk - 1):
                for b in (a, a + 1):
                    if b >= nfix:
                        S[row:row + 3, pcols(b)] = 1
                    S[row:row + 6, ov + 3 * b:ov + 3 * b + 3] = 1
                if a >= nfix:
                    S[row:row + 6, rcols(a)] = 1
                S[row:row + 6, og:og + 6] = 1
                row += 6
            if memory:  # 9 rows on (v_0, bias, gravity) jointly, then 3 on the bias
                S[row:row + 9, ov:ov + 3] = 1
                S[row:row + 9, og:og + 6] = 1
                S[row + 9:row + 12, og:og + 3] = 1
            else:
                S[row:row + 3, ov:ov + 3] = 1
                S[row + 3:row + 6, og:og + 3] = 1
                S[row + 6:row + 9, og:og + 3] = 1
                S[row + 9:row + 12, og + 3:og + 6] = 1
            if sc_ref > 0:
                if sc_ref >= nfix:
                    S[row + 12, pcols(sc_ref)] = 1
        x0 = np.r_[p0[nfix:].ravel(), np.zeros(3 * nf), X0.ravel()]
        if inertial:
            x0 = np.r_[x0, v0.ravel(), ba0, g0]
        sol = least_squares(residuals, x0, jac_sparsity=S, method="trf", x_scale="jac",
                            loss="linear" if inertial else "huber", f_scale=1.0, max_nfev=12)
        p, R, X = unpack(sol.x)
        last = kfs[-1]
        for a, j in enumerate(kfs):
            if a >= nfix:
                self.p[j], self.R[j] = p[a], R[a]
        if inertial:
            v, self.ba, self.g = unpack_inertial(sol.x)
            self.v[kfs] = v
        # Points: keep those that still project well and lie in front.
        pc = R[oa].inv().apply(X[oc] - p[oa])
        err = np.linalg.norm(pc[:, :2] / np.maximum(pc[:, 2:3], 1e-6) - uv, axis=1) * self.f_px
        bad = np.zeros(npts, bool)
        np.logical_or.at(bad, oc, (err > 2 * cfg.reproj_px) | (pc[:, 2] <= 0))
        for c, i in enumerate(pid):
            if bad[c]:
                self.X.pop(i, None)
            else:
                self.X[i] = X[c]
        # Later frames take their orientation from the corrected last keyframe.
        for j in range(last + 1, self.n):
            self._propagate(j - 1, j)
