# bias_gate.py <scratch> <data/raw> <rec>: step A of "the bias first". One constant gyro bias per recording, in the
# camera axes of final_check's dumps, by three routes, each against the oracle (the bias whose gyro fits ARKit's
# orientation best): (a) the gyro's mean over still moments (no vision), (b) vision's rotations between frames
# 66 ms apart (selfcalib.gyro_visual's 2-point rotation RANSAC) against the gyro over the same interval, robust,
# (c) the fit to a first pass's orientation (seeds 20-24 standard, median vector). (a) and (b) also from the first
# 5 s and 10 s alone. The oracle also from each half of the recording alone. Prints one line of JSON.
import sys, os, glob, json
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
S, RAW, REC = sys.argv[1], sys.argv[2], sys.argv[3]
sys.argv = [sys.argv[0], S, RAW]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gyro_prior_score.py')).read().split("print('cm:")[0])
from phonevio.importers import load_recording                      # noqa: E402
from phonevio.video import probe                                   # noqa: E402
from phonevio.camera import intrinsics_from_metadata, nearest_axis_aligned   # noqa: E402
from phonevio.selfcalib.gyro_visual import extract_visual_motion   # noqa: E402
DPH = np.degrees(1) * 3600                                         # rad/s -> deg/h


def fit_to(ti, w, j, Rref):
    def res(b):
        Rg = integrate(ti, w, b)[j]; C = (Rref * Rg.inv()).mean()
        return ((C * Rg) * Rref.inv()).as_rotvec().ravel()
    return least_squares(res, np.zeros(3), loss='soft_l1', f_scale=np.radians(2), diff_step=1e-3).x


seed = 25 if REC == 'ae44866562' else 20
base = f'{S}/jt/{REC}_std_{seed}'
imu = np.loadtxt(base + '.imu'); keep = np.r_[True, np.diff(imu[:, 0]) > 0]
ti, w, acc = imu[keep, 0], imu[keep, 1:4], imu[keep, 4:7]
ta, qa = arkit(REC)
f = np.loadtxt(base + '.frames'); k, ok = match(f[:, 0], ta); t = f[ok, 0]; Ra = Rot.from_quat(qa[k[ok]])
j = np.clip(np.searchsorted(ti, t), 0, len(ti) - 1)
out = {'rec': REC, 'seconds': float(ti[-1] - ti[0])}
b_or = fit_to(ti, w, j, Ra); out['oracle'] = b_or.tolist()
h = len(t) // 2
for name, sl in (('half1', slice(0, h)), ('half2', slice(h, None))):
    m = (ti >= t[sl][0]) & (ti <= t[sl][-1]); tt, ww = ti[m], w[m]
    jj = np.clip(np.searchsorted(tt, t[sl]), 0, len(tt) - 1)
    out[name] = fit_to(tt, ww, jj, Ra[sl]).tolist()

# (a) still moments, the app's test: 0.4-s windows every 0.1 s, turn rate under 0.1 rad/s throughout and the
# accelerometer's spread about its mean under 0.1 m/s^2 (a strict spread test on the gyro found no second anywhere).
win, step = 0.4, 0.1
still_mask = np.zeros(len(ti), bool)
for t0 in np.arange(ti[0], ti[-1] - win, step):
    m = (ti >= t0) & (ti < t0 + win)
    if m.sum() < 10: continue
    a_rms = np.sqrt(((acc[m] - acc[m].mean(0)) ** 2).sum(1).mean()); g_rms = np.sqrt(((w[m] - w[m].mean(0)) ** 2).sum(1).mean())
    if a_rms < 0.1 and np.linalg.norm(w[m], axis=1).max() < 0.1:   # the app's test (InertialAlign stillGyro/Accel)
        still_mask |= m
dt_i = np.r_[np.diff(ti), 0]
for lim in (5, 10, None):
    m = still_mask & ((ti - ti[0] < lim) if lim else True)
    key = f'still_{lim or "all"}'
    out[key + '_s'] = float(dt_i[m].sum())
    out[key] = np.median(w[m], 0).tolist() if m.sum() > 20 else None

# (b) vision: angular velocity per 66-ms pair from the tracks; gyro mean over the same interval (dump's axes);
# axes mapped by the nearest signed permutation of a Kabsch fit; bias = robust mean of the difference.
rec = load_recording(Path(f'{RAW}/{GROUP[REC]}/{REC}'))
cam = intrinsics_from_metadata(rec, probe(rec.video))
vm = extract_visual_motion(rec, cam, max_seconds=1e4)
t0v = vm.t0_ns * 1e-9
G = np.r_[np.zeros((1, 3)), np.cumsum(w[:-1] * np.diff(ti)[:, None], 0)]


def gyro_mean(a, b):
    return np.stack([np.interp(b, ti, G[:, i]) - np.interp(a, ti, G[:, i]) for i in range(3)], 1) / (b - a)[:, None]


wa, wb = vm.t_a + t0v, vm.t_b + t0v
gm = gyro_mean(wa, wb); good = (vm.n_inliers >= 15) & (wa > ti[0]) & (wb < ti[-1])
H = (vm.omega_cam[good] - vm.omega_cam[good].mean(0)).T @ (gm[good] - gm[good].mean(0))
U, _, Vt = np.linalg.svd(H); Rk = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
P, ang = nearest_axis_aligned(Rk); out['vision_axes_off_deg'] = float(ang)
best = None
for td in np.arange(-0.1, 0.1001, 0.002):                          # small clock offset between video and gyro
    d = gyro_mean(wa + td, wb + td)[good] - vm.omega_cam[good] @ P.T
    r = np.median(np.abs(d - np.median(d, 0)))
    if best is None or r < best[0]: best = (r, td)
out['vision_td_s'] = float(best[1])
d = gyro_mean(wa + best[1], wb + best[1]) - vm.omega_cam @ P.T
tv = wa - ti[0]
for lim in (5, 10, None):
    m = good & ((tv < lim) if lim else True)
    key = f'vision_{lim or "all"}'
    out[key + '_n'] = int(m.sum())
    out[key] = least_squares(lambda b: (d[m] - b).ravel(), np.median(d[m], 0), loss='huber', f_scale=0.01).x.tolist() if m.sum() > 10 else None

# (c) the fit to a first pass's orientation, seeds 20-24 (25-29) at every frame
bs = []
for fb in sorted(glob.glob(f'{S}/jt/{REC}_std_*.frames')):
    ff = np.loadtxt(fb); kk, oo = match(ff[:, 0], ta); oo &= ff[:, 8] > 0
    jj = np.clip(np.searchsorted(ti, ff[oo, 0]), 0, len(ti) - 1)
    bs.append(fit_to(ti, w, jj, Rot.from_quat(ff[oo, 1:5])))
out['firstpass'] = np.median(bs, 0).tolist(); out['firstpass_runs'] = [b.tolist() for b in bs]
print(json.dumps(out)); sys.stdout.flush()
