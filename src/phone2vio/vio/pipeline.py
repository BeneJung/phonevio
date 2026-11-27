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
    return run_own_vio(seq, tracks, vo_config)


def write_tum(result: OwnVioResult, path: Path) -> None:
    """One line per frame with a position: t x y z qx qy qz qw."""
    with open(path, "w") as fh:
        for t, p, q in zip(result.t[result.valid], result.p[result.valid], result.q[result.valid]):
            fh.write(f"{t:.9f} " + " ".join(f"{v:.7f}" for v in (*p, *q)) + "\n")
