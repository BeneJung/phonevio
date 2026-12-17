# orient.py <scratch> <data/raw> [rec ...]: how wrong is the odometry's orientation, against ARKit's (the part of
# ARKit to trust most), and is the plain gyro closer? Per run (dumps of final_check dumpOdometry=, seeds and both
# rates as available): the angle per frame between the run's orientation and ARKit's after one constant rotation
# between the two world frames is taken out; the same for the gyro alone (integrated from the first frame with
# the first frame's orientation, no bias taken out). Median and worst per recording, and by brightness where
# guidance.csv exists (only located frames for the odometry).
import sys, glob, os
import numpy as np
from scipy.spatial.transform import Rotation as Rot
S, RAW = sys.argv[1], sys.argv[2]
GROUP = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
         'c4f26ee668': 'phone-2026-11-30', '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar',
         '76f5cdbb01': 'stray-se', 'ae44866562': 'phone-2026-12-01'}
RECS = sys.argv[3:] or list(GROUP)


def aligned_error(Rq, Ra, split=False):
    """angles (deg) between Ra and C Rq, with the constant C = mean of Ra Rq^-1; with split, also the
    part about ARKit's up axis (heading; ARKit's world y is up) and the rest (tilt)"""
    C = (Ra * Rq.inv()).mean()
    total = np.degrees((Ra.inv() * (C * Rq)).magnitude())
    if not split: return total
    rv = ((C * Rq) * Ra.inv()).as_rotvec()        # the error as a rotation in ARKit's world frame
    return total, np.degrees(np.abs(rv[:, 1])), np.degrees(np.hypot(rv[:, 0], rv[:, 2]))


for rec in RECS:
    folder = f'{RAW}/{GROUP[rec]}/{rec}'
    od = np.genfromtxt(folder + '/odometry.csv', delimiter=',', skip_header=1)
    ta, qa = od[:, 0], od[:, 5:9]
    g = None
    if os.path.exists(folder + '/guidance.csv'):
        g = np.genfromtxt(folder + '/guidance.csv', delimiter=',', names=True, dtype=None, encoding=None, autostrip=True)
    rows = []
    for base in sorted(glob.glob(f'{S}/jt/{rec}_*_*.frames')):
        f = np.loadtxt(base)
        t, q, located = f[:, 0], f[:, 1:5], f[:, 8] > 0
        k = np.clip(np.searchsorted(ta, t), 1, len(ta) - 1); k = np.where(np.abs(ta[k - 1] - t) < np.abs(ta[k] - t), k - 1, k)
        ok = np.abs(ta[k] - t) < 0.02
        Ra = Rot.from_quat(qa[k[ok]]); Rq = Rot.from_quat(q[ok]); tt = t[ok]; loc = located[ok]
        e_odo, h_odo, t_odo = aligned_error(Rq, Ra, split=True)
        imu = np.loadtxt(base.replace('.frames', '.imu'))
        ti, w = imu[:, 0], imu[:, 1:4]
        keep = np.r_[True, np.diff(ti) > 0]; ti, w = ti[keep], w[keep]
        rots = [Rot.identity()]
        for i in range(1, len(ti)):
            rots.append(rots[-1] * Rot.from_rotvec(w[i - 1] * (ti[i] - ti[i - 1])))
        Rg_all = Rot.concatenate(rots)
        j = np.clip(np.searchsorted(ti, tt), 0, len(ti) - 1)
        Rg = Rot.from_quat(q[ok][0]) * Rg_all[j[0]].inv() * Rg_all[j]       # start at the run's first orientation
        e_gyro, h_gyro, t_gyro = aligned_error(Rg, Ra, split=True)
        bright = None
        if g is not None:
            bright = np.interp(tt, g['timestamp'].astype(float), g['brightness'].astype(float))
        rows.append((os.path.basename(base), e_odo, e_gyro, loc, bright, tt, h_odo, t_odo, h_gyro, t_gyro))
    if not rows:
        continue
    eo = np.concatenate([r[1][r[3]] for r in rows]); eg = np.concatenate([r[2] for r in rows])
    print(f'== {rec}: {len(rows)} runs; odometry (located frames) median {np.median(eo):.2f} deg, 95 % {np.percentile(eo, 95):.2f}, worst {eo.max():.2f}; '
          f'gyro alone median {np.median(eg):.2f}, 95 % {np.percentile(eg, 95):.2f}, worst {eg.max():.2f}')
    ho = np.concatenate([r[6][r[3]] for r in rows]); to = np.concatenate([r[7][r[3]] for r in rows])
    hg = np.concatenate([r[8] for r in rows]); tg = np.concatenate([r[9] for r in rows])
    print(f'   split: odometry heading median {np.median(ho):.2f} deg, tilt {np.median(to):.2f}; gyro alone heading {np.median(hg):.2f}, tilt {np.median(tg):.2f}')
    if rows[0][4] is not None:
        for lo, hi in ((0, 15), (15, 30), (30, 90), (90, 256)):
            mo = np.concatenate([r[1][r[3] & (r[4] >= lo) & (r[4] < hi)] for r in rows])
            mg = np.concatenate([r[2][(r[4] >= lo) & (r[4] < hi)] for r in rows])
            if len(mo) > 20:
                print(f'   brightness {lo:>3}-{hi:<3}: odometry median {np.median(mo):5.2f} deg ({len(mo)} frames), gyro alone {np.median(mg):5.2f}')
    for lab in ('std', 'fps15'):
        sel = [r for r in rows if f'_{lab}_' in r[0]]
        if sel:
            print(f'   {lab:6s}: odometry median per run ' + ', '.join(f'{np.median(r[1][r[3]]):.2f}' for r in sel) +
                  '; gyro alone ' + ', '.join(f'{np.median(r[2]):.2f}' for r in sel[:1]))
