"""The calibration a VIO run needs, with a record of where every number came from."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from .camera import DEFAULT_READOUT_S, R_IMU_CAM_REAR, Pinhole, intrinsics_from_metadata
from .recording import Recording
from .video import VideoInfo

# Continuous-time IMU noise that works for consumer phones (MARS Logger wiki, OKVIS units:
# rad/s/sqrt(Hz), m/s^2/sqrt(Hz), rad/s^2/sqrt(Hz), m/s^3/sqrt(Hz)). Deliberately inflated
# relative to datasheets, as Kalibr recommends for low-cost sensors.
PHONE_IMU_NOISE = {"gyro_noise": 2.4e-3, "accel_noise": 1.6e-2,
                   "gyro_walk": 2.0e-5, "accel_walk": 5.5e-5}


@dataclass
class Calibration:
    camera: Pinhole
    distortion: list[float]  # k1 k2 p1 p2 (radtan)
    R_imu_cam: list[list[float]]
    t_imu_cam: list[float]
    td_s: float  # t_imu = t_frame_stamp + td, for the centre row at mid exposure
    readout_s: float
    imu_rate_hz: float
    imu_noise: dict[str, float]
    provenance: dict[str, str] = field(default_factory=dict)
    # Direction the shutter sweeps (+v: top to bottom rows); None when unknown.
    readout_axis: str | None = None
    gyro_bias: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])  # rad/s, IMU frame

    def to_json(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), indent=2))

    @staticmethod
    def from_json(path: Path) -> Calibration:
        d = json.loads(Path(path).read_text())
        d["camera"] = Pinhole(**d["camera"])
        return Calibration(**d)


def default_calibration(rec: Recording, info: VideoInfo) -> Calibration:
    """Best calibration available without any calibration procedure: a calibration that came
    with the data (Recording.lens_distortion, R_imu_cam, t_imu_cam) where there is one."""
    cam = intrinsics_from_metadata(rec, info)
    prov = {"camera": cam.source, "distortion": "assumed zero",
            "R_imu_cam": "nominal rear-camera mounting", "t_imu_cam": "assumed zero (< 10 cm)",
            "imu_noise": "generic phone values (MARS Logger wiki)"}
    readout = rec.median_or_none("readout_ns")
    if readout and readout > 0:
        readout_s, prov["readout_s"] = readout * 1e-9, "camera metadata"
        # Logged readout comes from Android's camera API, whose frames are sensor-oriented.
        axis = "+v"
    else:
        readout_s, prov["readout_s"] = DEFAULT_READOUT_S, "default (not reported by platform)"
        axis = None
    exposure = rec.median_or_none("exposure_ns") or 0.0
    if rec.frame_time_reference == "exposure_start":
        td = 0.5 * exposure * 1e-9 + 0.5 * readout_s
        prov["td_s"] = "frame stamp is start of exposure: + exposure/2 + readout/2"
    else:
        td, prov["td_s"] = 0.0, "assumed zero (stamp reference unknown)"
    dt = np.diff(rec.imu_t_ns)
    rate = 1e9 / float(np.median(dt[dt > 0]))
    distortion, R_imu_cam, t_imu_cam = [0.0, 0.0, 0.0, 0.0], R_IMU_CAM_REAR, np.zeros(3)
    if rec.lens_distortion is not None:
        distortion = [float(x) for x in rec.lens_distortion]
        prov["distortion"] = rec.calibration_source or "came with the data"
    if rec.R_imu_cam is not None:
        R_imu_cam = np.asarray(rec.R_imu_cam, float)
        prov["R_imu_cam"] = rec.calibration_source or "came with the data"
    if rec.t_imu_cam is not None:
        t_imu_cam = np.asarray(rec.t_imu_cam, float)
        prov["t_imu_cam"] = rec.calibration_source or "came with the data"
    return Calibration(camera=cam, distortion=distortion,
                       R_imu_cam=R_imu_cam.tolist(), t_imu_cam=t_imu_cam.tolist(), td_s=td,
                       readout_s=readout_s, imu_rate_hz=rate, imu_noise=dict(PHONE_IMU_NOISE),
                       provenance=prov, readout_axis=axis)
