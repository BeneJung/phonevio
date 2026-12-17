"""Synthetic MARS-Logger-style recording with known ground truth.

A camera rotates in front of a distant textured plane (no translation). Rolling shutter is
rendered exactly: every image row is taken at its own time. Used to test the importer, the
checks and the self-calibration without a phone.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

from .camera import R_IMU_CAM_REAR


@dataclass
class SimConfig:
    duration_s: float = 20.0
    fps: float = 30.0
    imu_rate: float = 200.0
    width: int = 640
    height: int = 480
    fx: float = 500.0
    td_s: float = 0.012  # t_imu = t_cam_stamp + td for the first image row
    readout_s: float = 0.020
    gyro_noise: float = 0.002
    gyro_bias: tuple[float, float, float] = (0.01, -0.02, 0.005)
    amplitude_rad: float = 0.12
    k1: float = 0.0  # radial distortion of the rendered images (radial-tangential model)
    seed: int = 1


def _texture(rng: np.random.Generator, size: int = 2400) -> np.ndarray:
    img = np.zeros((size, size), np.float32)
    for cells in (8, 24, 80, 240):  # multi-scale blocks -> corners at every scale
        small = rng.random((cells, cells)).astype(np.float32)
        img += cv2.resize(small, (size, size), interpolation=cv2.INTER_NEAREST)
    img = cv2.GaussianBlur(img / 4.0, (0, 0), 1.2)
    return np.clip(img * 255, 0, 255).astype(np.uint8)


class _Motion:
    def __init__(self, cfg: SimConfig, rng: np.random.Generator):
        self.freq = rng.uniform(0.3, 1.6, size=(3, 3))
        self.phase = rng.uniform(0, 2 * np.pi, size=(3, 3))
        self.amp = cfg.amplitude_rad * rng.uniform(0.3, 1.0, size=(3, 3)) / 3 * 1.8
        self.amp[2] *= 0.6  # a bit less roll

    def rotvec(self, t: np.ndarray) -> np.ndarray:
        t = np.asarray(t, dtype=np.float64)[..., None, None]
        return np.sum(self.amp * np.sin(2 * np.pi * self.freq * t + self.phase), axis=-1)

    def R_wc(self, t: np.ndarray) -> Rotation:
        return Rotation.from_rotvec(self.rotvec(np.atleast_1d(t)))

    def omega_cam(self, t: np.ndarray, h: float = 1e-4) -> np.ndarray:
        """Body angular velocity in the camera frame: R_wc' = R_wc [w]x."""
        d = self.R_wc(t - h).inv() * self.R_wc(t + h)
        return d.as_rotvec() / (2 * h)


def simulate(out_dir: Path, cfg: SimConfig | None = None) -> dict:
    cfg = cfg or SimConfig()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(cfg.seed)
    tex = _texture(rng)
    f_tex, c_tex = 1100.0, (tex.shape[0] - 1) / 2
    motion = _Motion(cfg, rng)
    W, H = cfg.width, cfg.height
    cx, cy = (W - 1) / 2, (H - 1) / 2

    t_boot = 1000.0  # timestamps are "time since boot"
    n = int(cfg.duration_s * cfg.fps)
    t_first_row = 0.5 + np.arange(n) / cfg.fps  # true time of the first row of each frame
    stamp_ns = np.round((t_boot + t_first_row - cfg.td_s) * 1e9).astype(np.int64)

    u, v = np.meshgrid(np.arange(W, dtype=np.float64), np.arange(H, dtype=np.float64))
    xd = np.stack([(u - cx) / cfg.fx, (v - cy) / cfg.fx], axis=-1).reshape(-1, 2)
    if cfg.k1:  # each distorted pixel looks along the ray of its undistorted position
        from .selfcalib.distortion import undistort_normalized
        xd = undistort_normalized(xd, cfg.k1, 0.0)
    rays = np.concatenate([xd, np.ones((len(xd), 1))], axis=1).reshape(H, W, 3)
    # mp4v works with OpenCV's FFmpeg backend (Linux); the macOS wheels of OpenCV 5 only
    # write mp4 through AVFoundation, which needs avc1 (H.264).
    for codec in ("mp4v", "avc1"):
        writer = cv2.VideoWriter(str(out_dir / "movie.mp4"), cv2.VideoWriter_fourcc(*codec),
                                 cfg.fps, (W, H), isColor=False)
        if writer.isOpened():
            break
    else:
        raise OSError("OpenCV cannot write mp4 on this machine.")
    row_frac = (np.arange(H) + 0.5) / H
    for i in range(n):
        R_rows = motion.R_wc(t_first_row[i] + row_frac * cfg.readout_s).as_matrix()  # (H,3,3)
        d = np.einsum("hij,hwj->hwi", R_rows, rays)
        mx = (f_tex * d[..., 0] / d[..., 2] + c_tex).astype(np.float32)
        my = (f_tex * d[..., 1] / d[..., 2] + c_tex).astype(np.float32)
        writer.write(cv2.remap(tex, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT))
    writer.release()

    t_imu = np.arange(0.0, cfg.duration_s + 1.0, 1.0 / cfg.imu_rate)
    t_imu = t_imu + rng.normal(0, 1e-4, len(t_imu))
    t_imu.sort()
    R_ic = R_IMU_CAM_REAR
    gyro = motion.omega_cam(t_imu) @ R_ic.T + np.array(cfg.gyro_bias)
    gyro += rng.normal(0, cfg.gyro_noise, gyro.shape)
    f_world = np.array([0.0, -9.81, 0.0])  # specific force at rest; camera y axis points down
    accel = motion.R_wc(t_imu).inv().apply(f_world) @ R_ic.T + rng.normal(0, 0.02, gyro.shape)
    imu_ns = np.round((t_boot + t_imu) * 1e9).astype(np.int64)

    with open(out_dir / "gyro_accel.csv", "w") as fh:
        fh.write("Timestamp[nanosec], gx[rad/s], gy[rad/s], gz[rad/s], ax[m/s^2], ay[m/s^2], "
                 "az[m/s^2]\n")
        fh.writelines(f"{ts},{g[0]:.8f},{g[1]:.8f},{g[2]:.8f},{a[0]:.6f},{a[1]:.6f},{a[2]:.6f}\n" for ts, g, a in zip(imu_ns, gyro, accel))
    with open(out_dir / "frame_timestamps.txt", "w") as fh:
        fh.write("Frame timestamp[nanosec]\n")
        fh.writelines(f"{ts}\n" for ts in stamp_ns)
    with open(out_dir / "movie_metadata.csv", "w") as fh:
        fh.write("Timestamp[nanosec],fx[px],fy[px],Frame No.,Exposure time[nanosec],"
                 "Sensor frame duration[nanosec],Frame readout time[nanosec],ISO,Focal length,"
                 "Focus distance,AF mode\n")
        fh.writelines(f"{ts},{cfg.fx},{cfg.fx},{k},1000000,{int(1e9 / cfg.fps)},"
                     f"{int(cfg.readout_s * 1e9)},100,4.0,0.5,0\n" for k, ts in enumerate(stamp_ns))
    (out_dir / "edge_epochs.txt").write_text(
        "#Camera frame timestamp source according to CameraCharacteristics.SENSOR_INFO_"
        "TIMESTAMP_SOURCE is SENSOR_INFO_TIMESTAMP_SOURCE_REALTIME.\n1\t1\t0\n2\t2\t0\n")
    truth = {"config": asdict(cfg), "R_imu_cam": R_ic.tolist(),
             "td_center_row_s": cfg.td_s + cfg.readout_s / 2}
    (out_dir / "sim_truth.json").write_text(json.dumps(truth, indent=2))
    return truth
