# winners.py <runs dir> <data/raw>: second reading of step 1. For each window of the three 30 Nov
# recordings (they have exposure and brightness), which setting wins (seed 0..2 each), against the
# window's mean brightness (guidance.csv) and mean smear (|turn rate| x focal at 240 rows x exposure).
import sys
import numpy as np

RS, RAW = sys.argv[1], sys.argv[2]
SETTINGS = ['base', 'fps15', 'rot1', 'low40', 'ho_sep']
rows = []
for rec in ['74f9907916', '5027634d8d', '77140aa721']:
    d = np.load(f'{RS}/oracle_{rec}.npy', allow_pickle=True).item()
    f = f'{RAW}/phone-2026-11-30/{rec}'
    g = np.genfromtxt(f + '/guidance.csv', delimiter=',', names=True, dtype=None, encoding=None, autostrip=True)
    imu = np.genfromtxt(f + '/imu.csv', delimiter=',', skip_header=1)
    cam = np.genfromtxt(f + '/camera.csv', delimiter=',', names=True, autostrip=True)
    od = np.genfromtxt(f + '/odometry.csv', delimiter=',', skip_header=1)
    fx240 = np.median(od[:, 9]) * 240.0 / round(2 * np.median(od[:, 12]))
    smear = np.linalg.norm(imu[:, 4:7], axis=1) * fx240 * np.interp(imu[:, 0], cam['timestamp'], cam['exposure_s'])
    for i, w0 in enumerate(d['windows']):
        if not d['valid'][i]:
            continue
        mg = (g['timestamp'] >= w0) & (g['timestamp'] < w0 + 4)
        mi = (imu[:, 0] >= w0) & (imu[:, 0] < w0 + 4)
        bright = g['brightness'][mg].astype(float).mean()
        for s in (0, 1, 2):
            errs = [d['E'][f'{n}_{s}'][i] for n in SETTINGS]
            rows.append((rec[:4], bright, smear[mi].mean(), SETTINGS[int(np.argmin(errs))], errs))
rows = np.array(rows, dtype=object)
b = rows[:, 1].astype(float); sm = rows[:, 2].astype(float)
for name, v, edges in [('brightness', b, [0, 30, 90, 256]), ('smear px', sm, [0, 0.5, 1.0, 99])]:
    print(f'winner by {name}:')
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (v >= lo) & (v < hi)
        if not m.any(): continue
        cnt = {n: int((rows[m, 3] == n).sum()) for n in SETTINGS}
        gain = np.mean([min(e) for e in rows[m, 4]]) / np.mean([e[0] for e in rows[m, 4]])
        print(f'  {lo:>5}-{hi:<5} {m.sum():3d} window-seeds: ' + ', '.join(f'{n} {c}' for n, c in cnt.items()) +
              f'; best-per-window / standard error {gain:.2f}')
