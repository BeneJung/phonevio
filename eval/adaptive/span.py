# span.py <scratch> <label A> <label B>: for each break of a run A, does a run B have ONE map located at both
# ends of it (coverage only, no agreement test)? The weaker half of bridge.py's criterion, to separate
# "the runs break together" from "the runs cover the break but disagree".
import sys
import numpy as np
S, LA, LB = sys.argv[1], sys.argv[2], sys.argv[3]
RECS = ['74f9907916', '5027634d8d', '77140aa721', '9559250e9a', '76f5cdbb01']
SEEDS = [20, 21, 22, 23, 24]
def seg(lab, rec, s):
    a = np.loadtxt(f'{S}/r7/{lab}/{rec}_{s}.txt.seg')
    return {int(round(r[0])): (r[1] > 0 and r[3] > 0, int(r[2])) for r in a}
for rec in RECS:
    cov, n = [], 0
    for i, a in enumerate(SEEDS):
        A = seg(LA, rec, a); keys = sorted(A)
        L = [k for k in keys if A[k][0]]
        breaks = [(L[j], L[j + 1]) for j in range(len(L) - 1) if A[L[j]][1] != A[L[j + 1]][1]]
        others = [seg(LB, rec, SEEDS[(i + d) % 5]) for d in (range(1, 5) if LA == LB else range(5))]
        for e, s in breaks:
            n += 1
            ok = 0
            for B in others:
                be = [B[k] for k in keys if e - 70_000_000 <= k <= e and k in B and B[k][0]]
                bs = [B[k] for k in keys if s <= k <= s + 70_000_000 and k in B and B[k][0]]
                if be and bs and be[-1][1] == bs[0][1]: ok += 1
            cov.append(ok / len(others))
    print(f'{rec}: {n / 5:.0f} breaks per run of {LA}; share of {LB} runs with one map across a break: mean {100*np.mean(cov):.0f} %, '
          f'breaks covered by at least one: {100*np.mean([c > 0 for c in cov]):.0f} %')
