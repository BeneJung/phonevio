# why_not.py <scratch> <data/raw> <label>: for breaks of a run that another run of the label covers with one map,
# why bridge.py's agreement test fails: the ratio scatter before and after the break, or too few pairs to measure.
import sys, importlib.util, os, io, contextlib
import numpy as np
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('bridge', os.path.join(here, 'bridge.py'))
bridge = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):   # bridge.py prints its own report on import
    sys.argv = [sys.argv[0]] + sys.argv[1:4]
    spec.loader.exec_module(bridge)
for rec in ['74f9907916', '5027634d8d']:
    counts = {'agree both': 0, 'before unmeasurable': 0, 'after unmeasurable': 0, 'before disagrees': 0, 'after disagrees': 0}
    scat = []
    for i, a in enumerate(bridge.SEEDS):
        A = bridge.runs[rec][a]
        L = np.flatnonzero(A['loc'])
        for k in range(len(L) - 1):
            e, s = L[k], L[k + 1]
            if A['seg'][e] == A['seg'][s]: continue
            for d in range(1, 5):
                B = bridge.runs[rec][bridge.SEEDS[(i + d) % 5]]
                if not (B['loc'][e] and B['loc'][s] and B['seg'][e] == B['seg'][s]): continue
                t = A['t']
                rb = bridge.ratios(A, B, np.searchsorted(t, t[e] - 2.0), np.searchsorted(t, t[e] - 0.75) + 1, step=1)
                ra = bridge.ratios(A, B, s, np.searchsorted(t, t[s] + 1.25), step=1)
                sb, sa = bridge.scatter(rb), bridge.scatter(ra)
                if sb != sb: counts['before unmeasurable'] += 1
                elif sb >= 0.05: counts['before disagrees'] += 1
                if sa != sa: counts['after unmeasurable'] += 1
                elif sa >= 0.05: counts['after disagrees'] += 1
                if sb == sb and sa == sa and sb < 0.05 and sa < 0.05: counts['agree both'] += 1
                scat.append((sb, sa, len(rb), len(ra)))
    sc = np.array(scat, dtype=float)
    print(f'{rec}: {len(scat)} (break, covering run) pairs: ' + ', '.join(f'{k} {v}' for k, v in counts.items()))
    print(f'   pairs of frames measured: before median {np.median(sc[:, 2]):.0f}, after median {np.median(sc[:, 3]):.0f}; '
          f'scatter where measurable: before median {100*np.nanmedian(sc[:, 0]):.1f} %, after median {100*np.nanmedian(sc[:, 1]):.1f} %')
