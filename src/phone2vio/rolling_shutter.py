"""Rolling-shutter correction with the gyro: turn every image into a global-shutter image.

A rolling shutter exposes image rows one after the other; row x in [0, 1] (along the sweep
direction) is taken at  t_c + (x - 0.5) * readout,  where t_c is the time of the centre row
on the IMU clock (frame stamp + td). For a distant point seen by a rotating camera, the ray
observed at time t and the ray it would have at t_c are related by

    ray(t_c) = Exp(Theta) ray(t),   Theta = R_cam_imu (G(t) - G(t_c)),

with G the integrated gyro (same model as the self-calibration). Each output pixel is a
ray at t_c; its source in the recorded image is  Exp(-Theta(x)) ray,  where x is the
position of that source pixel, so the source position is found by fixed-point iteration.

Only rotation is undone: translation during the ~20-30 ms readout is small for a handheld
phone compared with the scene depth. The pixel maps are smooth, so they are computed on a
coarse grid and interpolated, which keeps the cost at a few milliseconds per frame.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .camera import Pinhole

GRID_PX = 8  # spacing of the coarse grid the pixel maps are computed on
ITERATIONS = 2  # fixed-point steps for the source row; the second changes < 0.05 px


def _rodrigues(theta: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Rotate vectors v (..., 3) by rotation vectors theta (..., 3)."""
    ang = np.linalg.norm(theta, axis=-1, keepdims=True)
    k = np.divide(theta, ang, out=np.zeros_like(theta), where=ang > 1e-12)
    c, s = np.cos(ang), np.sin(ang)
    return v * c + np.cross(k, v) * s + k * np.sum(k * v, axis=-1, keepdims=True) * (1 - c)


def _distort(xn: np.ndarray, k1: float, k2: float) -> np.ndarray:
    r2 = np.sum(xn * xn, axis=-1, keepdims=True)
    return xn * (1 + k1 * r2 + k2 * r2 * r2)


@dataclass
class RollingShutterCorrector:
    """Pixel maps for one camera; call `correct(img, t_c)` per frame."""

    cam: Pinhole
    readout_s: float
    axis: str  # "+v", "-v", "+u", "-u": direction the shutter sweeps
    gyro_t_s: np.ndarray  # IMU times on the same clock as t_c [s]
    gyro: np.ndarray  # (N, 3) rad/s, IMU frame
    R_imu_cam: np.ndarray
    gyro_bias: np.ndarray | None = None
    k1: float = 0.0
    k2: float = 0.0

    def __post_init__(self):
        if self.axis not in ("+v", "-v", "+u", "-u"):
            raise ValueError(f"Unknown readout axis {self.axis!r}")
        keep = np.r_[True, np.diff(self.gyro_t_s) > 0]
        t, g = self.gyro_t_s[keep], np.asarray(self.gyro, float)[keep]
        if self.gyro_bias is not None:
            g = g - np.asarray(self.gyro_bias, float)
        g_cam = g @ np.asarray(self.R_imu_cam, float)  # = (R_cam_imu g^T)^T
        dt = np.diff(t)[:, None]
        self._t = t
        self._G = np.vstack([np.zeros(3), np.cumsum(0.5 * (g_cam[1:] + g_cam[:-1]) * dt, 0)])
        W, H = self.cam.width, self.cam.height
        # Uniform grid that reaches past the last pixel, so lookup is plain bilinear.
        gu = np.arange(0, W - 1 + GRID_PX, GRID_PX, dtype=float)
        gv = np.arange(0, H - 1 + GRID_PX, GRID_PX, dtype=float)
        self._gu, self._gv = np.meshgrid(gu, gv)
        u, v = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
        self._iu, self._iv = u / GRID_PX, v / GRID_PX
        uu, vv = self._gu, self._gv
        xn = np.stack([(uu - self.cam.cx) / self.cam.fx, (vv - self.cam.cy) / self.cam.fy], -1)
        if self.k1 or self.k2:
            from .selfcalib.distortion import undistort_normalized
            xn = undistort_normalized(xn.reshape(-1, 2), self.k1, self.k2).reshape(xn.shape)
        self._rays = np.concatenate([xn, np.ones(xn.shape[:-1] + (1,))], -1)
        self._sign = -1.0 if self.axis.startswith("-") else 1.0
        self._along_v = self.axis.endswith("v")

    def _G_at(self, tq: np.ndarray) -> np.ndarray:
        return np.stack([np.interp(tq, self._t, self._G[:, k]) for k in range(3)], -1)

    def covered(self, t_c: float) -> bool:
        half = 0.5 * abs(self.readout_s) + 1e-3
        return self._t[0] <= t_c - half and t_c + half <= self._t[-1]

    def maps(self, t_c: float, t_ref: float | None = None) -> tuple[np.ndarray, np.ndarray]:
        """Full-resolution remap maps (float32) for the frame whose centre row is at t_c.

        The output is a global-shutter image at t_ref (default: t_c, the time ORB-SLAM3 gets
        as the frame stamp)."""
        size = self.cam.height if self._along_v else self.cam.width
        # Theta is smooth in time: sample it at 33 knots across the readout, interpolate.
        xs = np.linspace(-0.1, 1.1, 33)
        G = self._G_at(t_c + (xs - 0.5) * self._sign * self.readout_s) - self._G_at(
            np.array([t_c if t_ref is None else t_ref]))
        pos = self._gv if self._along_v else self._gu
        x = (pos + 0.5) / size  # start: source row = output row
        for _ in range(ITERATIONS):
            theta = np.stack([np.interp(x, xs, G[:, k]) for k in range(3)], -1)
            r = _rodrigues(-theta, self._rays)
            xn = r[..., :2] / r[..., 2:3]
            if self.k1 or self.k2:
                xn = _distort(xn, self.k1, self.k2)
            su = xn[..., 0] * self.cam.fx + self.cam.cx
            sv = xn[..., 1] * self.cam.fy + self.cam.cy
            x = ((sv if self._along_v else su) + 0.5) / size
        mu = cv2.remap(su.astype(np.float32), self._iu, self._iv, cv2.INTER_LINEAR)
        mv = cv2.remap(sv.astype(np.float32), self._iu, self._iv, cv2.INTER_LINEAR)
        return mu, mv

    def max_shift_px(self, t_c: float) -> float:
        mu, mv = self.maps(t_c)
        u, v = np.meshgrid(np.arange(mu.shape[1]), np.arange(mu.shape[0]))
        return float(np.max(np.hypot(mu - u, mv - v)))

    def correct(self, img: np.ndarray, t_c: float, t_ref: float | None = None) -> np.ndarray:
        mu, mv = self.maps(t_c, t_ref)
        return cv2.remap(img, mu, mv, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
