"""Correlation of a point's misfit with its misfit k fitted frames earlier; share of observations by track length."""
import sys
import numpy as np
for path in sys.argv[1:]:
    o = np.loadtxt(path)
    j = o[:, 0].astype(int); tr = o[:, 3].astype(int)
    order = np.lexsort((j, tr)); o = o[order]; j = j[order]; tr = tr[order]
    out = []
    for k in (1, 2, 3, 4, 5, 6, 8, 10, 15, 20):
        ok = (tr[k:] == tr[:-k]) & (j[k:] - j[:-k] == k)
        a = np.r_[o[k:, 6][ok], o[k:, 7][ok]]; b = np.r_[o[:-k, 6][ok], o[:-k, 7][ok]]
        keep = (np.abs(a) < 3) & (np.abs(b) < 3)   # the core, without the tails
        out.append(f"{k}:{np.corrcoef(a, b)[0, 1]:.2f}/{np.corrcoef(a[keep], b[keep])[0, 1]:.2f}")
    _, counts = np.unique(tr, return_counts=True)
    L = np.repeat(counts, counts)
    share = [f">={m}: {100 * (L >= m).mean():.0f}%" for m in (6, 10, 20, 40)]
    def kept(n, m=10):
        c = counts[counts >= m]
        return (counts[counts < m].sum() + ((c - 1) // n + 1 + ((c - 1) % n != 0)).sum()) / counts.sum()
    print(path.split('/')[-1][:10], ' '.join(out), '|', ' '.join(share), '| kept n=2,3,5:', ' '.join(f"{100 * kept(n):.0f}%" for n in (2, 3, 5)))
