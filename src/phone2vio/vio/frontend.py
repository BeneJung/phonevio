"""Feature tracking front end: KLT with the search started where the gyro says each point went.

First principles: over one frame interval the gyro gives the camera rotation far more
accurately than vision can, and rotation causes almost all image motion of a hand-held
phone. KLT is a direct method with a small basin of convergence (VAMR L10, L11); starting
it at the gyro-predicted position leaves it only the few pixels caused by translation, so
fast rotation no longer breaks tracking and fewer pyramid levels are needed.

With a rolling shutter every point is observed at its own row time,
    t = t_frame + (row / height - 0.5) * readout,
so the gyro rotation is taken between the two row times of each point.

Input is the EuRoC folder that the pipeline also hands to ORB-SLAM3 (image stamps already on
the IMU clock), so both see exactly the same data.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation


@dataclass
class Sequence:
    """Images, IMU and calibration of one EuRoC export."""

    t: np.ndarray  # (N,) frame times [s], IMU clock, centre row
    images: list[Path]
    imu_t: np.ndarray  # (M,) [s]
    gyro_cam: np.ndarray  # (M, 3) rad/s in the camera frame, raw
    K: np.ndarray
    size: tuple[int, int]  # width, height
    readout_s: float | None
    readout_axis: str | None
    t0_ns: int = 0  # t = (stamp - t0_ns) * 1e-9
    accel_cam: np.ndarray | None = None  # (M, 3) specific force [m/s^2] in the camera frame


def load_euroc(root: Path) -> Sequence:
    root = Path(root)
    cal = json.loads((root / "calibration.json").read_text())
    cam = cal["camera"]
    K = np.array([[cam["fx"], 0, cam["cx"]], [0, cam["fy"], cam["cy"]], [0, 0, 1.0]])
    images = sorted((root / "mav0" / "cam0" / "data").glob("*.png"), key=lambda p: int(p.stem))
    t_ns = np.array([int(p.stem) for p in images], dtype=np.int64)
    imu = np.loadtxt(root / "mav0" / "imu0" / "data.csv", delimiter=",", comments="#", ndmin=2)
    t0 = min(int(t_ns[0]), int(imu[0, 0]))
    # The raw gyro: the bias in calibration.json comes from comparing gyro and image motion,
    # which mistakes steady sideways motion for bias (measured against ARKit on two
    # recordings: subtracting it doubled the drift). The odometry estimates its own.
    # (R_cam_imu g^T)^T = g R_imu_cam
    gyro_cam = imu[:, 1:4] @ np.asarray(cal["R_imu_cam"], float)
    known = cal.get("readout_axis") is not None
    return Sequence(
        t=(t_ns - t0) * 1e-9, images=images, imu_t=(imu[:, 0] - t0) * 1e-9, gyro_cam=gyro_cam,
        K=K, size=(int(cam["width"]), int(cam["height"])),
        readout_s=float(cal["readout_s"]) if known else None,
        readout_axis=cal.get("readout_axis"), t0_ns=t0,
        accel_cam=imu[:, 4:7] @ np.asarray(cal["R_imu_cam"], float),
    )


class GyroRotation:
    """Camera orientation from the integrated gyro, as proper rotations.

    `at(t)` maps coordinates in the camera frame at time t to the camera frame at the first
    IMU sample. Only differences between two times are meaningful (the gyro drifts)."""

    def __init__(self, t: np.ndarray, gyro_cam: np.ndarray):
        keep = np.r_[True, np.diff(t) > 0]
        self.t, self.g = t[keep], gyro_cam[keep]
        dt = np.diff(self.t)[:, None]
        steps = Rotation.from_rotvec(0.5 * (self.g[1:] + self.g[:-1]) * dt)
        acc = [Rotation.identity()]
        for i in range(len(steps)):
            acc.append(acc[-1] * steps[i])
        self.R = Rotation.concatenate(acc)

    def at(self, tq: np.ndarray) -> Rotation:
        tq = np.atleast_1d(np.asarray(tq, float))
        i = np.clip(np.searchsorted(self.t, tq, side="right") - 1, 0, len(self.t) - 2)
        h = (tq - self.t[i])[:, None]
        span = (self.t[i + 1] - self.t[i])[:, None]
        # Mean rate over [t_i, t_i + h] with the rate linear between samples.
        rate = self.g[i] + 0.5 * (self.g[i + 1] - self.g[i]) * np.clip(h / span, 0.0, 1.0)
        return self.R[i] * Rotation.from_rotvec(rate * h)

    def rays_forward(self, rays: np.ndarray, t1: np.ndarray, t2: np.ndarray) -> np.ndarray:
        """Where rays of static distant points seen at t1 are seen at t2 (rotation only)."""
        return (self.at(t2).inv() * self.at(t1)).apply(rays)

    def rate(self, tq: np.ndarray) -> np.ndarray:
        return np.stack([np.interp(tq, self.t, self.g[:, k]) for k in range(3)], -1)


@dataclass
class FrontendConfig:
    use_gyro: bool = True
    max_features: int = 300
    min_distance: int = 15  # px between features
    win: int = 21
    levels: int | None = None  # pyramid levels above full size; default 1 with gyro, 3 without
    fb_px: float = 1.0  # forward-backward check
    inlier_px: float = 1.5
    border: int = 8
    readout_s: float = 0.0  # 0: treat as global shutter
    readout_axis: str = "+v"
    # Add to the gyro prediction what the gyro did not explain for this point in the last
    # frame (image motion from translation changes slowly). Without it the prediction is
    # wrong when the camera circles a near object: rotation and translation then cancel.
    carry_residual: bool = True
    # A new corner is kept only if KLT can follow it into the previous image and back
    # (about half of all new corners cannot, and would be lost one frame later).
    verify_new: bool = True
    detect_quality: float = 0.01  # Shi-Tomasi threshold relative to the strongest corner
    detect_over: float = 2.0  # candidates detected per free slot (verification discards some)
    # Points whose window reaches outside the image get a second try with this smaller
    # window on the full-size image (0: off). The gyro start is good to about a pixel.
    # Off: it keeps points a frame longer but did not change the odometry.
    edge_win: int = 0
    # KLT assumes that a point keeps its brightness. Divide every image by its own local
    # mean (Gaussian of this width in px; 0: off), which removes brightness changes that
    # vary slowly over the image (exposure steps, lamp flicker). Without it single frames
    # lost more than half of all points at once.
    gain_sigma: float = 10.0


@dataclass
class FrameStats:
    t: float
    candidates: int  # tracked points the gyro expects to stay in the image
    klt_ok: int  # passed KLT and the forward-backward check
    inliers: int  # also consistent with one camera motion (model without the gyro)
    gyro_inliers: int  # consistent with gyro rotation + any translation (2-point RANSAC)
    pred_err_px: float  # median distance between gyro prediction and KLT result
    flow_px: float  # median image motion
    rate: float  # |gyro| [rad/s]
    ms: float


@dataclass
class FrontendResult:
    stats: list[FrameStats]
    track_lengths: list[int]  # frames each finished track lived
    tracks: dict[int, list[tuple[int, float, float]]] = field(default_factory=dict)


def two_point_ransac(g1: np.ndarray, f2: np.ndarray, thr: float, rng: np.random.Generator,
                     iters: int = 30) -> np.ndarray:
    """Inliers of "rotation from the gyro, any translation" (VAMR L09: fewer points per
    sample means far fewer iterations; with the rotation known, the translation direction
    needs 2 points instead of 5).

    g1: rays of frame 1 rotated into frame 2 with the gyro; f2: observed rays in frame 2.
    A static point satisfies t . (g1 x f2) = 0. Points whose ray did not move beyond the
    threshold fit every translation (pure rotation, or far away) and always count."""
    n = np.cross(g1, f2)
    still = np.linalg.norm(f2 - g1, axis=1) < thr
    moving = np.flatnonzero(~still)
    best = still.copy()
    if len(moving) < 2:
        return best
    for _ in range(iters):
        a, b = rng.choice(moving, 2, replace=False)
        tdir = np.cross(n[a], n[b])
        norm = np.linalg.norm(tdir)
        if norm < 1e-12:
            continue
        tdir /= norm
        plane = np.cross(tdir, g1)  # normal of the epipolar plane of each point
        pn = np.linalg.norm(plane, axis=1)
        err = np.abs(np.sum(plane * f2, axis=1)) / np.maximum(pn, 1e-9)
        ok = still | ((err < thr) & (pn > 1e-6))
        if ok.sum() > best.sum():
            best = ok
    return best


def _model_inliers(a: np.ndarray, b: np.ndarray, K: np.ndarray, thr_px: float) -> np.ndarray:
    """Inliers of one rigid camera motion, estimated from the images alone (no gyro): the
    better of an essential matrix and a homography (which covers pure rotation)."""
    if len(a) < 8:
        return np.zeros(len(a), bool)
    best = np.zeros(len(a), bool)
    E, m = cv2.findEssentialMat(a, b, K, method=cv2.RANSAC, prob=0.999, threshold=thr_px)
    if m is not None:
        best = m.ravel() > 0
    H, m = cv2.findHomography(a, b, cv2.RANSAC, thr_px)
    if m is not None and m.sum() > best.sum():
        best = m.ravel() > 0
    return best


def run_frontend(seq: Sequence, cfg: FrontendConfig, max_frames: int | None = None,
                 keep_tracks: bool = False) -> FrontendResult:
    W, H = seq.size
    K, Kinv = seq.K, np.linalg.inv(seq.K)
    f_px = float(np.sqrt(K[0, 0] * K[1, 1]))
    gyro = GyroRotation(seq.imu_t, seq.gyro_cam)
    levels = cfg.levels if cfg.levels is not None else (1 if cfg.use_gyro else 3)
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01)
    lk = dict(winSize=(cfg.win, cfg.win), maxLevel=levels, criteria=crit)
    rng = np.random.default_rng(0)
    sign = -1.0 if cfg.readout_axis.startswith("-") else 1.0
    along_v = cfg.readout_axis.endswith("v")

    def rays(p: np.ndarray) -> np.ndarray:
        h = np.c_[p, np.ones(len(p))] @ Kinv.T
        return h / np.linalg.norm(h, axis=1, keepdims=True)

    def pixels(r: np.ndarray) -> np.ndarray:
        h = (r / r[:, 2:3]) @ K.T
        return h[:, :2]

    def row_time(t_frame: float, p: np.ndarray) -> np.ndarray:
        if cfg.readout_s == 0.0:
            return np.full(len(p), t_frame)
        x = (p[:, 1] + 0.5) / H if along_v else (p[:, 0] + 0.5) / W
        return t_frame + sign * (x - 0.5) * cfg.readout_s

    def inside(p: np.ndarray) -> np.ndarray:
        b = cfg.border
        return (p[:, 0] >= b) & (p[:, 0] < W - b) & (p[:, 1] >= b) & (p[:, 1] < H - b)

    def detect(img: np.ndarray, pts: np.ndarray) -> np.ndarray:
        want = cfg.max_features - len(pts)
        if want <= 0:
            return np.zeros((0, 2), np.float32)
        mask = np.full(img.shape, 255, np.uint8)
        mask[:cfg.border], mask[-cfg.border:] = 0, 0
        mask[:, :cfg.border], mask[:, -cfg.border:] = 0, 0
        for x, y in pts:
            cv2.circle(mask, (int(round(x)), int(round(y))), cfg.min_distance, 0, -1)
        new = cv2.goodFeaturesToTrack(img, int(np.ceil(want * cfg.detect_over)),
                                      cfg.detect_quality, cfg.min_distance, mask=mask)
        return np.zeros((0, 2), np.float32) if new is None else new.reshape(-1, 2)

    def klt(a: np.ndarray, b: np.ndarray, p: np.ndarray, start: np.ndarray, par: dict):
        """Follow p from image a into b starting at `start`; forward-backward checked."""
        p1 = p.astype(np.float32).reshape(-1, 1, 2)
        init = start.astype(np.float32).reshape(-1, 1, 2).copy()
        p2, st, _ = cv2.calcOpticalFlowPyrLK(a, b, p1, init,
                                             flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **par)
        back, st2, _ = cv2.calcOpticalFlowPyrLK(b, a, p2, p1.copy(),
                                                flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **par)
        q = p2.reshape(-1, 2)
        fb = np.linalg.norm(back.reshape(-1, 2) - p, axis=1)
        return q, (st.ravel() == 1) & (st2.ravel() == 1) & (fb < cfg.fb_px) & inside(q)

    def edge_distance(p: np.ndarray) -> np.ndarray:
        return np.minimum.reduce([p[:, 0], W - 1 - p[:, 0], p[:, 1], H - 1 - p[:, 1]])

    reach = (cfg.win // 2) * 2 ** levels  # how far the window extends on the coarsest level
    lk_edge = dict(winSize=(cfg.edge_win, cfg.edge_win), maxLevel=0, criteria=crit)

    stats: list[FrameStats] = []
    lengths: list[int] = []
    tracks: dict[int, list[tuple[int, float, float]]] = {}
    pts = np.zeros((0, 2), np.float32)
    ids = np.zeros(0, int)
    born = np.zeros(0, int)
    resid = np.zeros((0, 2))  # per point: last (KLT result - gyro prediction) per second
    next_id = 0
    prev = None
    n = len(seq.images) if max_frames is None else min(max_frames, len(seq.images))
    for k in range(n):
        raw = cv2.imread(str(seq.images[k]), cv2.IMREAD_GRAYSCALE)
        tic = time.perf_counter()
        img = raw
        if cfg.gain_sigma > 0:
            f32 = raw.astype(np.float32)
            mean = cv2.GaussianBlur(f32, (0, 0), cfg.gain_sigma)
            img = np.clip(96.0 * (f32 + 8.0) / (mean + 8.0), 0, 255).astype(np.uint8)
        if prev is not None and len(pts):
            t1, t2 = seq.t[k - 1], seq.t[k]
            r1 = rays(pts)
            # Gyro prediction; the row time in frame 2 depends on where the point lands.
            pt1 = row_time(t1, pts)
            pred = pixels(gyro.rays_forward(r1, pt1, np.full(len(pts), t2)))
            if cfg.readout_s != 0.0:
                pred = pixels(gyro.rays_forward(r1, pt1, row_time(t2, pred)))
            cand = inside(pred)
            start = pred + resid * (t2 - t1) if cfg.carry_residual else pred
            p1 = pts.astype(np.float32).reshape(-1, 1, 2)
            if cfg.use_gyro:
                q, ok = klt(prev, img, pts, start, lk)
                if cfg.edge_win:
                    again = np.flatnonzero(
                        ~ok & cand & (np.minimum(edge_distance(pts), edge_distance(start)) < reach))
                    if len(again):
                        q2, ok2 = klt(prev, img, pts[again], start[again], lk_edge)
                        q[again[ok2]], ok[again[ok2]] = q2[ok2], True
            else:
                p2, st, _ = cv2.calcOpticalFlowPyrLK(prev, img, p1, None, **lk)
                back, st2, _ = cv2.calcOpticalFlowPyrLK(img, prev, p2, None, **lk)
                q = p2.reshape(-1, 2)
                fb = np.linalg.norm(back.reshape(-1, 2) - pts, axis=1)
                ok = (st.ravel() == 1) & (st2.ravel() == 1) & (fb < cfg.fb_px) & inside(q)
            inl = np.zeros(len(pts), bool)
            gin = np.zeros(len(pts), bool)
            sel = np.flatnonzero(ok)
            if len(sel) >= 8:
                inl[sel] = _model_inliers(pts[sel].astype(np.float64), q[sel].astype(np.float64),
                                          K, cfg.inlier_px)
                g1 = gyro.rays_forward(r1[sel], pt1[sel], row_time(t2, q[sel]))
                gin[sel] = two_point_ransac(g1, rays(q[sel]), cfg.inlier_px / f_px, rng)
            toc = time.perf_counter()
            perr = np.linalg.norm(q[ok] - start[ok], axis=1)
            flow = np.linalg.norm(q[ok] - pts[ok], axis=1)
            stats.append(FrameStats(
                t=float(t2), candidates=int(cand.sum()), klt_ok=int((ok & cand).sum()),
                inliers=int((inl & cand).sum()), gyro_inliers=int((gin & cand).sum()),
                pred_err_px=float(np.median(perr)) if len(perr) else np.nan,
                flow_px=float(np.median(flow)) if len(flow) else np.nan,
                rate=float(np.linalg.norm(gyro.rate(np.array([0.5 * (t1 + t2)])))),
                ms=(toc - tic) * 1e3))
            lengths += list(k - 1 - born[~inl])
            resid = ((q - pred) / (t2 - t1))[inl]
            pts, ids, born = q[inl], ids[inl], born[inl]
        new = detect(raw, pts)
        if len(new) and cfg.verify_new and cfg.use_gyro and prev is not None:
            back_pred = pixels(gyro.rays_forward(rays(new), np.full(len(new), seq.t[k]),
                                                 np.full(len(new), seq.t[k - 1])))
            base = np.median(resid, axis=0) if len(resid) else np.zeros(2)
            _, good = klt(img, prev, new, back_pred - base * (seq.t[k] - seq.t[k - 1]), lk)
            new = new[good]
        new = new[:max(cfg.max_features - len(pts), 0)]
        if len(new):
            pts = np.vstack([pts, new]) if len(pts) else new
            ids = np.r_[ids, np.arange(next_id, next_id + len(new))]
            born = np.r_[born, np.full(len(new), k)]
            # A new point starts with the typical residual of the points around it.
            base = np.median(resid, axis=0) if len(resid) else np.zeros(2)
            resid = np.vstack([resid, np.tile(base, (len(new), 1))])
            next_id += len(new)
        if keep_tracks:
            for i, (x, y) in zip(ids, pts):
                tracks.setdefault(int(i), []).append((k, float(x), float(y)))
        prev = img
    lengths += list(n - 1 - born)
    return FrontendResult(stats=stats, track_lengths=[int(v) for v in lengths], tracks=tracks)


def summarise(res: FrontendResult, fast_rate: float = 1.0, min_inliers: int = 50) -> dict:
    s = res.stats
    cand = np.array([x.candidates for x in s], float)
    inl = np.array([x.inliers for x in s], float)
    gin = np.array([x.gyro_inliers for x in s], float)
    rate = np.array([x.rate for x in s])
    fast = rate > fast_rate
    L = np.array(res.track_lengths)

    def share(mask):
        return float(inl[mask].sum() / max(cand[mask].sum(), 1.0)) if mask.any() else float("nan")

    return {
        "frames": len(s),
        "survival": share(np.ones(len(s), bool)),
        "survival_fast": share(fast),
        "fast_share": float(fast.mean()),
        "frames_ok": float((inl >= min_inliers).mean()),
        "frames_ok_fast": float((inl[fast] >= min_inliers).mean()) if fast.any() else float("nan"),
        "inliers_p5": float(np.percentile(inl, 5)),
        "gyro_inlier_share": float(gin.sum() / max(cand.sum(), 1.0)),
        "track_len_median": float(np.median(L)) if len(L) else 0.0,
        "track_len_mean": float(np.mean(L)) if len(L) else 0.0,
        "pred_err_px": float(np.nanmedian([x.pred_err_px for x in s])),
        "flow_px": float(np.nanmedian([x.flow_px for x in s])),
        "flow_px_fast": float(np.nanmedian([x.flow_px for x, f in zip(s, fast) if f])) if fast.any() else float("nan"),
        "ms": float(np.median([x.ms for x in s])),
    }
