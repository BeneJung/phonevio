"""Radial lens distortion from the gyroscope, without a calibration target.

When the camera only rotates between two frames, the gyro (with the time offset, camera-IMU
rotation and bias from the self-calibration) predicts exactly where every feature must move:
f2 = R f1 for the undistorted bearing vectors f. With the wrong distortion model, features
far from the centre miss that prediction systematically. So the radial coefficients k1, k2 of
the radial-tangential model (VAMR L02; tangential terms are negligible, L02) are fitted to
minimise the gyro-predicted motion error over the frame pairs that the self-calibration found
to be rotation-only. Each feature's time includes its rolling-shutter row offset.

The coefficients k1 and k2 are strongly correlated, so the result is reported as what matters
for the VIO: how far a point at the image corner moves due to distortion, in pixels.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from .gyro_visual import GyroIntegral, VisualMotion


@dataclass
class DistortionEstimate:
    k1: float
    k2: float
    corner_shift_px: float  # radial displacement at the image corner, at the working size
    corner_shift_halves_px: tuple[float, float]
    cost_gain: float  # relative reduction of the robust cost vs. no distortion
    n_obs: int
    corner_coverage: float  # share of observations in the outer part of the image
    significant: bool  # clearly different from zero and consistent between halves
    work_size: tuple[int, int]


def corner_shift(k1: float, k2: float, K: np.ndarray, size: tuple[int, int]) -> float:
    """Radial displacement [px] that distortion causes at the image corner."""
    w, h = size
    r = np.hypot(max(K[0, 2], w - 1 - K[0, 2]) / K[0, 0], max(K[1, 2], h - 1 - K[1, 2]) / K[1, 1])
    return float(np.sqrt(K[0, 0] * K[1, 1]) * r * (k1 * r**2 + k2 * r**4))


def undistort_normalized(xd: np.ndarray, k1: float, k2: float, iters: int = 20) -> np.ndarray:
    """Invert x_d = x (1 + k1 r^2 + k2 r^4) by fixed-point iteration (radial model only)."""
    x = xd.copy()
    for _ in range(iters):
        r2 = np.sum(x * x, axis=1, keepdims=True)
        x = xd / (1.0 + k1 * r2 + k2 * r2 * r2)
    return x


def _fit(px1, px2, rot, K, w, f_px, x0=(0.0, 0.0), fit_k2=False):
    Kinv = np.linalg.inv(K)
    xd1 = (np.c_[px1, np.ones(len(px1))] @ Kinv.T)[:, :2]
    xd2 = (np.c_[px2, np.ones(len(px2))] @ Kinv.T)[:, :2]

    def bearings(xd, k):
        h = np.c_[undistort_normalized(xd, k[0], k[1]), np.ones(len(xd))]
        return h / np.linalg.norm(h, axis=1, keepdims=True)

    def res(k):
        return ((bearings(xd2, k) - rot.apply(bearings(xd1, k))) * w).ravel()

    kw = {"loss": "soft_l1", "f_scale": 1.5 / f_px}
    cost0 = least_squares(lambda q: res([0.0, 0.0]), [0.0], **kw).cost  # no distortion
    if fit_k2:
        r = least_squares(res, list(x0), bounds=([-0.6, -0.6], [0.6, 0.6]), **kw)
        k = r.x
    else:  # k1 only: k1 and k2 are strongly correlated, one term suffices for most lenses
        r = least_squares(lambda q: res([q[0], 0.0]), [x0[0]], bounds=([-0.6], [0.6]), **kw)
        k = np.array([r.x[0], 0.0])
    return k, (1.0 - r.cost / cost0) if cost0 > 0 else 0.0


def estimate_distortion(vm: VisualMotion, gi: GyroIntegral, R_imu_cam: np.ndarray,
                        gyro_bias: np.ndarray, td_center: float, readout_s: float = 0.0,
                        readout_axis: str | None = "+v",
                        max_obs: int = 15000, max_parallax_px: float = 0.5,
                        fit_k2: bool = False) -> DistortionEstimate | None:
    if len(vm.obs_pair) == 0 or vm.work_size == (0, 0):
        return None
    # Only pairs that are rotation-only: forward motion makes features flow radially out of the
    # image centre, which looks exactly like a change of radial distortion.
    still = vm.pair_rot & (vm.pair_parallax_px < max_parallax_px)
    use = still[vm.obs_pair]
    if use.sum() < 1000:
        return None
    idx = np.flatnonzero(use)
    if len(idx) > max_obs:
        idx = np.sort(np.random.default_rng(0).choice(idx, max_obs, replace=False))
    wdt, hgt = vm.work_size
    K = vm.work_K
    px1 = np.c_[vm.obs_col1[idx] * wdt - 0.5, vm.obs_row1[idx] * hgt - 0.5]
    px2 = np.c_[vm.obs_col2[idx] * wdt - 0.5, vm.obs_row2[idx] * hgt - 0.5]

    # Time of each observation, including its rolling-shutter row (or column) offset.
    axis = (readout_axis or "+v")[-1]
    sign = -1.0 if (readout_axis or "+").startswith("-") else 1.0
    x1 = vm.obs_row1[idx] if axis == "v" else vm.obs_col1[idx]
    x2 = vm.obs_row2[idx] if axis == "v" else vm.obs_col2[idx]
    pair = vm.obs_pair[idx]
    t1 = vm.t_a[pair] + td_center + (x1 - 0.5) * sign * readout_s
    t2 = vm.t_b[pair] + td_center + (x2 - 0.5) * sign * readout_s
    theta = (gi.at(t2) - gi.at(t1) - gyro_bias * (t2 - t1)[:, None]) @ np.asarray(R_imu_cam)
    rot = Rotation.from_rotvec(-theta)  # camera-1 bearings -> camera-2 bearings
    w = np.ones((len(idx), 1))

    (k1, k2), gain = _fit(px1, px2, rot, K, w, vm.focal_px, fit_k2=fit_k2)
    shift = corner_shift(k1, k2, K, (wdt, hgt))
    halves = []
    first = pair < np.median(pair)
    for m in (first, ~first):
        (a, b), _ = _fit(px1[m], px2[m], Rotation.from_rotvec(-theta[m]), K, w[m], vm.focal_px,
                         x0=(k1, k2), fit_k2=fit_k2)
        halves.append(corner_shift(a, b, K, (wdt, hgt)))
    # Observations in the outer third of the radius are the ones that constrain distortion.
    r_img = np.hypot((px1[:, 0] - K[0, 2]) / (wdt / 2), (px1[:, 1] - K[1, 2]) / (hgt / 2))
    coverage = float(np.mean(r_img > 0.66 * np.sqrt(2)))
    significant = (abs(shift) > 1.0 and gain > 0.01
                   and abs(halves[0] - halves[1]) < 0.5 * abs(shift) + 0.5)
    return DistortionEstimate(k1=float(k1), k2=float(k2), corner_shift_px=shift,
                              corner_shift_halves_px=(halves[0], halves[1]), cost_gain=gain,
                              n_obs=len(idx), corner_coverage=coverage, significant=significant,
                              work_size=(wdt, hgt))


def estimate_for(rec, vm: VisualMotion, res) -> DistortionEstimate | None:
    """Run the estimate with the values of a SelfCalibResult."""
    gi = GyroIntegral((rec.imu_t_ns - vm.t0_ns) * 1e-9, rec.gyro)
    R = res.R_imu_cam_snapped if res.snap_angle_deg < 8.0 else res.R_imu_cam
    readout = res.readout_s if res.readout_observable and res.readout_s else 0.0
    return estimate_distortion(vm, gi, R, res.gyro_bias, res.td_s, readout, res.readout_axis)
