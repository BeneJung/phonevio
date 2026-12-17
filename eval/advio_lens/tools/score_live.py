"""Score live_check outputs against euroc/reference_tum.txt (as scripts/eval_own_vio.py)."""
import sys, glob, re
import numpy as np
from phonevio.evaluate import umeyama

def ate(t, p, tr, pr, with_scale):
    m = (t >= tr[0]) & (t <= tr[-1])
    pri = np.stack([np.interp(t[m], tr, pr[:, k]) for k in range(3)], 1)
    s, R, tt = umeyama(p[m], pri, with_scale)
    e = np.linalg.norm(p[m] @ (s * R).T + tt - pri, axis=1)
    return 100 * np.sqrt(np.mean(e ** 2)), s

for spec in sys.argv[1:]:
    label, euroc, pattern = spec.split("|")
    ref = np.loadtxt(euroc + "/reference_tum.txt", ndmin=2)
    rows = []
    for f in sorted(glob.glob(pattern)):
        d = np.loadtxt(f, ndmin=2)
        t, p = d[:, 0] * 1e-9, d[:, 1:4]
        rigid, _ = ate(t, p, ref[:, 0], ref[:, 1:4], False)
        freed, s = ate(t, p, ref[:, 0], ref[:, 1:4], True)
        log = open(f + ".log").read()
        maps = re.findall(r"maps (\d+)", log)
        rows.append((rigid, 100 * (1 / s - 1), freed, int(maps[-1]) if maps else -1))
    r = np.array(rows)
    print(f"{label:34s} metric {r[:,0].mean():5.1f} +- {r[:,0].std():4.1f} cm ({r[:,0].min():5.1f} to {r[:,0].max():5.1f})"
          f" | scale {r[:,1].mean():+5.1f} +- {r[:,1].std():4.1f} % | scale freed {r[:,2].mean():5.1f} cm | maps {r[:,3].mean():.1f} | {len(r)} seeds")
    print("   per seed:", " ".join(f"{x:.1f}" for x in r[:, 0]))
