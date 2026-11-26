"""Switches for every optional pipeline feature, so each one can be measured on its own.

`phone2vio run --off distortion,readout --on rs_correction` changes only those features; the
set in use is written to features.json in the run folder. `phone2vio ablate` runs the
pipeline once per switched feature and repeats ORB-SLAM3 on each variant.
"""

from __future__ import annotations

# name: (default, what it does)
FEATURES: dict[str, tuple[bool, str]] = {
    "td": (True, "camera-IMU time offset from self-calibration (off: metadata value)"),
    "cam_imu_rotation": (True, "camera-IMU rotation from self-calibration (off: nominal "
                         "mounting)"),
    "rotation_model": (True, "2-point rotation-only model when tracking image motion (off: "
                       "essential matrix only)"),
    "distortion": (True, "radial distortion k1 from self-calibration, used only if "
                   "significant (off: zero)"),
    "readout": (True, "rolling-shutter readout time and direction from self-calibration, "
                "used only if observable (off: metadata or default)"),
    "rs_correction": (False, "warp every image to a global shutter at its centre row with "
                      "the gyro before ORB-SLAM3"),
    "static_noise": (False, "IMU white noise measured while the phone lay still, x5 (off: "
                     "generic phone values)"),
    "mono_scale": (True, "metric scale from the accelerometer when only monocular ORB-SLAM3 "
                   "succeeds"),
    "loop_closure": (True, "ORB-SLAM3 loop closure (off: pure odometry, for drift)"),
}


def defaults() -> dict[str, bool]:
    return {k: v[0] for k, v in FEATURES.items()}


def _names(text: str | None) -> list[str]:
    names = [n.strip().replace("-", "_") for n in (text or "").split(",") if n.strip()]
    unknown = [n for n in names if n not in FEATURES]
    if unknown:
        raise ValueError(f"Unknown feature(s): {', '.join(unknown)}. Known: "
                         + ", ".join(FEATURES))
    return names


def resolve(on: str | None = None, off: str | None = None, **overrides: bool) -> dict[str, bool]:
    """Defaults, then keyword overrides (legacy flags), then --on / --off lists."""
    f = defaults()
    for k, v in overrides.items():
        if k not in FEATURES:
            raise ValueError(f"Unknown feature {k}")
        f[k] = bool(v)
    both = set(_names(on)) & set(_names(off))
    if both:
        raise ValueError(f"Feature(s) both on and off: {', '.join(sorted(both))}")
    f.update(dict.fromkeys(_names(on), True))
    f.update(dict.fromkeys(_names(off), False))
    return f


def changed(f: dict[str, bool]) -> dict[str, bool]:
    """Only the features that differ from the defaults."""
    d = defaults()
    return {k: v for k, v in f.items() if d[k] != v}
