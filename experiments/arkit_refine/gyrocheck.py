
import numpy as np
from scipy.spatial.transform import Rotation as Rot
_cache = {}
def check(rec, t, R):
    """Median angle [deg] between the rotation from pose k to k+1 and the gyro's over the same
    time (t on the IMU clock), after removing the best constant gyro bias."""
    if rec not in _cache: _cache[rec] = np.genfromtxt(rec + "/imu.csv", delimiter=",", skip_header=1)
    imu = _cache[rec]
    ti = imu[:, 0]; w = np.stack([-imu[:, 5], -imu[:, 4], -imu[:, 6]], 1)   # into the camera frame
    rel = (R[:-1].inv() * R[1:]).as_rotvec()
    gy = np.zeros_like(rel); dts = np.zeros(len(rel))
    for k in range(len(rel)):
        a, b = np.searchsorted(ti, [t[k], t[k + 1]])
        if b - a < 2: gy[k] = np.nan; continue
        q = Rot.identity()
        for j in range(a, b):
            lo = max(ti[j - 1] if j > 0 else t[k], t[k]); hi = min(ti[j], t[k + 1])
            q = q * Rot.from_rotvec(w[j] * (hi - lo))
        q = q * Rot.from_rotvec(w[min(b, len(w) - 1)] * (t[k + 1] - ti[b - 1]))
        gy[k] = q.as_rotvec(); dts[k] = t[k + 1] - t[k]
    ok = np.isfinite(gy[:, 0])
    bias = np.median((gy[ok] - rel[ok]) / dts[ok, None], axis=0)
    return float(np.degrees(np.median(np.linalg.norm(gy[ok] - bias * dts[ok, None] - rel[ok], axis=1))))
