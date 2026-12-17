# holdout.py <scratch> <recording folder>: the held-out test (d) on one new recording. Both rates at seeds
# 25-29 (labels ho_std, ho_fps15), and the stitched path of step 4b: every frame, every second frame where
# guidance.csv's brightness (the agreed measure), smoothed over 1 s, stays under 30 for at least 4 s;
# shift joins over the poses both runs share within 1 s of a cut (frames matched within 10 ms).
import sys, re, subprocess, statistics as st
import numpy as np
S, REC = sys.argv[1], sys.argv[2]
name = REC.rstrip('/').split('/')[-1]
SEEDS = [25, 26, 27, 28, 29]


def load(path):
    return {int(round(r[0])): r for r in np.loadtxt(path)}


def errors(files):
    o = subprocess.run([S + '/reference_check', REC] + files, capture_output=True, text=True).stdout
    return [float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x', o)][:len(files)]


def breaks(path):
    return len(re.findall(r'map segment \d+ started', open(path + '.log').read()))


g = np.genfromtxt(REC + '/guidance.csv', delimiter=',', names=True, dtype=None, encoding=None, autostrip=True)
tb, b = g['timestamp'].astype(float), g['brightness'].astype(float)
k = max(1, int(round(1.0 / np.median(np.diff(tb)))))
sm = np.convolve(b, np.ones(k) / k, mode='same')
dim = sm < 30
stretches, start = [], 0
for i in range(1, len(dim) + 1):
    if i == len(dim) or dim[i] != dim[start]:
        stretches.append([tb[start], tb[i - 1], bool(dim[start])]); start = i
stretches = [s for s in stretches if not s[2] or s[1] - s[0] >= 4.0]   # dim stretches of at least 4 s
dims = [(a, c) for a, c, d in stretches if d]
print(f'{name}: dim stretches (brightness under 30 over 1 s, at least 4 s): ' + ', '.join(f'{a - tb[0]:.1f}-{c - tb[0]:.1f} s' for a, c in dims))

files = []
for s in SEEDS:
    r30, r15 = load(f'{S}/r7/ho_std/{name}_{s}.txt'), load(f'{S}/r7/ho_fps15/{name}_{s}.txt')
    k30 = np.array(sorted(r30))
    moved = {}
    for key in r15:   # the 30-fps run on the 15-fps run's frames (each run estimated its own delay)
        j = np.searchsorted(k30, key)
        c = min((abs(int(k30[x]) - key), int(k30[x])) for x in (j - 1, j) if 0 <= x < len(k30))
        if c[0] <= 10_000_000:
            row = r30[c[1]].copy(); row[0] = key; moved[key] = row
    r30 = moved
    out = {}
    def put(run, a, c):
        keys = sorted(key for key in run if a <= key * 1e-9 < c)
        if not out:
            for key in keys: out[key] = run[key].copy()
            return
        shared = [key for key in run if key in out and abs(key * 1e-9 - a) <= 1.0]
        off = np.mean([out[key][1:4] - run[key][1:4] for key in shared], axis=0) if len(shared) >= 8 else \
            out[max(out)][1:4] - run[keys[0]][1:4]
        for key in keys:
            r = run[key].copy(); r[1:4] = r[1:4] + off; out[key] = r
    cuts = sorted({x for a, c in dims for x in (a, c)})
    bounds = [-1e18] + cuts + [1e18]
    for i in range(len(bounds) - 1):
        lo, hi = bounds[i], bounds[i + 1]
        mid = 0.5 * (max(lo, tb[0]) + min(hi, tb[-1]))
        is_dim = any(a <= mid <= c for a, c in dims)
        put(r15 if is_dim else r30, lo, hi)
    f = f'{S}/r7/ho_stitched_{name}_{s}.txt'
    np.savetxt(f, np.array([out[key] for key in sorted(out)]), fmt=['%d'] + ['%.6f'] * 7); files.append(f)

e30 = errors([f'{S}/r7/ho_std/{name}_{s}.txt' for s in SEEDS])
e15 = errors([f'{S}/r7/ho_fps15/{name}_{s}.txt' for s in SEEDS])
es = errors(files)
b30 = [breaks(f'{S}/r7/ho_std/{name}_{s}.txt') for s in SEEDS]
b15 = [breaks(f'{S}/r7/ho_fps15/{name}_{s}.txt') for s in SEEDS]
for lab, e, br in (('every frame', e30, b30), ('every second frame', e15, b15), ('stitched by brightness', es, None)):
    print(f'  {lab:24s} {st.mean(e):6.1f} cm ({min(e):.1f}-{max(e):.1f})' + (f', breaks {st.median(br):.0f}' if br else ''))
