# learned.py <scratch> <data/raw>: does a learned judge choose better than the hand-made ones? (user, 1 Dec night)
# L1, per run: ridge regression and a depth-2 regression tree on five run-level inputs, each standardised
# within its recording, predicting the run's log error standardised within its recording; trained on six
# recordings, choosing on the seventh (all seven folds). Inputs: (1) half rate x (dim share - 20 %) / 20 %,
# the rule-L prior; (2) agreement with the pool; (3) fit residual within its rate; (4) breaks per minute;
# (5) fastest speed. Seven scenes are all the independent data, so nothing larger.
# L2, per second: ridge on what is known in a second without ARKit (brightness, map age, time since the
# last break, turn rate, half rate) predicting the log of the run's 2-s displacement error in that second;
# a run's score is its mean predicted error; leave one recording out. Disagreement with the pool per second
# and the fitting points are not in it (not stored per second).
import sys, os, statistics as st, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
S, RAW = sys.argv[1], sys.argv[2]
rows = np.load(f'{S}/select_rows.npy', allow_pickle=True).item()
DIM = {'74f9907916': 33.4, '5027634d8d': 53.2, '77140aa721': 10.7, 'c4f26ee668': 0, '9559250e9a': 0, '1b44435d50': 0, '76f5cdbb01': 0}
RECS = list(rows)
NAMES = ['rate prior', 'agreement', 'residual (in rate)', 'breaks/min', 'fastest']


def z(v):
    v = np.asarray(v, float); s = v.std()
    return (v - v.mean()) / s if s > 0 else v * 0


def features(rec):
    rr = rows[rec]
    prior = np.array([(1.0 if r['rate'] == 15 else -1.0) * (DIM[rec] - 20) / 20 for r in rr])
    res = np.zeros(len(rr))
    for rate in (15, 30):
        idx = [i for i, r in enumerate(rr) if r['rate'] == rate]
        res[idx] = z([rr[i]['residual'] for i in idx])
    X = np.column_stack([prior, z([r['agree'] for r in rr]), res, z([r['breaks'] for r in rr]), z([r['fastest'] for r in rr])])
    y = z(np.log([max(r['err'], 0.05) for r in rr]))
    return X, y


def ridge(X, y, lam=1.0):
    return np.linalg.solve(X.T @ X + lam * np.eye(X.shape[1]), X.T @ y)


def tree(X, y, depth=2):
    """depth-2 regression tree: (feature, threshold, left, right) or a leaf value"""
    if depth == 0 or len(y) < 10: return float(y.mean())
    best = None
    for f in range(X.shape[1]):
        for th in np.unique(np.percentile(X[:, f], [20, 35, 50, 65, 80])):
            l = X[:, f] <= th
            if l.sum() < 5 or (~l).sum() < 5: continue
            cost = ((y[l] - y[l].mean()) ** 2).sum() + ((y[~l] - y[~l].mean()) ** 2).sum()
            if best is None or cost < best[0]: best = (cost, f, th, l)
    if best is None: return float(y.mean())
    _, f, th, l = best
    return (f, th, tree(X[l], y[l], depth - 1), tree(X[~l], y[~l], depth - 1))


def predict(t, x):
    while isinstance(t, tuple): t = t[2] if x[t[0]] <= t[1] else t[3]
    return t


def show(t, ind='   '):
    if not isinstance(t, tuple): return f'{ind}leaf {t:+.2f}\n'
    return f'{ind}{NAMES[t[0]]} <= {t[1]:+.2f}:\n' + show(t[2], ind + '  ') + f'{ind}else:\n' + show(t[3], ind + '  ')


data = {rec: features(rec) for rec in RECS}
oracle = {rec: min(r['err'] for r in rows[rec]) for rec in RECS}
chosen = {'L1 ridge': {}, 'L1 tree': {}}
weights = []
for rec in RECS:
    X = np.vstack([data[o][0] for o in RECS if o != rec]); y = np.concatenate([data[o][1] for o in RECS if o != rec])
    w = ridge(X, y); weights.append(w)
    t = tree(X, y)
    Xt = data[rec][0]
    chosen['L1 ridge'][rec] = rows[rec][int(np.argmin(Xt @ w))]
    chosen['L1 tree'][rec] = rows[rec][int(np.argmin([predict(t, x) for x in Xt]))]
print('L1 ridge weights (mean over the seven folds; negative = this input makes a run look better):')
for n, m, s in zip(NAMES, np.mean(weights, 0), np.std(weights, 0)):
    print(f'   {n:20s} {m:+.2f} (+-{s:.2f})')
print('L1 tree trained on all seven (for reading only):')
print(show(tree(np.vstack([data[r][0] for r in RECS]), np.concatenate([data[r][1] for r in RECS]))), end='')


# ---- L2, per second
import oracle_lib as L
import cv2
L.RAW = RAW; L.W = 1.0; L.STEP = 0.25
L.RECS.update({'c4f26ee668': 'phone-2026-11-30', '1b44435d50': 'stray-nolidar'})
GROUP = L.RECS


def brightness(rec):
    od = np.genfromtxt(f'{RAW}/{GROUP[rec]}/{rec}/odometry.csv', delimiter=',', skip_header=1)
    cap = cv2.VideoCapture(f'{RAW}/{GROUP[rec]}/{rec}/rgb.mp4'); m = []
    while True:
        ok, fr = cap.read()
        if not ok: break
        m.append(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)[::8, ::8].mean())
    n = min(len(m), len(od)); return od[:n, 0], np.array(m[:n])


per = {}
for rec in RECS:
    ta, pa = L.arkit(rec)
    windows = np.arange(ta[0], ta[-1] - 1.0, 1.0)
    tb, b = brightness(rec)
    imu = np.genfromtxt(f'{RAW}/{GROUP[rec]}/{rec}/imu.csv', delimiter=',', skip_header=1)
    gyro_t, gyro_w = imu[:, 0], np.linalg.norm(imu[:, 4:7], axis=1)
    feats, targ, owner = [], [], []
    for i, r in enumerate(rows[rec]):
        err = L.window_errors(rec, r['file'], ta, pa, windows)
        seg = np.loadtxt(r['file'] + '.seg'); t = seg[:, 0] * 1e-9; loc = (seg[:, 1] > 0) & (seg[:, 3] > 0); sg = seg[:, 2].astype(int)
        first, last_break, age, since = {}, -1e9, np.full(len(t), np.nan), np.full(len(t), np.nan)
        prev = None
        for k in range(len(t)):
            if loc[k]:
                if prev is not None and sg[k] != prev: last_break = t[k]
                first.setdefault(sg[k], t[k]); age[k] = t[k] - first[sg[k]]; since[k] = t[k] - last_break; prev = sg[k]
        for wi, w0 in enumerate(windows):
            if not np.isfinite(err[wi]): continue
            m = (t >= w0) & (t < w0 + 1); mb = (tb >= w0) & (tb < w0 + 1); mg = (gyro_t >= w0) & (gyro_t < w0 + 1)
            if not m.any() or not mb.any() or not mg.any(): continue
            a = np.nanmin(age[m]) if np.isfinite(age[m]).any() else 0.0
            s_ = np.nanmin(since[m]) if np.isfinite(since[m]).any() else 0.0
            feats.append([np.log1p(b[mb].mean()), np.log1p(min(a, 30)), np.log1p(min(s_, 60)), gyro_w[mg].mean(), 1.0 if r['rate'] == 15 else 0.0,
                          loc[m].mean()])
            targ.append(np.log(max(err[wi], 1e-4))); owner.append(i)
    per[rec] = (np.array(feats), np.array(targ), np.array(owner))
NAMES2 = ['log brightness', 'log map age', 'log time since break', 'turn rate', 'half rate', 'located share']
chosen['L2 ridge per second'] = {}
w2s = []
for rec in RECS:
    X = np.vstack([per[o][0] for o in RECS if o != rec]); y = np.concatenate([per[o][1] for o in RECS if o != rec])
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Xs = np.column_stack([(X - mu) / sd, np.ones(len(X))])
    w = ridge(Xs, y - 0, lam=1.0); w2s.append(w)
    Xt, _, own = per[rec]
    pred = np.column_stack([(Xt - mu) / sd, np.ones(len(Xt))]) @ w
    score = [np.mean(np.exp(pred[own == i])) if (own == i).any() else np.inf for i in range(len(rows[rec]))]
    chosen['L2 ridge per second'][rec] = rows[rec][int(np.argmin(score))]
print('L2 weights (standardised inputs, on the log of the per-second error; mean over the folds):')
for n, m in zip(NAMES2 + ['constant'], np.mean(w2s, 0)):
    print(f'   {n:22s} {m:+.3f}')
print(f'L2 trained on {sum(len(per[r][1]) for r in RECS)} run-seconds')

std_max = {rec: max(r['err'] for r in rows[rec] if r['lab'] == 'sel_std') for rec in RECS}
def better_rate(rec):
    m30 = st.mean(r['err'] for r in rows[rec] if r['lab'] == 'sel_std'); m15 = st.mean(r['err'] for r in rows[rec] if r['lab'] == 'sel_fps15')
    return 15 if m15 < m30 else 30
print('\nLearned selectors (mean over the seven; per recording; regret; wrong rate; worse than the standard\'s range). To pass: under 15.5 (rule L\'s best seed mean) and beating L + J5 (15.5) beyond the spread, none worse.')
for name, ch in chosen.items():
    mean = st.mean(c['err'] for c in ch.values())
    worse = [rec[:4] for rec, c in ch.items() if c['err'] > std_max[rec]]
    print(f'   {name:22s} {mean:5.1f}  ' + ' '.join(f'{rec[:4]} {c["err"]:5.1f}' for rec, c in ch.items()) +
          f'  | regret {st.mean(c["err"] - oracle[rec] for rec, c in ch.items()):4.1f}, wrong rate {sum(c["rate"] != better_rate(rec) for rec, c in ch.items())}/7, '
          f'worse: {",".join(worse) or "none"} -> {"PASS" if mean < 15.5 and not worse else "fail"}')
