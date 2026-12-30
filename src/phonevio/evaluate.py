"""Trajectory statistics, alignment against a reference, and a plot.

Without ground truth, a recording that ends where it started gives a free error measure: the
start-to-end distance. It measures odometry drift only if loop closure was off (otherwise SLAM
pulls the end onto the start), and only if the user really returned, which `loop_check`
verifies by matching the first and last image. Visual odometry drifts by roughly 0.1-2 % of the
distance travelled (VAMR L01), so the drift is also reported relative to the path length.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def load_trajectory(path: Path, time_unit: str = "s") -> tuple[np.ndarray, np.ndarray]:
    """TUM-like file -> (t [s], xyz). ORB-SLAM3 writes nanoseconds: pass time_unit="ns"."""
    data = np.loadtxt(path, ndmin=2)
    t = data[:, 0] * (1e-9 if time_unit == "ns" else 1.0)
    return t, data[:, 1:4]


def near_reference(t: np.ndarray, ref_t: np.ndarray, periods: float = 2.5) -> np.ndarray:
    """Which times `t` have a real reference sample within `periods` of the reference's own
    spacing (sorted `ref_t`, s). A pose in a gap of the reference (motion capture lost the
    body: TUM-VI room1 has 26 gaps, 3.4 s of 141 s, the longest 1.06 s) is left out instead of
    compared with a straight line drawn across the gap, which counted the line's error as ours:
    room1 4.3 instead of 2.0 cm for Our VIO and 4.3 instead of 1.9 for ORB-SLAM3 (21 Dec 2026,
    found by Oscar). Times outside the reference are left out too."""
    t = np.asarray(t, dtype=float)
    if len(ref_t) < 2:
        return np.zeros(len(t), dtype=bool)
    tol = periods * float(np.median(np.diff(ref_t)))
    i = np.clip(np.searchsorted(ref_t, t), 1, len(ref_t) - 1)
    near = np.minimum(np.abs(t - ref_t[i - 1]), np.abs(ref_t[i] - t)) <= tol
    return near & (t >= ref_t[0] - tol) & (t <= ref_t[-1] + tol)


def umeyama(src: np.ndarray, dst: np.ndarray, with_scale: bool):
    """Least-squares similarity transform dst ~ s R src + t."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    U, D, Vt = np.linalg.svd(xd.T @ xs / len(src))
    S = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        S[2, 2] = -1
    R = U @ S @ Vt
    s = float(np.trace(np.diag(D) @ S) / xs.var(0).sum()) if with_scale else 1.0
    return s, R, mu_d - s * R @ mu_s


def _turn_onto_z(up: np.ndarray) -> np.ndarray:
    """A rotation that takes the unit vector `up` onto +z (shortest turn)."""
    up = np.asarray(up, dtype=float) / np.linalg.norm(up)
    v, c = np.cross(up, [0.0, 0.0, 1.0]), float(up[2])
    if np.linalg.norm(v) < 1e-12:
        return np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0])
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def align_4dof(src: np.ndarray, dst: np.ndarray, up_src: np.ndarray, up_dst: np.ndarray):
    """The 4-DoF transform dst ~ R src + t of visual-inertial odometry: gravity is observable,
    so only the turn about it (yaw) and the translation are free (Zhang and Scaramuzza 2018,
    "A Tutorial on Quantitative Trajectory Evaluation for Visual(-Inertial) Odometry").
    `up_src`, `up_dst`: the up direction (against gravity) in each frame. Returns (R, t)."""
    A, B = _turn_onto_z(up_src), _turn_onto_z(up_dst)
    a, b = src @ A.T, dst @ B.T  # both frames level, z up
    xa, xb = a - a.mean(0), b - b.mean(0)
    yaw = np.arctan2(np.sum(xa[:, 0] * xb[:, 1] - xa[:, 1] * xb[:, 0]),
                     np.sum(xa[:, 0] * xb[:, 0] + xa[:, 1] * xb[:, 1]))
    c, s = np.cos(yaw), np.sin(yaw)
    R = B.T @ np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]) @ A
    return R, dst.mean(0) - R @ src.mean(0)


GRAVITY = 9.81  # m/s^2


def gravity_up(t: np.ndarray, p: np.ndarray, R_w_imu: np.ndarray, imu_t: np.ndarray,
               accel: np.ndarray, half_s: float = 0.5) -> tuple[np.ndarray | None, dict]:
    """The up direction (against gravity) in the frame of a trajectory, found from the
    trajectory and the accelerometer, so that any method can be scored with `align_4dof`:
    ORB-SLAM3 writes its poses relative to the first keyframe of its map, which is not level.

    The accelerometer measures f = R_w_imu^T (a - g) + b. Over a window of +-`half_s` around a
    time, the second difference of the positions equals the triangle-weighted integral of the
    acceleration, so with the trajectory's orientations every window gives three linear
    equations in the trajectory's scale s, the bias b and gravity g (in the trajectory's frame):
        K[R f] = s (p(+h) - 2 p(0) + p(-h)) + K[R] b - h^2 g.
    Least squares over all windows, then once more without the windows whose residual is
    above 3x the median (map restarts, jumps). On EuRoC's ground truth this finds gravity
    within 0.01 deg and the bias of the ground truth's own estimate; the raw mean of R f alone
    is off by 0.7-1.8 deg there because of the bias.

    t (N,) s, p (N, 3), R_w_imu (N, 3, 3); imu_t (M,) s on the same clock, accel (M, 3) m/s^2.
    Returns (unit up vector, or None when no plausible gravity is found; details)."""
    info = {"g": float("nan"), "scale": float("nan"), "windows": 0}
    k = (imu_t > t[0]) & (imu_t < t[-1])
    it, f = imu_t[k], accel[k]
    if len(it) < 10 or t[-1] - t[0] < 8 * half_s:
        return None, info
    # orientation of the nearest pose at each IMU sample
    j = np.clip(np.searchsorted(t, it), 1, len(t) - 1)
    j -= (it - t[j - 1]) < (t[j] - it)
    R = R_w_imu[j]
    Rf = np.einsum("nij,nj->ni", R, f)
    dt = np.gradient(it)
    h = half_s
    gap = np.diff(t)
    rows, rhs = [], []
    for tc in np.arange(t[0] + h, t[-1] - h, h / 2):
        inside = (t[:-1] >= tc - h) & (t[1:] <= tc + h)
        if np.any(gap[inside] > h):  # a hole in the trajectory
            continue
        w = np.clip(h - np.abs(it - tc), 0.0, None) * dt
        P = np.stack([[np.interp(x, t, p[:, d]) for d in range(3)] for x in (tc - h, tc, tc + h)])
        A = np.zeros((3, 7))
        A[:, 0], A[:, 1:4], A[:, 4:7] = P[2] - 2 * P[1] + P[0], np.einsum("n,nij->ij", w, R), \
            -h * h * np.eye(3)
        rows.append(A)
        rhs.append(w @ Rf)
    if len(rows) < 10:
        return None, info
    A, y = np.stack(rows), np.stack(rhs)
    keep = np.ones(len(A), dtype=bool)
    for _ in range(2):
        x = np.linalg.lstsq(A[keep].reshape(-1, 7), y[keep].ravel(), rcond=None)[0]
        res = np.linalg.norm(np.einsum("wij,j->wi", A, x) - y, axis=1)
        keep = res <= 3 * np.median(res)
    g = x[4:7]
    info = {"g": float(np.linalg.norm(g)), "scale": float(x[0]), "windows": int(keep.sum())}
    if abs(info["g"] - GRAVITY) > 0.5 or x[0] <= 0:
        return None, info
    return -g / np.linalg.norm(g), info


VO_DRIFT_BAND_PCT = (0.1, 2.0)  # typical VO drift, % of distance travelled (VAMR L01)
# First and last view count as the same place below this parallax: the end is then closer to the
# start than about a quarter of the distance to the scene (tan 15 deg = 0.27). Measured: ADVIO-15
# (ends 2.5 m away) 39-64 deg; iPhone 15 Pro object scans ending 0.12-0.18 m away 6-12 deg.
LOOP_MAX_PARALLAX_DEG = 15.0


def _nearest_image(cam_dir: Path, t_s: float) -> Path | None:
    files = sorted(cam_dir.glob("*.png"))
    if not files:
        return None
    stamps = np.array([int(f.stem) for f in files]) * 1e-9
    return files[int(np.argmin(np.abs(stamps - t_s)))]


def loop_check(euroc: Path, t_start_s: float, t_end_s: float) -> dict | None:
    """Did the recording end where it started? Match the first and last tracked image.

    SIFT with Lowe's ratio test (0.8), then an essential matrix with RANSAC (VAMR L06, L09).
    Many geometrically consistent matches mean the two views see the same scene, but the same
    scene can also be seen from metres away. Being at the same *place* means almost no
    parallax: after removing the relative rotation, the matched bearings must nearly coincide.
    The median remaining angle is that parallax.
    """
    cam_dir = Path(euroc) / "mav0" / "cam0" / "data"
    calib_file = Path(euroc) / "calibration.json"
    a, b = _nearest_image(cam_dir, t_start_s), _nearest_image(cam_dir, t_end_s)
    if a is None or b is None or a == b or not calib_file.is_file():
        return None
    cam = json.loads(calib_file.read_text())["camera"]
    K = np.array([[cam["fx"], 0, cam["cx"]], [0, cam["fy"], cam["cy"]], [0, 0, 1.0]])
    img_a, img_b = (cv2.imread(str(x), cv2.IMREAD_GRAYSCALE) for x in (a, b))
    sift = cv2.SIFT_create(2000)
    ka, da = sift.detectAndCompute(img_a, None)
    kb, db = sift.detectAndCompute(img_b, None)
    res = {"start_image": a.name, "end_image": b.name, "matches": 0, "inliers": 0,
           "rotation_deg": None, "parallax_deg": None}
    if da is None or db is None or len(ka) < 8 or len(kb) < 8:
        res["overlap"] = res["returned"] = False
        return res
    pairs = cv2.BFMatcher(cv2.NORM_L2).knnMatch(da, db, k=2)
    good = [m for m, n in (p for p in pairs if len(p) == 2) if m.distance < 0.8 * n.distance]
    res["matches"] = len(good)
    if len(good) >= 8:
        pa = np.float32([ka[m.queryIdx].pt for m in good])
        pb = np.float32([kb[m.trainIdx].pt for m in good])
        E, mask = cv2.findEssentialMat(pa, pb, K, method=cv2.RANSAC, prob=0.999, threshold=1.0)
        if E is not None and E.shape == (3, 3):
            _, R, _, _ = cv2.recoverPose(E, pa, pb, K, mask=mask)
            inl = mask.ravel() > 0
            res["inliers"] = int(inl.sum())
            res["rotation_deg"] = float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2,
                                                                     -1, 1))))
            if inl.any():
                Kinv = np.linalg.inv(K)
                fa = np.c_[pa[inl], np.ones(inl.sum())] @ Kinv.T
                fb = np.c_[pb[inl], np.ones(inl.sum())] @ Kinv.T
                fa /= np.linalg.norm(fa, axis=1, keepdims=True)
                fb /= np.linalg.norm(fb, axis=1, keepdims=True)
                cosang = np.clip(np.sum(fb * (fa @ R.T), axis=1), -1, 1)
                res["parallax_deg"] = float(np.degrees(np.median(np.arccos(cosang))))
    res["overlap"] = res["inliers"] >= 40
    res["returned"] = bool(res["overlap"] and res["parallax_deg"] is not None
                           and res["parallax_deg"] < LOOP_MAX_PARALLAX_DEG)
    return res


def evaluate(traj_path: Path, out_dir: Path, reference: Path | None = None,
             title: str = "", time_unit: str = "ns", euroc: Path | None = None,
             loop_closing: bool | None = None) -> dict:
    out_dir = Path(out_dir)
    t, p = load_trajectory(traj_path, time_unit)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    summary: dict = {
        "poses": len(t), "duration_s": float(t[-1] - t[0]),
        "path_length": float(seg.sum()), "start_end_distance": float(np.linalg.norm(p[-1] - p[0])),
        "largest_jump": float(seg.max()) if len(seg) else 0.0,
    }
    if summary["path_length"] > 0:
        summary["start_end_pct_of_path"] = 100 * summary["start_end_distance"] / summary[
            "path_length"]
    if loop_closing is not None:
        summary["loop_closing"] = loop_closing
    if euroc is not None:
        lc = loop_check(euroc, t[0], t[-1])
        if lc is not None:
            summary["loop_check"] = lc
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    ref_aligned = None
    if reference is not None and Path(reference).is_file():
        tr, pr = load_trajectory(reference)
        inside = near_reference(t, tr) & (t >= tr[0]) & (t <= tr[-1])
        if inside.sum() >= 10:
            pr_i = np.stack([np.interp(t[inside], tr, pr[:, k]) for k in range(3)], axis=1)
            est = p[inside]
            for name, with_scale in (("sim3", True), ("se3", False)):
                s, R, tt = umeyama(est, pr_i, with_scale)
                err = np.linalg.norm(est @ (s * R).T + tt - pr_i, axis=1)
                summary[f"ate_rmse_{name}"] = float(np.sqrt(np.mean(err**2)))
                if with_scale:
                    summary["scale_est_to_ref"] = s
                    p_al = p @ (s * R).T + tt
            summary["reference_path_length"] = float(
                np.linalg.norm(np.diff(pr_i, axis=0), axis=1).sum())
            ref_aligned, p = pr_i, p_al
    # Plot in the two axes with the largest extent.
    ax_order = np.argsort(-np.ptp(p, axis=0))
    a, b, c = ax_order
    lab = "xyz"
    if ref_aligned is not None:
        axes[0].plot(ref_aligned[:, a], ref_aligned[:, b], color="0.6", lw=2,
                     label="phone tracker (reference)")
    axes[0].plot(p[:, a], p[:, b], color="tab:blue", lw=1.3, label="estimate")
    axes[0].plot(*p[0, [a, b]], "go", label="start")
    axes[0].plot(*p[-1, [a, b]], "rs", label="end")
    axes[0].set_xlabel(f"{lab[a]} [m]"); axes[0].set_ylabel(f"{lab[b]} [m]")
    axes[0].axis("equal"); axes[0].grid(alpha=0.3); axes[0].legend(fontsize=8)
    axes[1].plot(t - t[0], p[:, c], color="tab:blue", lw=1.2)
    axes[1].set_xlabel("time [s]"); axes[1].set_ylabel(f"{lab[c]} [m]"); axes[1].grid(alpha=0.3)
    sub = f"path {summary['path_length']:.1f} m, start-end {summary['start_end_distance']:.2f} m"
    if "start_end_pct_of_path" in summary:
        sub += f" ({summary['start_end_pct_of_path']:.1f} % of path"
        sub += ", loop closure off)" if loop_closing is False else (
            ", loop closure on)" if loop_closing else ")")
    if "ate_rmse_se3" in summary:
        sub += (f", ATE {summary['ate_rmse_se3']:.3f} m (SE3) / {summary['ate_rmse_sim3']:.3f} m "
                f"(Sim3), scale {summary['scale_est_to_ref']:.3f}")
    fig.suptitle(f"{title}\n{sub}" if title else sub, fontsize=10)
    fig.tight_layout()
    fig.savefig(out_dir / "trajectory.png", dpi=130)
    plt.close(fig)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary
