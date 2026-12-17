"""Gyro-predicted motion of rotation-only frame pairs, robust cost per lens model (advio-15)."""
import numpy as np
from pathlib import Path
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from phonevio.importers.advio import load_advio
from phonevio.calib import default_calibration
from phonevio.video import probe
from phonevio.selfcalib.gyro_visual import calibrate, extract_visual_motion, GyroIntegral
from phonevio.selfcalib.distortion import undistort_normalized

rec = load_advio(Path("data/advio-15"))
info = probe(rec.video)
calib = default_calibration(rec, info)
vm = extract_visual_motion(rec, calib.camera, max_seconds=60.0)
res = calibrate(rec, vm, search_s=0.5)
gi = GyroIntegral((rec.imu_t_ns - vm.t0_ns) * 1e-9, rec.gyro)
R = res.R_imu_cam_snapped if res.snap_angle_deg < 8.0 else res.R_imu_cam
still = vm.pair_rot & (vm.pair_parallax_px < 0.5)
idx = np.flatnonzero(still[vm.obs_pair])
w, h = vm.work_size; K = vm.work_K
px1 = np.c_[vm.obs_col1[idx] * w - 0.5, vm.obs_row1[idx] * h - 0.5]
px2 = np.c_[vm.obs_col2[idx] * w - 0.5, vm.obs_row2[idx] * h - 0.5]
pair = vm.obs_pair[idx]
t1 = vm.t_a[pair] + res.td_s; t2 = vm.t_b[pair] + res.td_s
theta = (gi.at(t2) - gi.at(t1) - res.gyro_bias * (t2 - t1)[:, None]) @ np.asarray(R)
rot = Rotation.from_rotvec(-theta)
Kinv = np.linalg.inv(K)
xd1 = (np.c_[px1, np.ones(len(px1))] @ Kinv.T)[:, :2]
xd2 = (np.c_[px2, np.ones(len(px2))] @ Kinv.T)[:, :2]
r = np.hypot(xd1[:, 0], xd1[:, 1]); outer = r > np.quantile(r, 0.7)

def bear(xd, k):
    hh = np.c_[undistort_normalized(xd, k[0], k[1]), np.ones(len(xd))]
    return hh / np.linalg.norm(hh, axis=1, keepdims=True)

def err_px(k, m=slice(None)):
    e = bear(xd2[m], k) - rot[m].apply(bear(xd1[m], k)) if isinstance(m, np.ndarray) else bear(xd2, k) - rot.apply(bear(xd1, k))
    return np.linalg.norm(e, axis=1) * vm.focal_px

print(f"{len(idx)} observations in {len(np.unique(pair))} rotation-only pairs, work size {w}x{h}, f {vm.focal_px:.0f} px")
for name, k in [("none", (0, 0)), ("ADVIO Kalibr", (0.0366, 0.0803)), ("self-calib k1", (0.106, 0)),
                ("negative Kalibr", (-0.0366, -0.0803))]:
    e = err_px(k); eo = err_px(k, outer)
    print(f"{name:16s} k=({k[0]:+.4f},{k[1]:+.4f}) median {np.median(e):.3f} px, mean {e.mean():.3f}; outer 30 %: median {np.median(eo):.3f}")
fit = least_squares(lambda q: (bear(xd2, q) - rot.apply(bear(xd1, q))).ravel(), [0, 0], loss="soft_l1", f_scale=1.5 / vm.focal_px)
print("free fit k1,k2:", fit.x.round(4), "median", np.median(err_px(fit.x)).round(3))
