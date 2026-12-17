"""Target-free camera-IMU calibration from a normal hand-held recording.

Uses only what every recording already contains: the gyroscope and the image motion.

1. Visual rotation: KLT tracks between frames about 66 ms apart. Over so short a time the
   camera mostly rotates, and the essential matrix is degenerate for pure rotation (VAMR
   L08: use a 2-point rotation-only model then). So both models are fitted with RANSAC: a
   rotation-only model on bearing vectors (2-point, about 16 iterations instead of 145 for
   the 5-point essential matrix, VAMR L09) and the essential matrix. The rotation model is
   kept unless the essential matrix explains clearly more tracks (real parallax), similar in
   spirit to ORB-SLAM's homography/fundamental model selection. Gives the camera's angular
   velocity in the camera frame.
2. Time offset td: the *magnitude* of angular velocity does not depend on the unknown
   camera-IMU rotation, so cross-correlating |w_cam| with |w_gyro| gives a coarse offset.
3. Rotation R_imu_cam and gyro bias: orthogonal Procrustes (Kabsch) between the two angular
   velocity sequences; then td is refined on the full 3-D residual. Steps 2-3 alternate.
4. Rolling-shutter readout time: every tracked feature is observed at its own row time.
   With R and the gyro known, a rotation-only prediction of each feature's motion is fitted
   over (td of first row, readout time).

Convention (same as Kalibr): t_imu = t_cam + td.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np
from scipy.optimize import least_squares, minimize_scalar
from scipy.spatial.transform import Rotation

from ..camera import Pinhole, nearest_axis_aligned
from ..recording import Recording
from ..video import iter_frames

# The rotation-only model is used if it has at least this share of the essential matrix's
# RANSAC inliers.
ROTATION_MODEL_INLIER_RATIO = 0.85
# Above this ratio of second-best to best correlation peak the time offset is ambiguous.
PEAK_RATIO_MAX = 0.9


@dataclass
class VisualMotion:
    t0_ns: int  # time origin for all second-valued times below
    t_a: np.ndarray  # (P,) stamp of the first frame of each pair [s]
    t_b: np.ndarray  # (P,) stamp of the second frame [s]
    omega_cam: np.ndarray  # (P, 3) mean angular velocity over the pair, camera frame
    n_inliers: np.ndarray  # (P,)
    # Feature observations for the rolling-shutter fit: pair index, bearings and row fractions.
    obs_pair: np.ndarray = field(default_factory=lambda: np.zeros(0, int))
    obs_f1: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    obs_f2: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    obs_row1: np.ndarray = field(default_factory=lambda: np.zeros(0))  # v / height in [0, 1]
    obs_row2: np.ndarray = field(default_factory=lambda: np.zeros(0))
    obs_col1: np.ndarray = field(default_factory=lambda: np.zeros(0))  # u / width
    obs_col2: np.ndarray = field(default_factory=lambda: np.zeros(0))
    n_pairs_tried: int = 0
    n_rotation_model: int = 0  # pairs where the rotation-only model was selected
    # Statistics for every pair that was tried (also failed ones), for the image-motion checks:
    st_t: np.ndarray = field(default_factory=lambda: np.zeros(0))  # pair start [s]
    st_detected: np.ndarray = field(default_factory=lambda: np.zeros(0))
    st_tracked: np.ndarray = field(default_factory=lambda: np.zeros(0))  # survived KLT both ways
    st_inliers: np.ndarray = field(default_factory=lambda: np.zeros(0))  # of the selected model
    # Median image motion left after removing the best rotation, over all tracked points [px at
    # the working resolution]: the translational flow (parallax) that monocular init needs.
    st_parallax_px: np.ndarray = field(default_factory=lambda: np.zeros(0))
    focal_px: float = 0.0  # focal length at the working resolution
    pair_rot: np.ndarray = field(default_factory=lambda: np.zeros(0, bool))  # (P,) model used
    pair_parallax_px: np.ndarray = field(default_factory=lambda: np.zeros(0))  # (P,)
    work_K: np.ndarray = field(default_factory=lambda: np.eye(3))  # intrinsics, working size
    work_size: tuple[int, int] = (0, 0)  # (width, height) of the working images


@dataclass
class SelfCalibResult:
    td_s: float  # t_imu = t_cam_stamp + td, for the image centre row
    td_std_s: float
    td_halves_s: tuple[float, float]  # td from first / second half of the data
    R_imu_cam: np.ndarray
    R_imu_cam_snapped: np.ndarray
    snap_angle_deg: float
    gyro_bias: np.ndarray
    residual_rms: float  # rad/s
    correlation: float  # of |w| at the coarse optimum
    n_pairs: int
    axis_excitation: np.ndarray  # sqrt eigenvalues of visual angular velocity covariance
    readout_s: float | None = None
    td_first_row_s: float | None = None
    readout_cost_gain: float | None = None  # relative cost reduction vs. global shutter model
    readout_axis: str | None = None  # image direction the shutter sweeps: +v, -v, +u, -u
    readout_observable: bool = False
    messages: list[str] = field(default_factory=list)
    distortion: object | None = None  # DistortionEstimate, filled in by the caller
    peak_ratio: float = 0.0  # second-best correlation peak / best; near 1 means ambiguous


def extract_visual_motion(
    rec: Recording, cam: Pinhole, max_seconds: float = 60.0, skip_seconds: float = 0.0,
    work_height: int = 480, max_obs_per_pair: int = 40, pair_dt: float = 0.066,
    progress=None, use_rotation_model: bool = True,
) -> VisualMotion:
    """Track features through the video and estimate frame-to-frame rotation."""
    s = min(1.0, work_height / min(cam.width, cam.height))
    c = cam.scaled(s)
    K, Kinv = c.K, np.linalg.inv(c.K)
    t = (rec.frame_t_ns - rec.frame_t_ns[0]) * 1e-9
    start = int(np.searchsorted(t, skip_seconds))
    stop = int(np.searchsorted(t, skip_seconds + max_seconds))
    stop = min(stop, rec.n_frames)
    # Rotation between frames 1/60 s apart is smaller than its estimation noise; pair frames
    # about pair_dt apart instead.
    stride = max(1, int(round(pair_dt / float(np.median(np.diff(t))))))

    lk = dict(winSize=(21, 21), maxLevel=3,
              criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
    rng = np.random.default_rng(0)
    prev_img, prev_idx = None, None
    ta, tb, om, ninl, prot, ppar = [], [], [], [], [], []
    o_pair, o_f1, o_f2, o_r1, o_r2, o_c1, o_c2 = [], [], [], [], [], [], []
    st_t, st_det, st_trk, st_inl, st_par = [], [], [], [], []
    tried, n_rot_model = 0, 0
    f_px = float(np.sqrt(c.fx * c.fy))

    def bearing(p: np.ndarray) -> np.ndarray:
        h = np.c_[p, np.ones(len(p))] @ Kinv.T
        return h / np.linalg.norm(h, axis=1, keepdims=True)

    for idx, img in iter_frames(rec.video, stride=stride, start=start, stop=stop):
        if s < 1.0:
            img = cv2.resize(img, (c.width, c.height), interpolation=cv2.INTER_AREA)
        if progress is not None:
            progress(idx - start, stop - start)
        if prev_img is not None:
            tried += 1
            dt = t[idx] - t[prev_idx]
            p1 = cv2.goodFeaturesToTrack(prev_img, 400, 0.01, 12)
            n_det, n_trk, n_sel, par = (0 if p1 is None else len(p1)), 0, 0, np.nan
            if p1 is not None and len(p1) >= 30 and 0 < dt < 0.25:
                p2, st, _ = cv2.calcOpticalFlowPyrLK(prev_img, img, p1, None, **lk)
                back, st2, _ = cv2.calcOpticalFlowPyrLK(img, prev_img, p2, None, **lk)
                good = (st.ravel() == 1) & (st2.ravel() == 1) & (
                    np.linalg.norm((back - p1).reshape(-1, 2), axis=1) < 1.0)
                a, b = p1.reshape(-1, 2)[good], p2.reshape(-1, 2)[good]
                n_trk = len(a)
                if len(a) >= 30:
                    h1, h2 = bearing(a), bearing(b)
                    # Rotation-only model, threshold 1.5 px as an angle.
                    R_rot, m_rot = _rotation_ransac(h1, h2, 1.5 / f_px, rng)
                    n_rot = int(m_rot.sum())
                    par = float(np.median(np.linalg.norm(h2 - h1 @ R_rot.T, axis=1)) * f_px)
                    E, mask = cv2.findEssentialMat(a, b, K, method=cv2.RANSAC, prob=0.999,
                                                   threshold=1.0)
                    R_ess, n_ess = None, 0
                    if E is not None and E.shape == (3, 3):
                        # recoverPose needs parallax for its depth test and rejects rotation-
                        # only motion. Frame-to-frame rotation is small, so of the two rotations
                        # an essential matrix allows, take the one nearer the identity.
                        R1, R2, _ = cv2.decomposeEssentialMat(E)
                        R_ess = R1 if np.trace(R1) > np.trace(R2) else R2
                        n_ess = int(mask.sum())
                    # Model selection: E has more freedom (it also absorbs translation), so the
                    # rotation model is kept unless E explains clearly more tracks. Median error
                    # against the calibrated gyro [rad/s], E only / this rule: simulation with
                    # rolling shutter 0.047 / 0.016, ADVIO-15 0.060 / 0.055, iPhone 15 Pro
                    # scans 0.125 / 0.110 and 0.133 / 0.132. Selecting by the residual parallax
                    # instead is worse: rolling-shutter skew looks like parallax.
                    if not use_rotation_model and R_ess is not None:
                        R, n, inl, use_rot = R_ess, n_ess, mask.ravel() > 0, False
                    elif R_ess is None or n_rot >= ROTATION_MODEL_INLIER_RATIO * n_ess:
                        R, n, inl, use_rot = R_rot, n_rot, m_rot, True
                    else:
                        R, n, inl, use_rot = R_ess, n_ess, mask.ravel() > 0, False
                    n_sel = n
                    if n >= 20 and np.trace(R) > 2.0:
                        n_rot_model += int(use_rot)
                        # R maps camera-1 coordinates to camera-2; body rate is the inverse.
                        w = -Rotation.from_matrix(R).as_rotvec() / dt
                        ta.append(t[prev_idx]); tb.append(t[idx]); om.append(w); ninl.append(n)
                        prot.append(use_rot)
                        ppar.append(par)
                        sel = np.flatnonzero(inl)
                        if len(sel) > max_obs_per_pair:
                            sel = rng.choice(sel, max_obs_per_pair, replace=False)
                        o_f1.append(h1[sel])
                        o_f2.append(h2[sel])
                        o_r1.append((a[sel, 1] + 0.5) / c.height)
                        o_r2.append((b[sel, 1] + 0.5) / c.height)
                        o_c1.append((a[sel, 0] + 0.5) / c.width)
                        o_c2.append((b[sel, 0] + 0.5) / c.width)
                        o_pair.append(np.full(len(sel), len(ta) - 1))
            st_t.append(t[prev_idx]); st_det.append(n_det); st_trk.append(n_trk)
            st_inl.append(n_sel); st_par.append(par)
        prev_img, prev_idx = img, idx

    cat = lambda xs, shape: np.concatenate(xs) if xs else np.zeros(shape)
    return VisualMotion(
        t0_ns=int(rec.frame_t_ns[0]), t_a=np.array(ta), t_b=np.array(tb),
        omega_cam=np.array(om).reshape(-1, 3), n_inliers=np.array(ninl),
        obs_pair=cat(o_pair, 0).astype(int), obs_f1=cat(o_f1, (0, 3)), obs_f2=cat(o_f2, (0, 3)),
        obs_row1=cat(o_r1, 0), obs_row2=cat(o_r2, 0), obs_col1=cat(o_c1, 0),
        obs_col2=cat(o_c2, 0), n_pairs_tried=tried, n_rotation_model=n_rot_model,
        st_t=np.array(st_t), st_detected=np.array(st_det), st_tracked=np.array(st_trk),
        st_inliers=np.array(st_inl), st_parallax_px=np.array(st_par), focal_px=f_px,
        pair_rot=np.array(prot, bool), pair_parallax_px=np.array(ppar), work_K=K, work_size=(c.width, c.height),
    )


def _rotation_from_bearings(f1: np.ndarray, f2: np.ndarray) -> np.ndarray:
    """R minimising sum |f2 - R f1|^2 (no translation): orthogonal Procrustes."""
    U, _, Vt = np.linalg.svd(f1.T @ f2)
    D = np.diag([1.0, 1.0, np.sign(np.linalg.det(Vt.T @ U.T))])
    return Vt.T @ D @ U.T


def _rotation_ransac(f1: np.ndarray, f2: np.ndarray, thr_rad: float, rng: np.random.Generator,
                     p: float = 0.999, max_iter: int = 200) -> tuple[np.ndarray, np.ndarray]:
    """Rotation-only RANSAC on unit bearings: 2-point minimal sample, adaptive iteration count
    k = log(1-p) / log(1-w^2) (VAMR L09), refit on all inliers. Returns (R, inlier mask)."""
    n = len(f1)
    best = np.zeros(n, bool)
    k, it = max_iter, 0
    while it < min(k, max_iter):
        it += 1
        i, j = rng.choice(n, 2, replace=False)
        R = _rotation_from_bearings(f1[[i, j]], f2[[i, j]])
        inl = np.linalg.norm(f2 - f1 @ R.T, axis=1) < thr_rad
        if inl.sum() > best.sum():
            best = inl
            w = inl.mean()
            k = int(np.ceil(np.log(1 - p) / np.log(max(1 - w * w, 1e-12)))) if w < 1 else 1
    if best.sum() < 2:
        return np.eye(3), best
    R = _rotation_from_bearings(f1[best], f2[best])
    for _ in range(2):  # re-select inliers with the refined model
        best = np.linalg.norm(f2 - f1 @ R.T, axis=1) < thr_rad
        if best.sum() < 2:
            break
        R = _rotation_from_bearings(f1[best], f2[best])
    return R, best


class GyroIntegral:
    """Integrated gyro signal, so mean angular velocity over any window is two lookups."""

    def __init__(self, t_s: np.ndarray, gyro: np.ndarray):
        keep = np.r_[True, np.diff(t_s) > 0]
        self.t = t_s[keep]
        g = gyro[keep]
        dt = np.diff(self.t)[:, None]
        self.G = np.vstack([np.zeros(3), np.cumsum(0.5 * (g[1:] + g[:-1]) * dt, axis=0)])

    def at(self, tq: np.ndarray) -> np.ndarray:
        return np.stack([np.interp(tq, self.t, self.G[:, k]) for k in range(3)], axis=-1)

    def mean_rate(self, ta: np.ndarray, tb: np.ndarray) -> np.ndarray:
        return (self.at(tb) - self.at(ta)) / (tb - ta)[..., None]


def _kabsch(src: np.ndarray, dst: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Weighted R, b minimising sum w |dst - R src - b|^2."""
    w = w / w.sum()
    ms, md = w @ src, w @ dst
    H = (src - ms).T @ ((dst - md) * w[:, None])
    U, _, Vt = np.linalg.svd(H)
    D = np.diag([1.0, 1.0, np.sign(np.linalg.det(Vt.T @ U.T))])
    R = Vt.T @ D @ U.T
    return R, md - R @ ms


def _huber_weights(res: np.ndarray) -> np.ndarray:
    r = np.linalg.norm(res, axis=1)
    scale = 1.4826 * np.median(r) + 1e-9
    k = 2.0 * scale
    return np.where(r <= k, 1.0, k / np.maximum(r, 1e-12))


def _fit_td_rotation(vm_t_a, vm_t_b, w_cam, gi: GyroIntegral, search_s: float):
    # --- coarse: correlation of magnitudes over a grid ---
    grid = np.arange(-search_s, search_s + 1e-9, 0.002)
    mag_c = np.linalg.norm(w_cam, axis=1)
    mc = mag_c - mag_c.mean()
    corr = np.empty(len(grid))
    for i, td in enumerate(grid):
        mg = np.linalg.norm(gi.mean_rate(vm_t_a + td, vm_t_b + td), axis=1)
        mg = mg - mg.mean()
        corr[i] = (mc @ mg) / (np.linalg.norm(mc) * np.linalg.norm(mg) + 1e-12)
    td = float(grid[int(np.argmax(corr))])
    best_corr = float(corr.max())
    # A good selection function has a single and sharp extremum (VAMR L05/L06): the highest
    # other local maximum, at least 100 ms away, relative to the best one. Periodic motion
    # (walking cadence, a regular swing) gives look-alike peaks.
    is_max = np.r_[False, (corr[1:-1] >= corr[:-2]) & (corr[1:-1] >= corr[2:]), False]
    others = corr[is_max & (np.abs(grid - td) > 0.1)]
    peak_ratio = float(max(others.max(), 0.0) / best_corr) if others.size and best_corr > 0 else 0.0

    # --- alternate rotation/bias (Kabsch) and td (1-D minimisation on the 3-D residual) ---
    weights = np.ones(len(w_cam))
    R, b = np.eye(3), np.zeros(3)
    for _ in range(4):
        w_g = gi.mean_rate(vm_t_a + td, vm_t_b + td)
        R, b = _kabsch(w_cam, w_g, weights)
        weights = _huber_weights(w_g - w_cam @ R.T - b)

        def cost(x, R=R, b=b, weights=weights):
            r = gi.mean_rate(vm_t_a + x, vm_t_b + x) - w_cam @ R.T - b
            return float(np.sum(weights * np.sum(r * r, axis=1)))

        res = minimize_scalar(cost, bounds=(td - 0.02, td + 0.02), method="bounded",
                              options={"xatol": 1e-5})
        td = float(res.x)
    w_g = gi.mean_rate(vm_t_a + td, vm_t_b + td)
    resid = w_g - w_cam @ R.T - b
    rms = float(np.sqrt(np.sum(weights * np.sum(resid**2, axis=1)) / weights.sum()))
    # Gauss-Newton style uncertainty of td from the cost curvature.
    h = 1e-3
    curv = (cost(td + h) - 2 * cost(td) + cost(td - h)) / h**2
    dof = max(3 * weights.sum() - 7, 1.0)
    td_std = float(np.sqrt(2 * cost(td) / dof / curv)) if curv > 0 else float("inf")
    return td, td_std, R, b, rms, best_corr, weights, peak_ratio


def _fit_readout(vm: VisualMotion, gi: GyroIntegral, R_imu_cam, bias, td_center: float,
                 pair_weights: np.ndarray):
    """Fit (time offset of the image centre, readout time) on per-feature residuals.

    Each feature is observed at  t_frame + td + (x - 0.5) * readout, where x in [0, 1] is its
    position along the sweep direction. The sweep runs along image rows on a sensor-oriented
    stream and along columns when the app rotated the image, in either direction, so both
    axes are fitted with a signed readout and the better one is kept.
    Returns (td_centre, signed readout, gain, axis) or None.
    """
    if len(vm.obs_pair) < 500:
        return None
    R_ci = R_imu_cam.T
    ta, tb = vm.t_a[vm.obs_pair], vm.t_b[vm.obs_pair]
    f1, f2 = vm.obs_f1, vm.obs_f2
    wts = np.sqrt(pair_weights[vm.obs_pair])[:, None]

    def make(x1, x2):
        def residuals(p):
            td, tr = p
            t1, t2 = ta + td + (x1 - 0.5) * tr, tb + td + (x2 - 0.5) * tr
            theta = (gi.at(t2) - gi.at(t1) - bias * (t2 - t1)[:, None]) @ R_ci.T
            # Static distant point seen from a rotating camera: f2 = exp(-[theta]x) f1
            return ((f2 - Rotation.from_rotvec(-theta).apply(f1)) * wts).ravel()
        return residuals

    kw = dict(loss="soft_l1", f_scale=2e-3)
    res_v = make(vm.obs_row1, vm.obs_row2)
    gs = least_squares(lambda q: res_v([q[0], 0.0]), [td_center], **kw)
    best = None
    for axis, (x1, x2) in (("v", (vm.obs_row1, vm.obs_row2)), ("u", (vm.obs_col1, vm.obs_col2))):
        fun = make(x1, x2)
        for tr0 in (0.02, -0.02):
            rs = least_squares(fun, [gs.x[0], tr0], bounds=([gs.x[0] - 0.05, -0.1],
                                                           [gs.x[0] + 0.05, 0.1]), **kw)
            if best is None or rs.cost < best[0].cost:
                best = (rs, axis)
    rs, axis = best
    gain = float(1.0 - rs.cost / gs.cost) if gs.cost > 0 else 0.0
    return float(rs.x[0]), float(rs.x[1]), gain, ("+" if rs.x[1] >= 0 else "-") + axis


def calibrate(rec: Recording, vm: VisualMotion, search_s: float = 0.5,
              estimate_readout: bool = True) -> SelfCalibResult:
    msgs: list[str] = []
    P = len(vm.t_a)
    if P < 100:
        raise ValueError(
            f"Only {P} of {vm.n_pairs_tried} frame pairs gave a rotation estimate; need >= 100. "
            "The video has too little texture or is too short."
        )
    t_imu = (rec.imu_t_ns - vm.t0_ns) * 1e-9
    gi = GyroIntegral(t_imu, rec.gyro)

    td, td_std, R, b, rms, corr, weights, peak_ratio = _fit_td_rotation(
        vm.t_a, vm.t_b, vm.omega_cam, gi, search_s)
    half = P // 2
    halves = []
    for sl in (slice(0, half), slice(half, P)):
        try:
            halves.append(_fit_td_rotation(vm.t_a[sl], vm.t_b[sl], vm.omega_cam[sl], gi,
                                           search_s)[0])
        except Exception:  # noqa: BLE001 - diagnostics only
            halves.append(float("nan"))

    ev = np.sqrt(np.maximum(np.sort(np.linalg.eigvalsh(np.cov(vm.omega_cam.T)))[::-1], 0))
    snapped, ang = nearest_axis_aligned(R)

    if corr < 0.6:
        msgs.append(f"Weak gyro/vision agreement (correlation {corr:.2f}). The time offset may "
                    "be outside the search range, or the streams are from different sessions.")
    if peak_ratio > PEAK_RATIO_MAX:
        msgs.append(f"Time offset ambiguous: another correlation peak reaches "
                    f"{peak_ratio * 100:.0f} % of the best one (regular, periodic motion). Add "
                    "some irregular rotation, e.g. the figure-eight at the start.")
    if abs(td) > search_s - 0.01:
        msgs.append("Time offset is at the edge of the search range; rerun with a larger "
                    "--search.")
    if ev[1] < 0.08:
        msgs.append("Rotation happened mostly about one axis, so the camera-IMU rotation is "
                    "poorly constrained. Rotate the phone about at least two axes.")
    if abs(halves[0] - halves[1]) > 0.004:
        msgs.append(f"Time offset differs between the first and second half "
                    f"({halves[0] * 1e3:.1f} vs {halves[1] * 1e3:.1f} ms): the offset drifts or "
                    "the data is too weak.")
    if ang > 8.0:
        msgs.append(f"Estimated rotation is {ang:.1f} deg away from any axis-aligned mounting; "
                    "phones are axis-aligned, so treat this result with suspicion.")

    out = SelfCalibResult(
        td_s=td, td_std_s=td_std, td_halves_s=(halves[0], halves[1]), R_imu_cam=R,
        R_imu_cam_snapped=snapped, snap_angle_deg=ang, gyro_bias=b, residual_rms=rms,
        correlation=corr, peak_ratio=peak_ratio, n_pairs=P, axis_excitation=ev, messages=msgs,
    )
    if estimate_readout:
        R_use = snapped if ang < 8.0 else R
        fit = _fit_readout(vm, gi, R_use, b, td, weights)
        if fit is not None:
            td_c, tr, gain, axis = fit
            out.readout_s, out.readout_cost_gain, out.readout_axis = abs(tr), gain, axis
            out.td_first_row_s = td_c - 0.5 * abs(tr)
            # A real rolling shutter explains clearly more image motion than a global one.
            out.readout_observable = gain > 0.03 and abs(tr) > 0.002
    return out

