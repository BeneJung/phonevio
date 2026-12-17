"""One fit over a whole recording: all tracks, the gyro and the accelerometer in one problem.

Prototype of the computation proposed in docs/OWN_VIO.md, "One fit over the whole recording".
The app's pass builds the path frame by frame, loses its map when too few points have a place,
and gets metres afterwards from the accelerometer. Here every frame has a pose and a velocity,
every track a point, consecutive frames are tied by the integrated IMU, and all of it is fitted
at once, starting from the app's result. There is no map to lose, and what a frame is trusted
with is a weight per frame (`frame_sigma`), not a setting that restarts anything.

With `depth=` (the output of eval/lidar/depth_truth.py) the LiDAR's depth of every tracked point
is added as a measurement: the same fit then gives the reference to judge the fit without it.

Runs in its own environment (needs gtsam):
    python batch_vio.py <tracks> <odometry dump> <start trajectory.txt> <out.txt> [name=value ...]
<tracks>: `final_check tracks=`; <odometry dump>: `final_check dumpOdometry=` (.frames, .imu).
"""
from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field

import gtsam
import numpy as np
from gtsam.symbol_shorthand import B, L, V, X
from scipy.spatial.transform import Rotation, Slerp


@dataclass
class Config:
    pixel_sigma: float = 0.5        # px at the tracker's rows: how well a tracked point is placed
    huber: float = 1.5              # in sigmas
    accel_sigma: float = 0.01       # m/s^2 per sample at 100 Hz (0.1: the loop 33 cm, 0.01: 12.6)
    gyro_sigma: float = 0.001       # rad/s per sample at 100 Hz (0.005: the loop 12.6 cm, 0.001: 10.0)
    accel_bias_sigma: float = 0.15  # m/s^2, prior on the one accelerometer bias
    gyro_bias_sigma: float = 0.02   # rad/s
    bias_every: float = 0.0         # s; 0: one bias for the recording, else a new one this often
    accel_bias_walk: float = 0.02   # m/s^2 per sqrt(s) between two biases
    gyro_bias_walk: float = 0.0005  # rad/s per sqrt(s)
    min_length: int = 4             # frames a track must have
    min_parallax_deg: float = 1.0   # for a track to get a point
    max_start_px: float = 4.0       # a track whose point misses by more at the start is left out
    rounds: int = 4                 # fit, then choose the tracks again with the new poses
    # The IMU is trusted loosely first and fully at the end: fitted with the final weights from the
    # start, a long recording stops in a wrong place (ae44866562: 117 cm). Factor on both sigmas per round.
    loosen: str = "10,3,1"          # for the first rounds; the rest 1
    iterations: int = 100           # 30 is too few on a long recording (ae44866562: 42 cm against 10.7)
    depth: str = ""                 # truth.npz: add the LiDAR depth of each observation
    depth_sigma: float = 0.02       # share of the depth
    depth_floor: float = 0.01       # m
    vision: bool = True             # False: IMU only (a check)
    frame_sigma: np.ndarray | None = field(default=None, repr=False)   # factor on pixel_sigma per frame
    weights: str = ""               # file with one factor per frame
    every: int = 1                  # use every n-th frame (the IMU is integrated across)


def load(tracks_path: str, dump: str, start_path: str, every: int = 1):
    obs = np.loadtxt(tracks_path, delimiter=",", skiprows=1)
    cam = np.loadtxt(tracks_path + ".frames", delimiter=",", skiprows=1)
    fr = np.loadtxt(dump + ".frames")
    imu = np.loadtxt(dump + ".imu")
    start = np.loadtxt(start_path)
    keep = obs[:, 0].astype(int) % every == 0
    if every > 1:   # frames renumbered 0, 1, 2, ...
        obs = obs[keep]
        obs[:, 0] //= every
        cam, fr = cam[::every], fr[::every]
    return obs, cam, fr, imu, start, keep


def start_poses(t: np.ndarray, start: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The start trajectory at the frame times t (s): positions (N, 3) and rotations (N, 3, 3),
    held before its first and after its last pose."""
    ts = start[:, 0] * 1e-9
    tq = np.clip(t, ts[0], ts[-1])
    p = np.column_stack([np.interp(tq, ts, start[:, 1 + a]) for a in range(3)])
    R = Slerp(ts, Rotation.from_quat(start[:, 4:8]))(tq).as_matrix()
    return p, R


def level(p: np.ndarray, R: np.ndarray, t: np.ndarray, imu: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Turns the world so that up is +z: the mean of the accelerometer in the world points up."""
    acc = np.column_stack([np.interp(t, imu[:, 0], imu[:, 4 + a]) for a in range(3)])
    # the path's own acceleration is taken out, so that a short recording is levelled as well
    dt = np.gradient(t)
    v = np.gradient(p, axis=0) / dt[:, None]
    a_path = np.gradient(v, axis=0) / dt[:, None]
    up = (np.einsum("nij,nj->ni", R, acc) - np.clip(a_path, -3, 3)).mean(axis=0)
    up /= np.linalg.norm(up)
    axis = np.cross(up, [0, 0, 1.0])
    s, c = np.linalg.norm(axis), up[2]
    Q = np.eye(3) if s < 1e-9 else Rotation.from_rotvec(axis / s * np.arctan2(s, c)).as_matrix()
    return p @ Q.T, np.einsum("ij,njk->nik", Q, R)


def preintegrate(imu: np.ndarray, a: float, b: float, params) -> gtsam.PreintegratedImuMeasurements:
    pim = gtsam.PreintegratedImuMeasurements(params, gtsam.imuBias.ConstantBias())
    ti = imu[:, 0]
    k = max(int(np.searchsorted(ti, a, side="right")) - 1, 0)
    now = a
    while now < b - 1e-9:
        nxt = min(ti[k + 1] if k + 1 < len(ti) else b, b)
        if nxt > now:
            # the mean of the two samples around the piece
            k2 = min(k + 1, len(ti) - 1)
            w = 0.5 * (imu[k] + imu[k2])
            pim.integrateMeasurement(w[4:7], w[1:4], nxt - now)
        now = max(nxt, now)
        k += 1
        if k >= len(ti) - 1 and now < b - 1e-9:
            pim.integrateMeasurement(imu[-1, 4:7], imu[-1, 1:4], b - now)
            break
    return pim


def triangulate(rays_w: np.ndarray, centres: np.ndarray) -> np.ndarray:
    """The point nearest to all rays (unit directions in the world, from the centres)."""
    A = np.eye(3)[None] - rays_w[:, :, None] * rays_w[:, None, :]
    return np.linalg.solve(A.sum(axis=0), np.einsum("nij,nj->i", A, centres))


def choose_tracks(obs_by_track, frame_of, norm, p, R, cfg: Config, f0: float):
    """Tracks that get a point, with that point, from the poses as they are."""
    points = {}
    for tid, rows in obs_by_track.items():
        if len(rows) < cfg.min_length:
            continue
        f = frame_of[rows]
        d = np.column_stack([norm[rows], np.ones(len(rows))])
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        dw = np.einsum("nij,nj->ni", R[f], d)
        cosang = np.clip(dw @ dw.T, -1, 1).min()
        if np.degrees(np.arccos(cosang)) < cfg.min_parallax_deg:
            continue
        try:
            Xw = triangulate(dw, p[f])
        except np.linalg.LinAlgError:
            continue
        Xc = np.einsum("nji,nj->ni", R[f], Xw - p[f])
        if (Xc[:, 2] <= 0.05).any():
            continue
        err = np.linalg.norm(Xc[:, :2] / Xc[:, 2:3] - norm[rows], axis=1) * f0
        if np.median(err) > cfg.max_start_px:
            continue
        points[tid] = Xw
    return points


def run(tracks_path: str, dump: str, start_path: str, out_path: str, cfg: Config) -> None:
    tic = time.time()
    obs, cam, fr, imu, start, kept = load(tracks_path, dump, start_path, cfg.every)
    n = len(fr)
    t = fr[:, 0]
    f0 = float(np.median(cam[:, 2]))
    frame_of = obs[:, 0].astype(int)
    norm = np.column_stack([(obs[:, 2] - cam[frame_of, 4]) / cam[frame_of, 2],
                            (obs[:, 3] - cam[frame_of, 5]) / cam[frame_of, 3]])
    ids = obs[:, 1].astype(int)
    order = np.argsort(ids, kind="stable")
    cuts = np.flatnonzero(np.diff(ids[order])) + 1
    obs_by_track = {int(ids[g[0]]): g for g in np.split(order, cuts)}
    depth = None
    if cfg.depth:
        truth = np.load(cfg.depth)
        assert len(truth["z"]) == len(kept)
        back = np.empty(len(kept), dtype=int)   # depth_truth sorts the observations by frame, stably
        back[np.argsort(np.loadtxt(tracks_path, delimiter=",", skiprows=1, usecols=0), kind="stable")] = np.arange(len(kept))
        depth = truth["z"][back][kept]
    sigma_f = np.ones(n) if cfg.frame_sigma is None else cfg.frame_sigma

    p, R = start_poses(t, start)
    p, R = level(p, R, t, imu)
    dt = np.gradient(t)
    v = np.gradient(p, axis=0) / dt[:, None]

    rate = 1.0 / np.median(np.diff(imu[:, 0]))
    loosen = [float(x) for x in cfg.loosen.split(",") if x]
    bias_of = np.zeros(n, dtype=int) if cfg.bias_every <= 0 else ((t - t[0]) / cfg.bias_every).astype(int)
    K = gtsam.Cal3_S2(f0, f0, 0.0, 0.0, 0.0)
    bias = {b: gtsam.imuBias.ConstantBias() for b in np.unique(bias_of)}

    for rnd in range(cfg.rounds):
        f = loosen[rnd] if rnd < len(loosen) else 1.0
        params = gtsam.PreintegrationParams.MakeSharedU(9.81)
        params.setAccelerometerCovariance(np.eye(3) * (f * cfg.accel_sigma) ** 2 / rate)
        params.setGyroscopeCovariance(np.eye(3) * (f * cfg.gyro_sigma) ** 2 / rate)
        params.setIntegrationCovariance(np.eye(3) * 1e-8)
        pims = [preintegrate(imu, t[k], t[k + 1], params) for k in range(n - 1)]
        points = choose_tracks(obs_by_track, frame_of, norm, p, R, cfg, f0) if cfg.vision else {}
        graph = gtsam.NonlinearFactorGraph()
        values = gtsam.Values()
        for k in range(n):
            values.insert(X(k), gtsam.Pose3(gtsam.Rot3(R[k]), p[k]))
            values.insert(V(k), v[k])
        for b, val in bias.items():
            values.insert(B(int(b)), val)
        graph.add(gtsam.PriorFactorPose3(X(0), gtsam.Pose3(gtsam.Rot3(R[0]), p[0]),
                                         gtsam.noiseModel.Diagonal.Sigmas(np.array([0.3, 0.3, 1e-4, 1e-4, 1e-4, 1e-4]))))
        graph.add(gtsam.PriorFactorConstantBias(B(0), gtsam.imuBias.ConstantBias(), gtsam.noiseModel.Diagonal.Sigmas(
            np.array([cfg.accel_bias_sigma] * 3 + [cfg.gyro_bias_sigma] * 3))))
        for b in sorted(bias)[1:]:
            walk = np.sqrt(cfg.bias_every)
            graph.add(gtsam.BetweenFactorConstantBias(B(int(b) - 1), B(int(b)), gtsam.imuBias.ConstantBias(),
                      gtsam.noiseModel.Diagonal.Sigmas(np.array([cfg.accel_bias_walk * walk] * 3 + [cfg.gyro_bias_walk * walk] * 3))))
        imu_graph = gtsam.NonlinearFactorGraph()
        for k in range(n - 1):
            imu_graph.add(gtsam.ImuFactor(X(k), V(k), X(k + 1), V(k + 1), B(int(bias_of[k])), pims[k]))
        graph.push_back(imu_graph)
        huber = gtsam.noiseModel.mEstimator.Huber.Create(cfg.huber)
        models = {}
        used = 0
        depths = 0
        for tid, Xw in points.items():
            values.insert(L(tid), Xw)
            for r in obs_by_track[tid]:
                k = int(frame_of[r])
                s = cfg.pixel_sigma * float(sigma_f[k])
                if s not in models:
                    models[s] = gtsam.noiseModel.Robust.Create(huber, gtsam.noiseModel.Isotropic.Sigma(2, s))
                graph.add(gtsam.GenericProjectionFactorCal3_S2(norm[r] * f0, models[s], X(k), L(tid), K))
                used += 1
                if depth is not None and np.isfinite(depth[r]):
                    rng = depth[r] * np.sqrt(1 + norm[r] @ norm[r])
                    graph.add(gtsam.RangeFactor3D(X(k), L(tid), rng, gtsam.noiseModel.Robust.Create(
                        huber, gtsam.noiseModel.Isotropic.Sigma(1, cfg.depth_floor + cfg.depth_sigma * rng))))
                    depths += 1
        lm = gtsam.LevenbergMarquardtParams()
        lm.setMaxIterations(cfg.iterations)
        lm.setRelativeErrorTol(1e-5)
        opt = gtsam.LevenbergMarquardtOptimizer(graph, values, lm)
        e0 = graph.error(values)
        result = opt.optimize()
        for k in range(n):
            pose = result.atPose3(X(k))
            R[k], p[k] = pose.rotation().matrix(), pose.translation()
            v[k] = result.atVector(V(k))
        bias = {b: result.atConstantBias(B(int(b))) for b in bias}
        b0 = bias[0]
        print(f"round {rnd}: {len(points)} points, {used} observations, {depths} depths; error {e0:.0f} -> {graph.error(result):.0f} "
              f"in {opt.iterations()} iterations; bias accel {np.round(b0.accelerometer(), 3)} gyro {np.round(b0.gyroscope(), 4)}; "
              f"IMU part {imu_graph.error(values):.0f} -> {imu_graph.error(result):.0f} ({n - 1} factors); {time.time() - tic:.0f} s", flush=True)
    q = Rotation.from_matrix(R).as_quat()
    np.savetxt(out_path, np.column_stack([np.round(t * 1e9), p, q]), fmt="%.0f %.7f %.7f %.7f %.7f %.7f %.7f %.7f")


if __name__ == "__main__":
    cfg = Config()
    for a in sys.argv[5:]:
        name, value = a.split("=", 1)
        kind = type(getattr(cfg, name))
        setattr(cfg, name, value if kind is str else (value not in ("0", "false")) if kind is bool else kind(float(value)))
    if cfg.weights:
        cfg.frame_sigma = np.loadtxt(cfg.weights)[::cfg.every]   # one factor per frame of the pass
    run(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], cfg)
