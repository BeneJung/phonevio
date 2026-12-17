# disagree_vs_error.py <scratch> <data/raw>: does the disagreement between runs mark the seconds where the path
# is wrong? Per recording, the rank correlation (Spearman) between the per-second disagreement of K runs
# (consensus.py: median absolute deviation of their steps) and the per-second error of the path of the
# first run (seed 20) against ARKit: the 2-s displacement error of oracle.py, over 1-s windows.
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oracle_lib as L
S, RAW = sys.argv[1], sys.argv[2]
L.RAW = RAW; L.W = 1.0; L.STEP = 0.25
L.RECS.update({'c4f26ee668': 'phone-2026-11-30', '1b44435d50': 'stray-nolidar'})


def spearman(a, b):
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return np.corrcoef(ra, rb)[0, 1]


print('rank correlation per recording between disagreement (K runs) and the error of seed 20, per second')
for rec in ['74f9907916', '5027634d8d', '77140aa721', '9559250e9a', '76f5cdbb01']:
    ta, pa = L.arkit(rec)
    windows = np.arange(ta[0], ta[-1] - 1.0, 1.0)
    err = L.window_errors(rec, f'{S}/r7/b_std/{rec}_20.txt', ta, pa, windows)
    row = f'  {rec}:'
    for K in (2, 3, 5):
        f = f'{S}/r7/consensus_dis_b_std_{K}_{rec}.npy'
        if not os.path.exists(f):
            row += f'  K={K} -'; continue
        d = np.load(f)
        per = np.array([np.median(d[(d[:, 0] >= w) & (d[:, 0] < w + 1), 1]) if ((d[:, 0] >= w) & (d[:, 0] < w + 1)).any() else np.nan
                        for w in windows])
        ok = ~np.isnan(per) & ~np.isnan(err)
        row += f'  K={K} {spearman(per[ok], err[ok]):+.2f} ({ok.sum()} s)'
    print(row)
