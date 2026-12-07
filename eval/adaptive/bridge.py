# bridge.py <scratch> <data/raw> <label>: is step 4e (one fit over several runs, tied where their maps overlap)
# worth building? From runs of one setting at seeds 20-24 (final_check writes <path>.seg beside each path).
# (1) Local agreement of two runs: per second, the ratio of their displacement lengths over pairs of frames
#     about 0.75 s apart that both located from their current maps; median and scatter (interquartile range
#     over the median) of the ratios in that second, binned by the age of the younger of the two maps.
# (2) Breaks of a run A: from the last located frame of one map to the first of the next. Bridgeable by B if
#     B has one map located at both ends of the break, older than T at its start, and B agrees with A within
#     5 % scatter over the second before the break (A's old map) and the second after (A's new map).
#     Reported per recording for K = 2 (one other run), 3 and 5.
import sys, itertools, statistics as st
import numpy as np

S, RAW, LAB = sys.argv[1], sys.argv[2], sys.argv[3]
RECS = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
        'c4f26ee668': 'phone-2026-11-30', '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
SEEDS = [20, 21, 22, 23, 24]
BINS = [(0, 1), (1, 2), (2, 4), (4, 8), (8, 1e9)]


def load(rec, s):
    seg = np.loadtxt(f'{S}/r7/{LAB}/{rec}_{s}.txt.seg')
    tr = np.loadtxt(f'{S}/r7/{LAB}/{rec}_{s}.txt')
    pos = {int(round(r[0])): r[1:4] for r in tr}
    t = seg[:, 0] * 1e-9
    loc = seg[:, 1].astype(bool) & (seg[:, 3] > 0)
    sg = seg[:, 2].astype(int)
    keys = [int(round(x)) for x in seg[:, 0]]
    p = np.array([pos.get(k, [np.nan] * 3) for k in keys])
    loc &= ~np.isnan(p[:, 0])
    age = np.full(len(t), np.nan)
    first = {}
    for k in range(len(t)):
        if loc[k]:
            first.setdefault(sg[k], t[k]); age[k] = t[k] - first[sg[k]]
    return dict(t=t, loc=loc, seg=sg, p=p, age=age)


def ratios(A, B, k0, k1, step=2):
    """Ratios |dA| / |dB| over pairs (i, j) with i in [k0, k1), j about 0.75 s later, both runs located in one map."""
    t = A['t']; out = []
    for i in range(k0, k1, step):
        j = np.searchsorted(t, t[i] + 0.75)
        if j >= len(t) or t[j] - t[i] > 1.0: continue
        if not (A['loc'][i] and A['loc'][j] and B['loc'][i] and B['loc'][j]): continue
        if A['seg'][i] != A['seg'][j] or B['seg'][i] != B['seg'][j]: continue
        dA, dB = np.linalg.norm(A['p'][j] - A['p'][i]), np.linalg.norm(B['p'][j] - B['p'][i])
        if dB > 0.02: out.append(dA / dB)
    return out


def scatter(r):
    if len(r) < 5: return np.nan
    q1, q2, q3 = np.percentile(r, [25, 50, 75])
    return (q3 - q1) / q2


binned = {b: [] for b in BINS}
runs = {rec: {s: load(rec, s) for s in SEEDS} for rec in RECS}
for rec in RECS:
    for a, b in itertools.combinations(SEEDS, 2):
        A, B = runs[rec][a], runs[rec][b]
        t = A['t']
        sec = np.floor(t - t[0]).astype(int)
        for w in np.unique(sec):
            idx = np.flatnonzero(sec == w)
            sc = scatter(ratios(A, B, idx[0], idx[-1] + 1))
            ages = [A['age'][idx[0]], B['age'][idx[0]]]
            if np.isnan(sc) or any(np.isnan(ages)): continue
            young = min(ages)
            for lo, hi in BINS:
                if lo <= young < hi: binned[(lo, hi)].append(sc)
print(f'{LAB}: (1) scatter of the ratio between two runs, per second, by the younger map\'s age (all recordings, all seed pairs):')
T = None
for lo, hi in BINS:
    v = binned[(lo, hi)]
    if v:
        med = np.median(v)
        print(f'   age {lo:>4}-{hi if hi < 1e8 else "":<4} s: median scatter {100*med:5.1f} %, under 5 % in {100*np.mean(np.array(v) < 0.05):4.0f} % of {len(v)} seconds')
        if T is None and med < 0.05: T = lo
T = 8.0 if T is None else T
print(f'   -> age threshold T = {T} s (first bin whose median scatter is under 5 %)')

def bridgeable(A, B, e, s, Tmin):
    # B located at both ends in one map, older than Tmin at the break's start, agreeing on both sides
    if not (B['loc'][e] and B['loc'][s]) or B['seg'][e] != B['seg'][s]: return False
    if B['age'][e] < Tmin: return False
    t = A['t']
    # pairs starting in the 2 s before the break and ending by it (A's old map), and starting in the
    # 1.25 s after it (A's new map)
    before = scatter(ratios(A, B, np.searchsorted(t, t[e] - 2.0), np.searchsorted(t, t[e] - 0.75) + 1, step=1))
    after = scatter(ratios(A, B, s, np.searchsorted(t, t[s] + 1.25), step=1))
    return (before == before and before < 0.05) and (after == after and after < 0.05)

print(f'{LAB}: (2) breaks bridgeable (T = {T} s; and with no age required)')
for rec in RECS:
    res = {2: [], 3: [], 5: []}; res0 = {2: [], 3: [], 5: []}; nbreaks = 0
    for i, a in enumerate(SEEDS):
        A = runs[rec][a]
        L = np.flatnonzero(A['loc'])
        breaks = [(L[k], L[k + 1]) for k in range(len(L) - 1) if A['seg'][L[k]] != A['seg'][L[k + 1]]]
        nbreaks += len(breaks)
        others = [SEEDS[(i + d) % 5] for d in range(1, 5)]
        for e, s in breaks:
            ok = [bridgeable(A, runs[rec][b], e, s, T) for b in others]
            ok0 = [bridgeable(A, runs[rec][b], e, s, 0.0) for b in others]
            for K, n in ((2, 1), (3, 2), (5, 4)):
                res[K].append(any(ok[:n])); res0[K].append(any(ok0[:n]))
    if nbreaks == 0:
        print(f'   {rec}: no breaks'); continue
    print(f'   {rec}: {nbreaks / 5:.0f} breaks per run; bridgeable K=2 {100*np.mean(res[2]):3.0f} %, K=3 {100*np.mean(res[3]):3.0f} %, '
          f'K=5 {100*np.mean(res[5]):3.0f} %  (no age required: {100*np.mean(res0[2]):3.0f} / {100*np.mean(res0[3]):3.0f} / {100*np.mean(res0[5]):3.0f} %)')


# Across settings: can runs of a second label (e.g. every second frame) bridge the breaks of the first?
if len(sys.argv) > 4:
    LAB2 = sys.argv[4]
    def load_on(rec, s, keys):
        seg = np.loadtxt(f'{S}/r7/{LAB2}/{rec}_{s}.txt.seg')
        tr = np.loadtxt(f'{S}/r7/{LAB2}/{rec}_{s}.txt')
        pos = {int(round(r[0])): r[1:4] for r in tr}
        info = {int(round(r[0])): r for r in seg}
        t = keys * 1e-9
        loc = np.zeros(len(keys), bool); sg = np.full(len(keys), -1); p = np.full((len(keys), 3), np.nan)
        for k, key in enumerate(keys):
            r = info.get(int(key))
            if r is not None and r[1] > 0 and r[3] > 0 and int(key) in pos:
                loc[k] = True; sg[k] = int(r[2]); p[k] = pos[int(key)]
        age = np.full(len(t), np.nan); first = {}
        for k in range(len(t)):
            if loc[k]: first.setdefault(sg[k], t[k]); age[k] = t[k] - first[sg[k]]
        return dict(t=t, loc=loc, seg=sg, p=p, age=age)
    print(f'{LAB}: (3) breaks bridged by runs of {LAB2} (same seeds and others; nearest shared frame)')
    for rec in RECS:
        res = {1: [], 3: [], 5: []}; nb = 0
        for i, a in enumerate(SEEDS):
            A = runs[rec][a]
            keys = np.round(np.loadtxt(f'{S}/r7/{LAB}/{rec}_{a}.txt.seg')[:, 0]).astype(np.int64)
            Bs = [load_on(rec, SEEDS[(i + d) % 5], keys) for d in range(5)]
            L = np.flatnonzero(A['loc'])
            breaks = [(L[k], L[k + 1]) for k in range(len(L) - 1) if A['seg'][L[k]] != A['seg'][L[k + 1]]]
            nb += len(breaks)
            for e, s in breaks:
                # the break's ends may fall on frames the other label skipped: take the nearest shared ones
                ee = next((k for k in range(e, max(-1, e - 3), -1) if Bs[0]['loc'][k] or k == e - 2), e)
                ok = []
                for B in Bs:
                    e2 = next((k for k in (e, e - 1) if B['loc'][k]), e)
                    s2 = next((k for k in (s, s + 1) if s + 1 < len(B['loc']) and B['loc'][k]), s)
                    ok.append(bridgeable(A, B, e2, s2, 0.0) if B['loc'][e2] and B['loc'][s2] else False)
                for K in (1, 3, 5):
                    res[K].append(any(ok[:K]))
        if nb:
            print(f'   {rec}: {nb / 5:.0f} breaks per run; bridged by {LAB2} runs: 1 run {100*np.mean(res[1]):3.0f} %, 3 runs {100*np.mean(res[3]):3.0f} %, 5 runs {100*np.mean(res[5]):3.0f} %')
