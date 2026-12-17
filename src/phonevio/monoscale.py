"""Metric scale for a monocular trajectory from the accelerometer (loosely coupled).

A camera alone recovers the trajectory only up to an unknown scale s (VAMR L08, L13). The
accelerometer measures specific force f = R_iw (a_w - g_w). Rotated into the visual world
frame with the trajectory's own orientation and the camera-IMU rotation, and integrated twice
over a short window starting at t0 (the closed-form idea of Martinelli, VAMR L13):

    s * (p(t) - p(t0)) - v0 * (t - t0) - 1/2 g_w (t - t0)^2 = D(t),
    D(t) = double integral of R_wi f from t0 to t

which is linear in the scale s, the gravity vector g_w and one start velocity v0 per window.
Integrating the IMU, instead of differentiating the visual trajectory twice, keeps the visual
noise from being amplified (which would bias s towards zero). The fit is repeated with
|g_w| fixed to 9.81 m/s^2. The accelerometer bias (about 0.1 m/s^2 on phones) is neglected:
with little rotation it is almost indistinguishable from gravity.

This is the "loosely coupled" approach of VAMR L13 (vision and IMU as separate black boxes):
inferior to tight coupling, so it is only used when monocular-inertial ORB-SLAM3 failed and the
monocular trajectory would otherwise have no unit at all. Monocular SLAM also drifts in scale,
so the two halves of the recording are fitted separately as a check; how far the free fit's
|g_w| is from 9.81 m/s^2 is a second one.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation, Slerp

G = 9.81


@dataclass
class ScaleEstimate:
    scale: float  # metres per trajectory unit
    gravity_free_norm: float  # |g| from the unconstrained fit, should be ~9.81
    scale_halves: tuple[float, float]  # from the first and second half
    residual_rms: float  # m, position residual per window
    n_windows: int
    trustworthy: bool
    reason: str = ""


@dataclass
class _Window:
    dt: np.ndarray  # (k,) time since window start
    dp: np.ndarray  # (k, 3) visual displacement, trajectory units
    D: np.ndarray  # (k, 3) double-integrated world specific force, m


def _load_tum(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    d = np.loadtxt(path, ndmin=2)
    # After a tracking loss ORB-SLAM3 starts a new map and can write a frame twice; keep
    # only rows whose time is later than every row before.
    if len(d) > 1:
        d = d[np.r_[True, d[1:, 0] > np.maximum.accumulate(d[:-1, 0])]]
    return d[:, 0] * 1e-9, d[:, 1:4], d[:, 4:8]  # t [s], p, q (x y z w)


def _load_imu(euroc: Path) -> tuple[np.ndarray, np.ndarray]:
    d = np.loadtxt(Path(euroc) / "mav0" / "imu0" / "data.csv", delimiter=",", comments="#",
                   ndmin=2)
    return d[:, 0] * 1e-9, d[:, 4:7]


def _segments(t: np.ndarray, max_gap: float) -> list[tuple[int, int]]:
    """Index ranges without tracking gaps."""
    cuts = np.flatnonzero(np.diff(t) > max_gap) + 1
    edges = np.r_[0, cuts, len(t)]
    return [(int(a), int(b)) for a, b in pairwise(edges)]


def _windows(t, p, q, t_imu, f_imu, R_imu_cam, length_s, step_s, rate=100.0) -> list[_Window]:
    out = []
    R_ci = np.asarray(R_imu_cam).T
    for a, b in _segments(t, max_gap=0.25):
        if t[b - 1] - t[a] < length_s:
            continue
        slerp = Slerp(t[a:b], Rotation.from_quat(q[a:b]))
        for t0 in np.arange(t[a], t[b - 1] - length_s, step_s):
            grid = np.arange(t0, t0 + length_s, 1.0 / rate)
            P = np.stack([np.interp(grid, t[a:b], p[a:b, k]) for k in range(3)], axis=1)
            R_wi = slerp(grid).as_matrix() @ R_ci[None]
            F = np.stack([np.interp(grid, t_imu, f_imu[:, k]) for k in range(3)], axis=1)
            fw = np.einsum("nij,nj->ni", R_wi, F)
            V = cumulative_trapezoid(fw, grid, axis=0, initial=0)
            D = cumulative_trapezoid(V, grid, axis=0, initial=0)
            sub = slice(5, None, 5)  # every 50 ms, skipping t0 itself
            out.append(_Window(dt=(grid - t0)[sub], dp=(P - P[0])[sub], D=D[sub]))
    return out


def _system(wins: list[_Window]):
    """Linear system A x = y with x = [s, g (3), v0 of each window (3 each)]."""
    n_rows = sum(3 * len(w.dt) for w in wins)
    A = np.zeros((n_rows, 4 + 3 * len(wins)))
    y = np.zeros(n_rows)
    r = 0
    for j, w in enumerate(wins):
        k = len(w.dt)
        for ax in range(3):
            rows = slice(r + ax, r + 3 * k, 3)
            A[rows, 0] = w.dp[:, ax]
            A[rows, 1 + ax] = -0.5 * w.dt**2
            A[rows, 4 + 3 * j + ax] = -w.dt
            y[rows] = w.D[:, ax]
        r += 3 * k
    return A, y


def _fit(wins: list[_Window]) -> tuple[float, float, float]:
    """(scale with |g| fixed, |g| of the free fit, rms residual [m])."""
    A, y = _system(wins)
    x, *_ = np.linalg.lstsq(A, y, rcond=None)
    g_free = float(np.linalg.norm(x[1:4]))
    g_dir = x[1:4] / max(g_free, 1e-9)
    th0 = [np.arccos(np.clip(g_dir[2], -1, 1)), np.arctan2(g_dir[1], g_dir[0])]
    rest = np.c_[A[:, :1], A[:, 4:]]

    def res(z):
        th, ph = z[0], z[1]
        g = G * np.array([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)])
        return rest @ z[2:] + A[:, 1:4] @ g - y

    sol = least_squares(res, np.r_[th0, x[0], x[4:]], loss="soft_l1", f_scale=0.05)
    return float(sol.x[2]), g_free, float(np.sqrt(np.mean(sol.fun**2)))


def estimate_scale(traj: Path, euroc: Path, R_imu_cam, window_s: float = 2.0,
                   step_s: float = 1.0) -> ScaleEstimate | None:
    t, p, q = _load_tum(traj)
    t_imu, f_imu = _load_imu(euroc)
    wins = _windows(t, p, q, t_imu, f_imu, R_imu_cam, window_s, step_s)
    if len(wins) < 6:
        return None
    s, g_free, rms = _fit(wins)
    half = len(wins) // 2
    halves = (_fit(wins[:half])[0], _fit(wins[half:])[0])
    reasons = []
    if not s > 0:
        reasons.append("negative scale")
    if abs(g_free - G) > 0.15 * G:
        reasons.append(f"free-fit gravity {g_free:.1f} m/s^2 instead of 9.8")
    if s > 0 and abs(halves[0] - halves[1]) > 0.25 * s:
        reasons.append(f"halves disagree ({halves[0]:.3f} vs {halves[1]:.3f}): the monocular "
                       "trajectory drifts in scale")
    return ScaleEstimate(scale=s, gravity_free_norm=g_free, scale_halves=halves,
                         residual_rms=rms, n_windows=len(wins), trustworthy=not reasons,
                         reason="; ".join(reasons))


def write_scaled(traj: Path, out: Path, scale: float) -> None:
    """Copy of a TUM trajectory with positions multiplied by scale. The timestamp column is
    copied as text: nanosecond stamps do not survive a round trip through float64."""
    lines = []
    for line in Path(traj).read_text().splitlines():
        tok = line.split()
        if len(tok) < 8 or line.startswith("#"):
            continue
        xyz = [f"{float(v) * scale:.9f}" for v in tok[1:4]]
        lines.append(" ".join([tok[0], *xyz, *tok[4:]]))
    Path(out).write_text("\n".join(lines) + "\n")
