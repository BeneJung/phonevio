# gyro_selfbias.py <scratch> <data/raw>: the gyro with one constant bias fitted, without ARKit, to the run's own
# odometry orientation (located frames, robust), scored against ARKit; beside the odometry itself and the
# oracle bias (fitted to ARKit). Runs: the standard dumps in <scratch>/jt (seeds 20-24 / 25-29, both rates).
import sys, glob, os
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
sys.argv, (S, RAW) = sys.argv[:1] + sys.argv[1:], sys.argv[1:3]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gyro_prior_score.py')).read().split("print('cm:")[0])


def fit_bias(ti, w, j, Rref):
    def res(b):
        Rg = integrate(ti, w, b)[j]; C = (Rref * Rg.inv()).mean()
        return ((C * Rg) * Rref.inv()).as_rotvec().ravel()
    return least_squares(res, np.zeros(3), loss='soft_l1', f_scale=np.radians(2), diff_step=1e-3).x


print('median deg against ARKit over located frames, per run: odometry | gyro + bias fitted to the odometry | gyro + oracle bias')
for rec in GROUP:
    ta, qa = arkit(rec)
    for rate in ('std', 'fps15'):
        rows = []
        for base in sorted(glob.glob(f'{S}/jt/{rec}_{rate}_*.frames')):
            f = np.loadtxt(base); k, ok = match(f[:, 0], ta); ok &= f[:, 8] > 0
            t = f[ok, 0]; Ra = Rot.from_quat(qa[k[ok]]); Rq = Rot.from_quat(f[ok, 1:5])
            imu = np.loadtxt(base[:-7] + '.imu'); keep = np.r_[True, np.diff(imu[:, 0]) > 0]; ti, w = imu[keep, 0], imu[keep, 1:4]
            j = np.clip(np.searchsorted(ti, t), 0, len(ti) - 1)
            bs = fit_bias(ti, w, j, Rq); bo = fit_bias(ti, w, j, Ra)
            rows.append((np.median(err(Rq, Ra)[0]), np.median(err(integrate(ti, w, bs)[j], Ra)[0]),
                         np.median(err(integrate(ti, w, bo)[j], Ra)[0]), np.degrees(np.linalg.norm(bs - bo)) * 3600))
        if rows:
            r = np.array(rows)
            print(f'{rec} {rate:5s}: odometry {np.median(r[:, 0]):5.2f} | self-bias gyro {np.median(r[:, 1]):5.2f} | oracle {np.median(r[:, 2]):5.2f}'
                  f'   per run: ' + '  '.join(f'{a:.1f}/{b:.1f}' for a, b in r[:, :2]) + f'   bias off by {np.median(r[:, 3]):.0f} deg/h')
            sys.stdout.flush()
