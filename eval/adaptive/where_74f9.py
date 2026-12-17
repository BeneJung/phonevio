# where_74f9.py <scratch> <data/raw>: where in time 74f9907916 gains at 15 fps. Per 4-s window (as in oracle.py),
# the window error at 30 and at 15 fps (mean over seeds 20-24), the brightness, and the map breaks in the window.
import sys, re, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oracle_lib as L
S, RAW = sys.argv[1], sys.argv[2]
L.RAW = RAW
rec = '74f9907916'
ta, pa = L.arkit(rec)
windows = np.arange(ta[0], ta[-1] - L.W, L.W)
g = np.genfromtxt(f'{RAW}/phone-2026-11-30/{rec}/guidance.csv', delimiter=',', names=True, dtype=None, encoding=None, autostrip=True)
t0 = np.genfromtxt(f'{RAW}/phone-2026-11-30/{rec}/odometry.csv', delimiter=',', skip_header=1)[0, 0]
def breaks(label, s):
    txt = open(f'{S}/r7/{label}/{rec}_{s}.txt.log').read()
    return np.array([t0 + float(m) for m in re.findall(r'frame \d+ \(([\d.]+) s\): map lost', txt)])
E = {lab: np.nanmean([L.window_errors(rec, f'{S}/r7/{lab}/{rec}_{s}.txt', ta, pa, windows) for s in range(20, 25)], axis=0)
     for lab in ('s2_std', 's2_fps15')}
B = {lab: [breaks(lab, s) for s in range(20, 25)] for lab in ('s2_std', 's2_fps15')}
print('window from  brightness  error 30 fps  15 fps   breaks 30/15 (mean over seeds)')
for i, w0 in enumerate(windows):
    m = (g['timestamp'] >= w0) & (g['timestamp'] < w0 + L.W)
    br = g['brightness'][m].astype(float).mean() if m.any() else float('nan')
    b30 = np.mean([((b >= w0) & (b < w0 + L.W)).sum() for b in B['s2_std']])
    b15 = np.mean([((b >= w0) & (b < w0 + L.W)).sum() for b in B['s2_fps15']])
    print(f'{w0 - ta[0]:7.0f} s   {br:6.0f}      {100*E["s2_std"][i]:6.2f}     {100*E["s2_fps15"][i]:6.2f}     {b30:4.1f} / {b15:4.1f}')
