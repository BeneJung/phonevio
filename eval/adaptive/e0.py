# e0.py <scratch> <data/raw> <label> [rec]: step 4e-0. For each break of a run A on the recording that another
# seed B covers with one map (located at both ends, same map), the size of A's NEW map over its first 2 s
# compared with ARKit's: (b) as A's own fit sized it, (c) as B's map (old, spanning the break) has it, which
# is what a tie to B would give. Size = median over pairs 0.75 s apart of |our displacement| / |ARKit's|.
# PASS (fixed before): median |log size| of (c) at most half that of (b), and (c) worse than (b) in no more
# than a quarter of the breaks.
import sys
import numpy as np
S, RAW, LAB = sys.argv[1], sys.argv[2], sys.argv[3]
REC = sys.argv[4] if len(sys.argv) > 4 else '74f9907916'
GROUP = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
         '9559250e9a': 'stray-nolidar', '76f5cdbb01': 'stray-se'}[REC]
SEEDS = [20, 21, 22, 23, 24]
od = np.genfromtxt(f'{RAW}/{GROUP}/{REC}/odometry.csv', delimiter=',', skip_header=1)
ta, pa = od[:, 0], od[:, 2:5]
def ark(t): return np.stack([np.interp(t, ta, pa[:, k]) for k in range(3)], -1)
def load(s):
    seg = np.loadtxt(f'{S}/r7/{LAB}/{REC}_{s}.txt.seg'); tr = np.loadtxt(f'{S}/r7/{LAB}/{REC}_{s}.txt')
    pos = {int(round(r[0])): r[1:4] for r in tr}
    keys = [int(round(x)) for x in seg[:, 0]]
    return dict(keys=keys, t=seg[:, 0] * 1e-9, loc=(seg[:, 1] > 0) & (seg[:, 3] > 0), seg=seg[:, 2].astype(int),
                p=np.array([pos.get(k, [np.nan] * 3) for k in keys]))
runs = {s: load(s) for s in SEEDS}
def size(R, idx):
    """median |dR| / |dARKit| over pairs (i, i + 0.75 s) with i in idx, R located at both ends in one map."""
    t = R['t']; out = []
    for i in idx:
        j = np.searchsorted(t, t[i] + 0.75)
        if j >= len(t) or not (R['loc'][i] and R['loc'][j]) or R['seg'][i] != R['seg'][j]: continue
        da = np.linalg.norm(ark(np.array([t[j]]))[0] - ark(np.array([t[i]]))[0])
        if da < 0.03: continue
        out.append(np.linalg.norm(R['p'][j] - R['p'][i]) / da)
    return np.median(out) if len(out) >= 3 else np.nan
b_err, c_err = [], []
for i, a in enumerate(SEEDS):
    A = runs[a]; t = A['t']
    L = np.flatnonzero(A['loc'])
    for k in range(len(L) - 1):
        e, s = L[k], L[k + 1]
        if A['seg'][e] == A['seg'][s]: continue
        new = [j for j in range(s, np.searchsorted(t, t[s] + 2.0)) if A['loc'][j] and A['seg'][j] == A['seg'][s]]
        for d in range(1, 5):
            B = runs[SEEDS[(i + d) % 5]]
            if not (B['loc'][e] and B['loc'][s] and B['seg'][e] == B['seg'][s]): continue
            sb, sc = size(A, new), size(B, new)
            if sb == sb and sc == sc:
                b_err.append(abs(np.log(sb))); c_err.append(abs(np.log(sc)))
            break   # the first covering seed only
b_err, c_err = np.array(b_err), np.array(c_err)
if len(b_err):
    mb, mc = np.median(b_err), np.median(c_err)
    worse = np.mean(c_err > b_err)
    ok = mc <= 0.5 * mb and worse <= 0.25
    print(f'{REC} ({LAB}): {len(b_err)} covered breaks with a measurable new map; median |log size| (b) own fit '
          f'{mb:.3f} ({100*(np.exp(mb)-1):.1f} %), (c) covering run {mc:.3f} ({100*(np.exp(mc)-1):.1f} %); '
          f'(c) worse in {100*worse:.0f} % -> {"PASS" if ok else "FAIL"}')
else:
    print(f'{REC}: no covered break with a measurable new map')
