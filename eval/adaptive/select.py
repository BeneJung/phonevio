# select.py <scratch> <data/raw>: choosing the best of several runs without ARKit (docs/PLAN.md; user, 1 Dec night).
# Pool per recording: five settings x seeds 20-24 (labels sel_*; final_check writes <path>.seg and the fit's
# scale per map segment). Judges, none using ARKit: J1 rule L (dim share > 20 % -> half rate; a prior on the
# rate), J2 breaks per minute, J3 share located, J4 fit residual (within one rate only), J5 agreement with the
# pool (median over seconds of the distance of the run's step from the median step of all candidates),
# J6a fastest speed over 0.5 s, J6b scatter of the segment scales (sd of their log). ARKit only scores.
import sys, re, glob, subprocess, statistics as st, math
import numpy as np

S, RAW = sys.argv[1], sys.argv[2]
RECS = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
        'c4f26ee668': 'phone-2026-11-30', '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
DIM = {'74f9907916': 33.4, '5027634d8d': 53.2, '77140aa721': 10.7, 'c4f26ee668': 0, '9559250e9a': 0, '1b44435d50': 0, '76f5cdbb01': 0}  # dim_share.py
SETTINGS = {'sel_std': 30, 'sel_fps15': 15, 'sel_rot1': 30, 'sel_low40': 30, 'sel_ho': 30}
SEEDS = [20, 21, 22, 23, 24]


def spearman(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if np.std(a) == 0 or np.std(b) == 0: return float('nan')
    return np.corrcoef(np.argsort(np.argsort(a)), np.argsort(np.argsort(b)))[0, 1]


def run_info(lab, rec, s):
    f = f'{S}/r7/{lab}/{rec}_{s}.txt'
    seg = np.loadtxt(f + '.seg'); tr = np.loadtxt(f); log = open(f + '.log').read()
    keys = np.round(seg[:, 0]).astype(np.int64); loc = (seg[:, 1] > 0) & (seg[:, 3] > 0); sg = seg[:, 2].astype(int)
    t = keys * 1e-9; dur = max(t[-1] - t[0], 1e-3)
    L = np.flatnonzero(loc)
    gaps = [t[L[k + 1]] - t[L[k]] for k in range(len(L) - 1) if sg[L[k]] != sg[L[k + 1]]]
    res = [float(m) for m in re.findall(r'fit residual ([\d.]+) m', log)]
    m = re.search(r'scale per map segment:(.*)', log)
    scales = [float(x.split(':')[1]) for x in m[1].split()] if m else []
    scales = [x for x in scales if x > 0]
    tt, p = tr[:, 0] * 1e-9, tr[:, 1:4]
    j = np.searchsorted(tt, tt + 0.5); ok = j < len(tt)
    fastest = (np.linalg.norm(p[j[ok]] - p[ok], axis=1) / np.maximum(tt[j[ok]] - tt[ok], 1e-3)).max() if ok.any() else 0
    return dict(file=f, rate=SETTINGS[lab], lab=lab, seed=s, breaks=len(gaps) / (dur / 60), longest=max(gaps) if gaps else 0,
                located=loc.mean(), residual=np.mean(res) if res else np.nan, fastest=fastest,
                scale_sd=np.std(np.log(scales)) if len(scales) > 1 else 0.0, traj={int(round(r[0])): r[1:4] for r in tr})


def agreement(runs):
    """J5 per run: median over seconds of |own step - pool's median step| on the 15-fps grid (nearest frame within 10 ms)."""
    grid = sorted(next(r for r in runs if r['rate'] == 15)['traj'])
    mats = []
    for r in runs:
        keys = np.array(sorted(r['traj'])); P = np.full((len(grid), 3), np.nan)
        for i, g in enumerate(grid):
            j = np.searchsorted(keys, g)
            c = [k for k in (j - 1, j) if 0 <= k < len(keys)]
            best = min(c, key=lambda k: abs(keys[k] - g))
            if abs(keys[best] - g) <= 10_000_000: P[i] = r['traj'][int(keys[best])]
        mats.append(np.diff(P, axis=0))
    steps = np.array(mats)                                # runs x steps x 3
    med = np.nanmedian(steps, axis=0)
    sec = np.floor((np.array(grid[:-1]) - grid[0]) * 1e-9).astype(int)
    for r, st_ in zip(runs, steps):
        d = np.linalg.norm(st_ - med, axis=1)
        per = [np.nanmedian(d[sec == w]) for w in np.unique(sec) if np.isfinite(d[sec == w]).any()]
        r['agree'] = np.median(per) if per else np.inf


rows = {}
for rec, g in RECS.items():
    runs = [run_info(lab, rec, s) for lab in SETTINGS for s in SEEDS]
    o = subprocess.run([S + '/reference_check', f'{RAW}/{g}/{rec}'] + [r['file'] for r in runs], capture_output=True, text=True).stdout
    errs = [float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x', o)]
    for r, e in zip(runs, errs): r['err'] = e
    agreement(runs)
    rows[rec] = runs

print('(0) Within one setting: rank correlation over the five seeds between a judge and the error (per recording; nan = no variation)')
for lab in ('sel_std', 'sel_fps15'):
    for key in ('agree', 'fastest', 'scale_sd', 'breaks', 'located', 'residual'):
        cs = []
        for rec in RECS:
            rr = [r for r in rows[rec] if r['lab'] == lab]
            sign = -1 if key == 'located' else 1
            cs.append(spearman([sign * r[key] for r in rr], [r['err'] for r in rr]))
        print(f'   {lab:9s} {key:9s}: ' + ' '.join(f'{c:+.2f}' if c == c else '  nan' for c in cs) + f'   median {np.nanmedian(cs):+.2f}')
    spread = {rec: (min(r['err'] for r in rows[rec] if r['lab'] == lab), max(r['err'] for r in rows[rec] if r['lab'] == lab)) for rec in RECS}
    print(f'   {lab}: range over the seeds (the most a perfect within-setting judge could gain): ' +
          ', '.join(f'{rec[:4]} {a:.1f}-{b:.1f}' for rec, (a, b) in spread.items()))

def better_rate(rec):
    m30 = st.mean(r['err'] for r in rows[rec] if r['lab'] == 'sel_std'); m15 = st.mean(r['err'] for r in rows[rec] if r['lab'] == 'sel_fps15')
    return 15 if m15 < m30 else 30

def rule_rate(rec): return 15 if DIM[rec] > 20 else 30

selectors = {
    'J2 fewest breaks/min': lambda rr, rec: min(rr, key=lambda r: (r['breaks'], -r['located'])),
    'J3 most located': lambda rr, rec: max(rr, key=lambda r: r['located']),
    'J5 nearest the pool': lambda rr, rec: min(rr, key=lambda r: r['agree']),
    'J6a slowest top speed': lambda rr, rec: min(rr, key=lambda r: r['fastest']),
    'J6b steadiest sizes': lambda rr, rec: min(rr, key=lambda r: r['scale_sd']),
    'L + J4 (rate by light, then least residual)': lambda rr, rec: min([r for r in rr if r['rate'] == rule_rate(rec)], key=lambda r: r['residual']),
    'L + J5 (rate by light, then nearest the pool)': lambda rr, rec: min([r for r in rr if r['rate'] == rule_rate(rec)], key=lambda r: r['agree']),
}
print('\n(1) Selectors: chosen run per recording (cm from ARKit), regret against the best of the pool, wrong rate')
base = {'always the standard (mean of its seeds)': {rec: st.mean(r['err'] for r in rows[rec] if r['lab'] == 'sel_std') for rec in RECS},
        'rule L alone (mean of its seeds)': {rec: st.mean(r['err'] for r in rows[rec] if r['lab'] == ('sel_fps15' if rule_rate(rec) == 15 else 'sel_std')) for rec in RECS},
        'oracle (best of 25)': {rec: min(r['err'] for r in rows[rec]) for rec in RECS}}
seedmeans = [st.mean(next(r['err'] for r in rows[rec] if r['seed'] == s and r['lab'] == ('sel_fps15' if rule_rate(rec) == 15 else 'sel_std')) for rec in RECS) for s in SEEDS]
for name, v in base.items():
    print(f'   {name:46s} mean {st.mean(v.values()):5.1f}  ' + ' '.join(f'{rec[:4]} {x:5.1f}' for rec, x in v.items()))
print(f'   rule L, mean over the seven per seed: {", ".join(f"{x:.1f}" for x in seedmeans)} (spread {min(seedmeans):.1f}-{max(seedmeans):.1f})')
std_max = {rec: max(r['err'] for r in rows[rec] if r['lab'] == 'sel_std') for rec in RECS}
for name, f in selectors.items():
    ch = {rec: f(rows[rec], rec) for rec in RECS}
    mean = st.mean(c['err'] for c in ch.values())
    regret = st.mean(c['err'] - base['oracle (best of 25)'][rec] for rec, c in ch.items())
    wrong = sum(c['rate'] != better_rate(rec) for rec, c in ch.items())
    worse = [rec[:4] for rec, c in ch.items() if c['err'] > std_max[rec]]
    ok = mean < min(seedmeans) and not worse
    print(f'   {name:46s} mean {mean:5.1f}  ' + ' '.join(f'{rec[:4]} {c["err"]:5.1f}' for rec, c in ch.items()) +
          f'  | regret {regret:4.1f}, wrong rate {wrong}/7, worse than the standard\'s range: {",".join(worse) or "none"} -> {"PASS" if ok else "fail"}')

# For learned.py: every run's judges and error, without the paths.
np.save(f'{S}/select_rows.npy', {rec: [{k: v for k, v in r.items() if k != 'traj'} for r in rr] for rec, rr in rows.items()}, allow_pickle=True)
