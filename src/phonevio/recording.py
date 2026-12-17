"""In-memory description of one phone recording, independent of the app that made it."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np


@dataclass
class Recording:
    """One recording session.

    All timestamps are int64 nanoseconds. After import, ``frame_t_ns`` and ``imu_t_ns`` are
    meant to be on the same clock; `checks` verifies that this is actually the case.
    """

    # "mars-android" | "mars-ios" | "mars-ios-arkit" | "web" | "advio" | "spectacular-rec" |
    # "stray" (Stray Scanner, PhoneVIO with ARKit) | "phonevio-direct" (PhoneVIO with the
    # camera alone, no ARKit)
    source: str
    root: Path
    video: Path
    frame_t_ns: np.ndarray  # (N,) one timestamp per video frame, in video order
    imu_t_ns: np.ndarray  # (M,)
    gyro: np.ndarray  # (M, 3) rad/s, IMU frame
    accel: np.ndarray  # (M, 3) m/s^2, IMU frame, including gravity

    # Per-frame metadata; None when the app does not provide it.
    fx: np.ndarray | None = None
    fy: np.ndarray | None = None
    cx: np.ndarray | None = None
    cy: np.ndarray | None = None
    exposure_ns: np.ndarray | None = None
    readout_ns: np.ndarray | None = None  # rolling shutter skew, first to last row
    focus_distance: np.ndarray | None = None
    iso: np.ndarray | None = None

    # Size the intrinsics refer to (may differ from the video if the app rescales).
    intrinsics_size: tuple[int, int] | None = None  # (width, height)

    # A calibration that came with the data (a public dataset's Kalibr file), for the frames
    # as they are processed; None when the source has none. `calib.default_calibration` takes
    # these instead of its assumptions, and self-calibration does not replace them.
    lens_distortion: list[float] | None = None  # k1 k2 p1 p2, radial-tangential, normalised
    R_imu_cam: np.ndarray | None = None  # (3, 3) p_imu = R_imu_cam @ p_cam + t_imu_cam
    t_imu_cam: np.ndarray | None = None  # (3,) m, camera centre in the IMU frame
    calibration_source: str | None = None

    # Optional reference trajectory from the phone's own tracker (ARKit/ARCore):
    # columns t_ns, x, y, z, qx, qy, qz, qw (camera pose in the tracker's world frame).
    # None for recordings made without ARKit ("phonevio-direct"): no pose is ever made up.
    ref_poses: np.ndarray | None = None
    # True if the reference poses carry camera-frame stamps (ARKit/ARCore), so the camera-IMU
    # time offset applies to them too; False if they are already on the IMU clock.
    ref_on_camera_clock: bool = True

    # What the frame timestamp refers to: "exposure_start" (Android SENSOR_TIMESTAMP),
    # or "unknown".
    frame_time_reference: str = "unknown"

    # Free-form facts the importer learned (clock source, corrections applied, ...).
    notes: list[str] = field(default_factory=list)
    # Problems found during import that `checks` should surface.
    import_warnings: list[str] = field(default_factory=list)

    # What the app kept from before the record button (phonevio app, preroll/): pieces,
    # oldest first, each a dict with video (Path, smaller than the recording's), frame_t_ns,
    # imu_t_ns, gyro, accel as above. The export puts their frames before the recording's,
    # so that the odometry starts it with a map; results are cut at the recording's start.
    preroll: list[dict] = field(default_factory=list)

    @property
    def n_frames(self) -> int:
        return int(self.frame_t_ns.shape[0])

    @property
    def duration_s(self) -> float:
        if self.n_frames < 2:
            return 0.0
        return float(self.frame_t_ns[-1] - self.frame_t_ns[0]) * 1e-9

    def median_or_none(self, name: str) -> float | None:
        arr = getattr(self, name)
        if arr is None or len(arr) == 0:
            return None
        finite = arr[np.isfinite(arr)]
        return float(np.median(finite)) if finite.size else None
