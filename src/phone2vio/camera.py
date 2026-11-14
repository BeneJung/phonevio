"""Camera model defaults taken from recording metadata, and nominal phone extrinsics."""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from .recording import Recording
from .video import VideoInfo

# Rear camera in sensor (landscape) orientation vs. the Android/iOS device frame
# (x right, y up, z out of the screen): p_imu = R_IMU_CAM_REAR @ p_cam.
R_IMU_CAM_REAR = np.array([[0.0, -1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, -1.0]])

# Readout time assumed when the platform does not report it (typical for 30 fps video modes).
DEFAULT_READOUT_S = 0.020


@dataclass(frozen=True)
class Pinhole:
    width: int
    height: int
    fx: float
    fy: float
    cx: float
    cy: float
    source: str  # where the numbers come from

    @property
    def K(self) -> np.ndarray:
        return np.array([[self.fx, 0, self.cx], [0, self.fy, self.cy], [0, 0, 1.0]])

    def scaled(self, s: float) -> Pinhole:
        """Intrinsics after resizing the image by factor s (pixel centres at integers)."""
        return replace(
            self, width=int(round(self.width * s)), height=int(round(self.height * s)),
            fx=self.fx * s, fy=self.fy * s,
            cx=(self.cx + 0.5) * s - 0.5, cy=(self.cy + 0.5) * s - 0.5,
        )


def intrinsics_from_metadata(rec: Recording, info: VideoInfo) -> Pinhole:
    """Pinhole intrinsics for the full-size video frame."""
    w, h = info.width, info.height
    if rec.fx is None:
        # Main phone cameras have roughly 65-70 deg horizontal field of view.
        f = 0.76 * max(w, h)
        return Pinhole(w, h, f, f, (w - 1) / 2, (h - 1) / 2, "guess (no metadata)")
    fx, fy = rec.median_or_none("fx"), rec.median_or_none("fy")
    cx = rec.median_or_none("cx") if rec.cx is not None else None
    cy = rec.median_or_none("cy") if rec.cy is not None else None
    src = "app metadata"
    # Metadata may refer to another image size (e.g. ARKit full resolution vs. encoded video).
    iw, ih = rec.intrinsics_size or (None, None)
    if iw is None and cx is not None and cy is not None:
        ratio = (2 * cx + 1) / w
        if abs(ratio - 1) > 0.05 and abs((2 * cy + 1) / h - ratio) < 0.05 * ratio:
            iw, ih = w * ratio, h * ratio
    if iw is not None and abs(iw - w) > 1:
        s = w / iw
        fx, fy = fx * s, fy * s
        cx = None if cx is None else (cx + 0.5) * s - 0.5
        cy = None if cy is None else (cy + 0.5) * s - 0.5
        src += f", rescaled x{s:.3f} to the video size"
    if cx is None or cy is None:
        cx, cy = (w - 1) / 2, (h - 1) / 2
        src += ", principal point = image centre"
    if h > w and rec.source == "mars-android":
        src += " (portrait stream: check fx/fy assignment)"
    return Pinhole(w, h, float(fx), float(fy), float(cx), float(cy), src)


def signed_permutations() -> list[np.ndarray]:
    """The 24 proper rotations that map axes onto axes."""
    out = []
    for perm in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
        for signs in np.ndindex(2, 2, 2):
            R = np.zeros((3, 3))
            for r, (c, s) in enumerate(zip(perm, signs)):
                R[r, c] = 1.0 if s == 0 else -1.0
            if np.linalg.det(R) > 0:
                out.append(R)
    return out


def nearest_axis_aligned(R: np.ndarray) -> tuple[np.ndarray, float]:
    """Closest axis-aligned rotation and the angle [deg] between it and R."""
    best, best_ang = None, np.inf
    for C in signed_permutations():
        c = np.clip((np.trace(C.T @ R) - 1) / 2, -1, 1)
        ang = float(np.degrees(np.arccos(c)))
        if ang < best_ang:
            best, best_ang = C, ang
    return best, best_ang
