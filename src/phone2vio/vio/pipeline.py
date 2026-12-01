"""The own visual-inertial odometry from an exported recording to a trajectory in metres.

    tracks (frontend.py) -> odometry (vo.py) -> metres

Metres come either from the accelerometer inside the odometry's bundle adjustment
(VOConfig.inertial, the default) or, with that switched off and whenever the odometry
never switched to metres, from fitting scale and gravity to the finished trajectory
(inertial.py).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .frontend import FrontendConfig, FrontendResult, Sequence, load_euroc, run_frontend
from .inertial import InertialConfig, align
from .vo import VisualOdometry, VOConfig, VOResult


@dataclass
class OwnVioResult:
    t: np.ndarray  # (N,) frame times [s], clock of the recording (as the image file names)
    p: np.ndarray  # (N, 3) position [m]
    q: np.ndarray  # (N, 4) orientation world <- camera, quaternion x y z w
    valid: np.ndarray  # (N,) bool: frames with a position
    from_vision: np.ndarray  # (N,) bool: located against the map (not carried by the IMU)
    metres_from: str  # "bundle adjustment" or "alignment"
    vo: VOResult
    cloud: MapCloud | None = None  # the map, in the frame of p (run_euroc fills it)


@dataclass
class MapCloud:
    """The map points of the odometry in the frame and unit of the trajectory."""
    xyz: np.ndarray  # (M, 3)
    grey: np.ndarray  # (M,) image brightness at the point, 0..255
    born: np.ndarray  # (M,) time the point was first seen [s], clock of the recording
    up: np.ndarray | None  # unit vector against gravity, if the accelerometer gave one


def map_cloud(seq: Sequence, tracks: FrontendResult, result: OwnVioResult) -> MapCloud | None:
    """The map as a point cloud: position, brightness and time of first sight per point.

    The points live in the odometry's frame. That is the frame of the trajectory when the
    bundle adjustment worked in metres. Otherwise the trajectory was scaled afterwards
    (inertial.align), piecewise; then one similarity transform odometry -> trajectory is
    fitted and the map is only given if it fits (one map, nearly constant scale).
    """
    vo = result.vo
    if len(vo.points) == 0 or len(vo.point_ids) != len(vo.points):
        return None
    xyz = vo.points.copy()
    if result.metres_from != "bundle adjustment":
        from ..evaluate import umeyama
        m = result.valid & result.from_vision
        if m.sum() < 10:
            return None
        s, R, t = umeyama(vo.p[m], result.p[m], with_scale=True)
        fit = vo.p[m] @ (s * R).T + t
        extent = np.linalg.norm(np.ptp(result.p[m], axis=0))
        if np.sqrt(np.mean(np.sum((fit - result.p[m]) ** 2, axis=1))) > 0.05 * max(extent, 1e-6):
            return None
        xyz = xyz @ (s * R).T + t
    grey = np.full(len(xyz), 160.0)
    born = np.zeros(len(xyz))
    by_frame: dict[int, list[tuple[int, float, float]]] = {}
    for c, i in enumerate(vo.point_ids.tolist()):
        obs = tracks.tracks.get(i)
        if not obs:
            continue
        born[c] = seq.t[obs[0][0]]
        k, x, y = obs[len(obs) // 2]
        by_frame.setdefault(k, []).append((c, x, y))
    for k, items in by_frame.items():
        img = cv2.imread(str(seq.images[k]), cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        h, w = img.shape
        for c, x, y in items:
            grey[c] = img[min(max(int(round(y)), 0), h - 1), min(max(int(round(x)), 0), w - 1)]
    up = None
    if vo.gravity is not None and np.linalg.norm(vo.gravity) > 0:
        up = -vo.gravity / np.linalg.norm(vo.gravity)  # p'' = R f + g: g points down
    return MapCloud(xyz=xyz, grey=grey, born=born + seq.t0_ns * 1e-9, up=up)


def write_ply(cloud: MapCloud, path: Path) -> None:
    """The map as an ASCII PLY file, readable by MeshLab, CloudCompare, Blender."""
    with open(path, "w") as fh:
        fh.write("ply\nformat ascii 1.0\n"
                 f"element vertex {len(cloud.xyz)}\n"
                 "property float x\nproperty float y\nproperty float z\n"
                 "property uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n")
        for (x, y, z), g in zip(cloud.xyz, cloud.grey.astype(int)):
            fh.write(f"{x:.4f} {y:.4f} {z:.4f} {g} {g} {g}\n")


def run_own_vio(seq: Sequence, tracks: FrontendResult, vo_config: VOConfig | None = None,
                inertial_config: InertialConfig | None = None) -> OwnVioResult:
    cfg = vo_config or VOConfig()
    res = VisualOdometry(seq, tracks, cfg).run()
    q = np.array([r.as_quat() for r in res.R])
    t = res.t + seq.t0_ns * 1e-9
    if cfg.inertial and res.metric_from >= 0:
        return OwnVioResult(t=t, p=res.p, q=q, valid=np.ones(len(t), bool),
                            from_vision=res.posed, metres_from="bundle adjustment", vo=res)
    ir = align(seq, res, inertial_config)
    return OwnVioResult(t=t, p=ir.p, q=q, valid=ir.source > 0, from_vision=ir.source == 1,
                        metres_from="alignment", vo=res)


def run_euroc(euroc: Path, vo_config: VOConfig | None = None,
              frontend_config: FrontendConfig | None = None) -> OwnVioResult:
    seq = load_euroc(Path(euroc))
    tracks = run_frontend(seq, frontend_config or FrontendConfig(), keep_tracks=True)
    result = run_own_vio(seq, tracks, vo_config)
    result.cloud = map_cloud(seq, tracks, result)
    return result


def write_orbslam_style(result: OwnVioResult, path: Path) -> None:
    """As write_tum, with the time in nanoseconds: the form ORB-SLAM3 writes, so the same
    evaluation and viewer read both."""
    with open(path, "w") as fh:
        for t, p, q in zip(result.t[result.valid], result.p[result.valid], result.q[result.valid]):
            fh.write(f"{t * 1e9:.0f} " + " ".join(f"{v:.7f}" for v in (*p, *q)) + "\n")


def write_tum(result: OwnVioResult, path: Path) -> None:
    """One line per frame with a position: t x y z qx qy qz qw."""
    with open(path, "w") as fh:
        for t, p, q in zip(result.t[result.valid], result.p[result.valid], result.q[result.valid]):
            fh.write(f"{t:.9f} " + " ".join(f"{v:.7f}" for v in (*p, *q)) + "\n")
