# oracle.py <runs dir (rs/)> <data/raw>: step 1 of the condition-adaptive study (docs/OWN_VIO.md).
# Per recording: 4-s windows on ARKit's clock. Error of a window: mean, over starts every 0.5 s inside it,
# of |R (our displacement over 2 s) - ARKit's displacement over the same 2 s|, R from the run's whole-path
# rigid fit to ARKit (size untouched). A window counts if every run used has poses in >= 80 % of its
# 0.1-s bins and ARKit's speed over 0.5 s stays under 4 m/s in it.
# Real oracle: per seed, the best of the five settings per window. Null oracle: the standard at five
# seeds, best per window; re-drawn on three seed sets for its spread.
import sys, glob, os
import numpy as np

RS, RAW = sys.argv[1], sys.argv[2]
RECS = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
        '9559250e9a': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
SETTINGS = ['base', 'fps15', 'rot1', 'low40', 'ho_sep']
NULL_SETS = [range(0, 5), range(5, 10), range(10, 15)]
SEEDS = [0, 1, 2]
W, STEP, SPAN = 4.0, 0.5, 2.0


def arkit(rec):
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


for rec in RECS:
    ta, pa = arkit(rec)
    windows = np.arange(ta[0], ta[-1] - W, W)
    # ARKit plausible in the window
    fast = []
    for w0 in windows:
        m = (ta >= w0) & (ta < w0 + W)
        tt, pp = ta[m], pa[m]
        j = np.searchsorted(tt, tt + 0.5)
        k = j < len(tt)
        sp = np.linalg.norm(pp[j[k]] - pp[k], axis=1) / np.maximum(tt[j[k]] - tt[k], 1e-3) if k.any() else np.array([0])
        fast.append(sp.max() >= 4.0)
    fast = np.array(fast)
    E = {}
    for name in SETTINGS:
        for s in range(15):
            f = f'{RS}/{name}/{rec}_{s}.txt'
            if os.path.exists(f):
                e = window_errors(rec, f, ta, pa, windows)
                if e is not None:
                    E[(name, s)] = e
    used = [(n, s) for n in SETTINGS for s in SEEDS] + [('base', s) for g in NULL_SETS for s in g]
    missing = [u for u in used if u not in E]
    if missing:
        print(f'{rec}: missing runs {missing[:6]}{"..." if len(missing) > 6 else ""}')
        continue
    valid = ~fast & np.all([~np.isnan(E[u]) for u in used], axis=0)
    nv = valid.sum()
    cm = lambda e: 100 * e[valid].mean()
    single = {n: np.mean([cm(E[(n, s)]) for s in SEEDS]) for n in SETTINGS}
    real = [100 * np.min([E[(n, s)][valid] for n in SETTINGS], axis=0).mean() for s in SEEDS]
    null = [100 * np.min([E[('base', s)][valid] for s in g], axis=0).mean() for g in NULL_SETS]
    best = min(single, key=single.get)
    spread = max(null) - min(null)
    verdict = 'PASS' if np.mean(real) < np.mean(null) - spread else 'fail'
    print(f'{rec}: {nv} of {len(windows)} windows ({fast.sum()} ARKit too fast, {len(windows) - nv - fast.sum()} short of poses); '
          f'window error cm: ' + ', '.join(f'{n} {single[n]:.2f}' for n in SETTINGS))
    print(f'   best single {best} {single[best]:.2f}; null oracle {np.mean(null):.2f} ({min(null):.2f}-{max(null):.2f}); '
          f'real oracle {np.mean(real):.2f} ({min(real):.2f}-{max(real):.2f}) -> {verdict}')
    # winners per window (seed 0), for the second reading
    win = np.argmin([E[(n, 0)] for n in SETTINGS], axis=0)
    np.save(f'{RS}/oracle_{rec}.npy', {'windows': windows, 'valid': valid, 'winner_seed0': win,
                                        'E': {f'{k[0]}_{k[1]}': v for k, v in E.items()}}, allow_pickle=True)
