"""IMU white noise and gyro bias from a segment where the phone lies still.

IMU model (VAMR L13): measurement = truth + bias + white noise; the bias is a slowly varying
random walk and differs every time the IMU is switched on. With the phone at rest, the true
angular velocity is zero and the true specific force is constant (gravity), so over a few
seconds:

* gyro bias          = mean of the gyro samples,
* white-noise density = sample std / sqrt(rate)   (Kalibr IMU noise model, continuous time),

for gyro and accelerometer. The bias random walks need hours of data (Allan variance) and stay
at generic values. Phone IMUs are low-pass filtered by the OS, so the measured densities are
optimistic; they are inflated before use, as Kalibr recommends for low-cost sensors.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .recording import Recording

GYRO_STILL_STD = 0.02  # rad/s: spread of the gyro in a window, well below hand tremor
GYRO_STILL_MEAN = 0.1  # rad/s: |mean| may be a bias, but not more than this
ACC_STILL = 0.08  # m/s^2: spread of |a| in a window
INFLATION = 5.0  # applied to measured densities before they go to the VIO


@dataclass
class StaticEstimate:
    t0_s: float  # segment start, seconds after the first IMU sample
    duration_s: float
    gyro_bias: np.ndarray  # rad/s
    gyro_noise: float  # rad/s/sqrt(Hz), mean over axes, not inflated
    accel_noise: float  # m/s^2/sqrt(Hz)
    rate_hz: float


def find_static_segment(rec: Recording, min_s: float = 2.0,
                        window_s: float = 0.5) -> tuple[int, int] | None:
    """Longest run of IMU samples (index range) where the phone is at rest, or None."""
    t = (rec.imu_t_ns - rec.imu_t_ns[0]) * 1e-9
    if len(t) < 50:
        return None
    rate = 1.0 / float(np.median(np.diff(t)))
    w = max(3, round(window_s * rate))
    kernel = np.ones(w) / w
    pad = lambda x: np.pad(x, (w // 2, w - 1 - w // 2), mode="edge")

    def moving_mean_std(x):
        m = np.convolve(pad(x), kernel, mode="valid")
        sq = np.convolve(pad(x * x), kernel, mode="valid")
        return m, np.sqrt(np.maximum(sq - m * m, 0))

    g_stats = [moving_mean_std(rec.gyro[:, k]) for k in range(3)]
    g_mean = np.linalg.norm(np.stack([m for m, _ in g_stats], axis=1), axis=1)
    g_std = np.linalg.norm(np.stack([s for _, s in g_stats], axis=1), axis=1)
    _, a_std = moving_mean_std(np.linalg.norm(rec.accel, axis=1))
    still = (g_std < GYRO_STILL_STD) & (g_mean < GYRO_STILL_MEAN) & (a_std < ACC_STILL)
    best, start = (0, 0), None
    for i, s in enumerate(np.r_[still, False]):
        if s and start is None:
            start = i
        elif not s and start is not None:
            if i - start > best[1] - best[0]:
                best = (start, i)
            start = None
    i0, i1 = best
    if i1 - i0 < 2 or t[i1 - 1] - t[i0] < min_s:
        return None
    return i0, i1


def estimate_static(rec: Recording, min_s: float = 2.0) -> StaticEstimate | None:
    seg = find_static_segment(rec, min_s)
    if seg is None:
        return None
    i0, i1 = seg
    t = (rec.imu_t_ns[i0:i1] - rec.imu_t_ns[0]) * 1e-9
    rate = 1.0 / float(np.median(np.diff(t)))
    g, a = rec.gyro[i0:i1], rec.accel[i0:i1]
    # Remove slow drift (linear trend) so that only white noise is left in the std.
    def detrended_std(x):
        tt = t - t.mean()
        coef = np.polyfit(tt, x, 1)
        return (x - np.outer(tt, coef[0]) - coef[1]).std(axis=0)
    return StaticEstimate(
        t0_s=float(t[0]), duration_s=float(t[-1] - t[0]), gyro_bias=g.mean(axis=0),
        gyro_noise=float(detrended_std(g).mean() / np.sqrt(rate)),
        accel_noise=float(detrended_std(a).mean() / np.sqrt(rate)), rate_hz=rate,
    )
