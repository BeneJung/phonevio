# consensus.py <scratch> <data/raw> <K> <label> [label2]: step 4f-4, consensus instead of selection.
# K untouched runs (seeds 20..20+K-1) of one or two settings share the gyro's orientation and the first
# camera frame. Per step between neighbouring frames of the grid (the 15-fps frames if two rates are
# pooled), the component-wise median over the runs of their displacement, using runs located at both
# ends whose map is older than 1.5 s; else runs located at both ends; else every run with a position
# there (carried by the accelerometer). The path is the sum of those steps. Also, per second, how much
# the runs disagree (median absolute deviation of their steps, cm/s), as a reliability sign without ARKit.
import sys, re, subprocess, statistics as st, itertools
import numpy as np

S, RAW, K = sys.argv[1], sys.argv[2], int(sys.argv[3])
LABS = sys.argv[4:]
RECS = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
        'c4f26ee668': 'phone-2026-11-30', '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
SEEDS = list(range(20, 20 + K))


def load(lab, rec, s):
    seg = np.loadtxt(f'{S}/r7/{lab}/{rec}_{s}.txt.seg')
    tr = np.loadtxt(f'{S}/r7/{lab}/{rec}_{s}.txt')
    pos = {int(round(r[0])): r[1:4] for r in tr}
    keys = [int(round(x)) for x in seg[:, 0]]
    loc = (seg[:, 1] > 0) & (seg[:, 3] > 0)
    sg = seg[:, 2].astype(int)
    age, first = {}, {}
    for k, key in enumerate(keys):
        if loc[k]:
            first.setdefault(sg[k], key); age[key] = (key - first[sg[k]]) * 1e-9
    return {key: (pos.get(key), bool(loc[k]), age.get(key, -1.0)) for k, key in enumerate(keys)}


def errors(rec, files):
    o = subprocess.run([S + '/reference_check', f'{RAW}/{RECS[rec]}/{rec}'] + files, capture_output=True, text=True).stdout
    return [float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x', o)][:len(files)]


name = '+'.join(LABS)
print(f'consensus of K = {K} runs per setting ({name}); single runs: their range; consensus path')
for rec in RECS:
    runs = [load(lab, rec, s) for lab in LABS for s in SEEDS]
    # Each run estimates its own camera delay, so its time stamps can differ by a few ms: every run is
    # put on the grid (the 15-fps frames if two rates are pooled: the last label) by the nearest frame
    # within 10 ms.
    grid = sorted(runs[-1].keys() if len(LABS) > 1 else runs[0].keys())
    def regrid(r):
        keys = np.array(sorted(r))
        out = {}
        for g in grid:
            j = np.searchsorted(keys, g)
            best = min((abs(keys[c] - g), keys[c]) for c in (j - 1, j) if 0 <= c < len(keys))
            if best[0] <= 10_000_000: out[g] = r[int(best[1])]
        return out
    runs = [regrid(r) for r in runs]
    grid = [k for k in grid if all(k in r for r in runs)]
    path = [np.zeros(3)]; used = {0: 0, 1: 0, 2: 0, 3: 0}; dis = []
    for a, b in zip(grid, grid[1:]):
        steps, tier = [], None
        for level in (0, 1, 2):
            steps = []
            for r in runs:
                pa, la, aa = r[a]; pb, lb, _ = r[b]
                if pa is None or pb is None: continue
                if level == 0 and not (la and lb and aa >= 1.5): continue
                if level == 1 and not (la and lb): continue
                steps.append(pb - pa)
            if steps: tier = level; break
        if not steps:
            path.append(path[-1]); used[3] += 1; continue
        steps = np.array(steps); used[tier] += 1
        path.append(path[-1] + np.median(steps, axis=0))
        if len(steps) >= 2:   # with two runs the median absolute deviation is half their difference
            mad = np.median(np.abs(steps - np.median(steps, axis=0)), axis=0)
            dis.append((a * 1e-9, np.linalg.norm(mad) / max((b - a) * 1e-9, 1e-3)))
    # write: orientation of the first run (only positions are compared)
    first = np.loadtxt(f'{S}/r7/{LABS[0]}/{rec}_{SEEDS[0]}.txt')
    q = {int(round(r[0])): r[4:8] for r in first}
    out = f'{S}/r7/consensus_{name}_{K}_{rec}.txt'
    with open(out, 'w') as f:
        for k, p in zip(grid, path):
            qq = q.get(k, [0, 0, 0, 1])
            f.write('%d %.7f %.7f %.7f %.7f %.7f %.7f %.7f\n' % (k, p[0], p[1], p[2], *qq))
    singles = []
    for lab in LABS:
        singles += errors(rec, [f'{S}/r7/{lab}/{rec}_{s}.txt' for s in SEEDS])
    ec = errors(rec, [out])
    lengths = []
    for lab in LABS:
        for s in SEEDS:
            tr = np.loadtxt(f'{S}/r7/{lab}/{rec}_{s}.txt')[:, 1:4]; lengths.append(np.linalg.norm(np.diff(tr, axis=0), axis=1).sum())
    plen = np.linalg.norm(np.diff(np.array(path), axis=0), axis=1).sum()
    n = sum(used.values())
    print(f'  {rec}: single {st.mean(singles):.1f} ({min(singles):.1f}-{max(singles):.1f}); consensus {ec[0] if ec else float("nan"):.1f}; '
          f'path {plen:.2f} m (single {min(lengths):.2f}-{max(lengths):.2f}); steps from old maps {100*used[0]/n:.0f} %, young {100*used[1]/n:.0f} %, '
          f'carried {100*used[2]/n:.0f} %, none {100*used[3]/n:.0f} %; disagreement median {np.median([d for _, d in dis]) if dis else float("nan"):.3f} m/s')
    np.save(f'{S}/r7/consensus_dis_{name}_{K}_{rec}.npy', np.array(dis))
