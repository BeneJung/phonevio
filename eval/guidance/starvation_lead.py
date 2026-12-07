# starvation_lead.py <scratch dir with tracks> <data/raw> <runs dir>: does "turning without parallax" warn
# before a map loss? From what the live tracker has per frame: over the last second, the angle the camera
# turned (gyro) and the median change of the tracks' directions with the gyro's rotation taken out (the
# parallax gained). Warning: turned >= 5 deg and parallax under a level. Same criterion as smear_lead.py.
# Also the app's own "move sideways" hint (guidance.csv code warn_spot), measured the same way.
import re, sys
import numpy as np

SCR, RAW, RS = sys.argv[1], sys.argv[2], sys.argv[3]
RECS = ['74f9907916', '5027634d8d', '77140aa721']
DELAY = 0.015


def rotvec_to_R(w):
    a = np.linalg.norm(w)
    if a < 1e-12:
        return np.eye(3)
    k = w / a
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def lead_stats(series, label):
    for L, ts, warn, losses_all in series:
        pass
    print(label)
    by_level = {}
    for name, ti, warn, losses in series:
        by_level.setdefault(name, []).append((ti, warn, losses))
    for name, items in by_level.items():
        leads, warned, n, false, above, total = [], 0, 0, 0, 0.0, 0.0
        for ti, w, losses in items:
            dt = np.diff(ti, prepend=ti[0])
            above += dt[w].sum(); total += dt.sum()
            ups = np.flatnonzero(w[1:] & ~w[:-1]) + 1
            false += sum(1 for u in ups if not any(0 <= tl - ti[u] <= 1.5 for tl in losses))
            for tl in losses:
                n += 1
                m = (ti >= tl - 0.3) & (ti <= tl)
                if not w[m].any():
                    leads.append(0.0); continue
                warned += 1
                i = np.flatnonzero(m & w)[-1]
                while i > 0 and w[i - 1] and tl - ti[i - 1] <= 3: i -= 1
                leads.append(tl - ti[i])
        print(f"  {name:28s}: on before {100*warned/max(n,1):3.0f} % of {n} losses, median lead {np.median(leads):.2f} s, "
              f"on {100*above/max(total,1e-9):3.0f} % of the time, rises with no loss in 1.5 s: {false}")


series_par, series_spot = [], []
for rec in RECS:
    tracks = np.genfromtxt(f'{SCR}/dist/{rec}.tracks.csv', delimiter=',', skip_header=1)
    frames = np.genfromtxt(f'{SCR}/dist/{rec}.tracks.csv.frames', delimiter=',', skip_header=1)
    imu = np.genfromtxt(f'{RAW}/phone-2026-11-30/{rec}/imu.csv', delimiter=',', skip_header=1)
    ti, gyro_dev = imu[:, 0], imu[:, 4:7]
    gyro = np.stack([-gyro_dev[:, 1], -gyro_dev[:, 0], -gyro_dev[:, 2]], 1)   # device -> camera axes
    # orientation (world <- camera) at every IMU sample
    Rs = [np.eye(3)]
    for i in range(1, len(ti)):
        Rs.append(Rs[-1] @ rotvec_to_R(gyro[i - 1] * (ti[i] - ti[i - 1])))
    Rs = np.array(Rs)
    ft = frames[:, 1]
    idx = np.clip(np.searchsorted(ti, ft + DELAY), 0, len(ti) - 1)
    Rf = Rs[idx]
    by_frame = {}
    for fr, tid, x, y in tracks:
        by_frame.setdefault(int(fr), {})[int(tid)] = (x, y)
    par, turned, tk = [], [], []
    for k in range(len(ft)):
        j = np.searchsorted(ft, ft[k] - 1.0)
        if ft[k] - ft[0] < 1.0 or j >= k:
            continue
        fx, fy, cx, cy = frames[k, 2:6]
        a, b = by_frame.get(j, {}), by_frame.get(k, {})
        common = [i for i in b if i in a]
        tk.append(ft[k])
        turned.append(np.degrees(np.arccos(np.clip((np.trace(Rf[j].T @ Rf[k]) - 1) / 2, -1, 1))))
        if len(common) < 10:
            par.append(np.nan); continue
        fxj, fyj, cxj, cyj = frames[j, 2:6]
        dj = np.array([[(a[i][0] - cxj) / fxj, (a[i][1] - cyj) / fyj, 1] for i in common])
        dk = np.array([[(b[i][0] - cx) / fx, (b[i][1] - cy) / fy, 1] for i in common])
        wj = (Rf[j] @ (dj / np.linalg.norm(dj, axis=1, keepdims=True)).T).T
        wk = (Rf[k] @ (dk / np.linalg.norm(dk, axis=1, keepdims=True)).T).T
        par.append(np.degrees(np.median(np.arccos(np.clip((wj * wk).sum(1), -1, 1)))))
    tk, par, turned = np.array(tk), np.array(par), np.array(turned)
    t0 = ft[0]
    losses = []
    for s in (0, 1, 2):
        losses.append([t0 + float(m) for m in re.findall(r'frame \d+ \(([\d.]+) s\): map lost', open(f'{RS}/base3/{rec}_{s}.txt.log').read())])
    print(f"{rec}: turned per second median {np.median(turned):.1f} deg; parallax gained per second median {np.nanmedian(par):.2f} deg")
    for L in (0.25, 0.5, 1.0, 2.0):
        warn = (turned >= 5) & (np.nan_to_num(par, nan=0) < L)
        for ls in losses:
            series_par.append((f'turned >= 5 deg, parallax < {L}', tk, warn, ls))
    g = np.genfromtxt(f'{RAW}/phone-2026-11-30/{rec}/guidance.csv', delimiter=',', names=True, dtype=None, encoding=None, autostrip=True)
    for ls in losses:
        series_spot.append(('app hint warn_spot', g['timestamp'].astype(float), g['code'] == 'warn_spot', ls))
lead_stats(series_par, 'parallax starvation (losses of 3 seeds x 3 recordings):')
lead_stats(series_spot, "the app's hint:")
