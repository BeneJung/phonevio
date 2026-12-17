# gyro_prior_score.py <scratch> <data/raw>: scores the biasSigma sweep (gyro_prior.sh). Per recording, rate and
# setting: cm from ARKit (reference_check; mean, lowest-highest of seeds 20-24), map breaks (median), and the
# orientation error against ARKit after one constant rotation (median over located frames; heading about
# ARKit's up axis / tilt), as in orient.py. Also the gyro alone, without bias and with the one constant bias
# that fits ARKit best (an oracle: a lower bound for any gyro-only orientation with a constant bias).
import sys
import glob
import re
import subprocess
import statistics as st
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot
S, RAW = sys.argv[1], sys.argv[2]
GROUP = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
         'c4f26ee668': 'phone-2026-11-30', '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar',
         '76f5cdbb01': 'stray-se', 'ae44866562': 'phone-2026-12-01'}
ROWS = [('5027634d8d', 'fps15'), ('74f9907916', 'fps15'), ('5027634d8d', 'std'), ('74f9907916', 'std'),
        ('77140aa721', 'std'), ('ae44866562', 'std'), ('c4f26ee668', 'std'), ('9559250e9a', 'std'),
        ('1b44435d50', 'std'), ('76f5cdbb01', 'std')]
SET = ['0.0025', '0.005', '0.01', '0.02', '0.04']; NAME = dict(zip(SET, ['x0.25', 'x0.5', 'x1', 'x2', 'x4']))


def arkit(rec):
    od = np.genfromtxt(f'{RAW}/{GROUP[rec]}/{rec}/odometry.csv', delimiter=',', skip_header=1)
    return od[:, 0], od[:, 5:9]


def match(t, ta):
    k = np.clip(np.searchsorted(ta, t), 1, len(ta) - 1); k = np.where(np.abs(ta[k - 1] - t) < np.abs(ta[k] - t), k - 1, k)
    return k, np.abs(ta[k] - t) < 0.02


def err(Rq, Ra):
    C = (Ra * Rq.inv()).mean()
    rv = ((C * Rq) * Ra.inv()).as_rotvec()
    return np.degrees(np.linalg.norm(rv, axis=1)), np.degrees(np.abs(rv[:, 1])), np.degrees(np.hypot(rv[:, 0], rv[:, 2]))


def orient(base, ta, qa):
    f = np.loadtxt(base + '.frames'); k, ok = match(f[:, 0], ta); ok &= f[:, 8] > 0
    e, h, ti = err(Rot.from_quat(f[ok, 1:5]), Rot.from_quat(qa[k[ok]]))
    return np.median(e), np.median(h), np.median(ti)


def integrate(ti, w, b):
    q = np.empty((len(ti), 4)); q[0] = [0, 0, 0, 1]
    inc = Rot.from_rotvec((w[:-1] - b) * np.diff(ti)[:, None]).as_quat()
    x, y, z, s = 0.0, 0.0, 0.0, 1.0
    for i in range(len(inc)):
        a, bq, c, d = inc[i]
        x, y, z, s = s * a + x * d + y * c - z * bq, s * bq - x * c + y * d + z * a, s * c + x * bq - y * a + z * d, s * d - x * a - y * bq - z * c
        q[i + 1] = (x, y, z, s)
    return Rot.from_quat(q)


def gyro_alone(base, ta, qa):
    f = np.loadtxt(base + '.frames'); k, ok = match(f[:, 0], ta); t = f[ok, 0]; Ra = Rot.from_quat(qa[k[ok]])
    imu = np.loadtxt(base + '.imu'); keep = np.r_[True, np.diff(imu[:, 0]) > 0]; ti, w = imu[keep, 0], imu[keep, 1:4]
    j = np.clip(np.searchsorted(ti, t), 0, len(ti) - 1)

    def res(b):
        Rg = integrate(ti, w, b)[j]; C = (Ra * Rg.inv()).mean()
        return ((C * Rg) * Ra.inv()).as_rotvec().ravel()
    b = least_squares(res, np.zeros(3), loss='soft_l1', f_scale=np.radians(2), diff_step=1e-3).x
    out = []
    for bb in (np.zeros(3), b):
        e, h, ti_ = err(integrate(ti, w, bb)[j], Ra); out.append((np.median(e), np.median(h), np.median(ti_)))
    return out, b


def cm(rec, files):
    o = subprocess.run([S + '/reference_check', f'{RAW}/{GROUP[rec]}/{rec}'] + files, capture_output=True, text=True).stdout
    return [float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x', o)][:len(files)]


print('cm: mean (lowest-highest of seeds 20-24) [breaks median]; orientation: median deg over located frames, '
      'all runs pooled by median of per-run medians (heading / tilt)')
for rec, rate in ROWS:
    ta, qa = arkit(rec)
    print(f'== {rec} {"every second frame" if rate == "fps15" else "every frame"}')
    for b in SET:
        bases = sorted(glob.glob(f'{S}/bs/{b}/{rec}_{rate}_2?.txt'))
        v = cm(rec, bases)
        br = [len(re.findall(r'map segment \d+ started', open(x + '.log').read())) for x in bases]
        o = np.array([orient(x[:-4], ta, qa) for x in bases])
        mark = ' <- standard' if b == '0.01' else ''
        print(f'   {NAME[b]:6s} {st.mean(v):6.1f} cm ({min(v):.1f}-{max(v):.1f}) [{st.median(br):.0f}]   per seed '
              + ' '.join(f'{x:5.1f}' for x in v)
              + f'   orient {np.median(o[:, 0]):5.2f} ({np.median(o[:, 1]):.2f} / {np.median(o[:, 2]):.2f}), per seed '
              + ' '.join(f'{x:.1f}' for x in o[:, 0]) + mark)
    (g0, gb), bias = gyro_alone(f'{S}/bs/0.01/{rec}_{rate}_20', ta, qa)
    print(f'   gyro alone: no bias {g0[0]:.2f} ({g0[1]:.2f} / {g0[2]:.2f}); best constant bias (oracle) {gb[0]:.2f} '
          f'({gb[1]:.2f} / {gb[2]:.2f}), bias {np.degrees(np.linalg.norm(bias)) * 3600:.0f} deg/h')
    sys.stdout.flush()
