# oracle_lib.py: the window error of oracle.py, importable (same definitions).
import numpy as np
W, STEP, SPAN = 4.0, 0.5, 2.0
RECS = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
        '9559250e9a': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
RAW = None
def arkit(rec):
    global RAW
    od = np.genfromtxt(f'{RAW}/{RECS[rec]}/{rec}/odometry.csv', delimiter=',', skip_header=1)
    return od[:, 0], od[:, 2:5]


def at(ts, xs, tq):
    return np.stack([np.interp(tq, ts, xs[:, k]) for k in range(3)], -1)


def window_errors(rec, path, ta, pa, windows):
    tr = np.loadtxt(path)
    if tr.ndim < 2 or len(tr) < 10:
        return None
    t, p = tr[:, 0] * 1e-9, tr[:, 1:4]
    ok = (t >= ta[0]) & (t <= ta[-1])
    t, p = t[ok], p[ok]
    q = at(ta, pa, t)
    mp, mq = p.mean(0), q.mean(0)
    U, _, Vt = np.linalg.svd((p - mp).T @ (q - mq))
    Dm = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = (U @ Dm @ Vt).T
    out = []
    for w0 in windows:
        bins = np.floor((t[(t >= w0) & (t < w0 + W)] - w0) / 0.1)
        cover = len(np.unique(bins)) / (W / 0.1)
        errs = []
        for s in np.arange(w0, w0 + W - 1e-9, STEP):
            i0, i1 = np.searchsorted(t, s), np.searchsorted(t, s + SPAN)
            if i0 >= len(t) or i1 >= len(t) or abs(t[i0] - s) > 0.05 or abs(t[i1] - s - SPAN) > 0.05:
                continue
            ours = R @ (p[i1] - p[i0])
            ref = at(ta, pa, np.array([t[i1]]))[0] - at(ta, pa, np.array([t[i0]]))[0]
            errs.append(np.linalg.norm(ours - ref))
        out.append((np.mean(errs) if errs and cover >= 0.8 else np.nan))
    return np.array(out)


