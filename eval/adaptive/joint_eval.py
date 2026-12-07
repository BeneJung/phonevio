# joint_eval.py <scratch> <data/raw> [rec ...]: step 4e-1 and the two rates together, with joint.py.
# Per recording: every run alone (seeds 20-24, both rates); joint fits of seeds of one rate (pairs
# 20/21, 22/23, 24/20 and the triple 20/21/22) and of the two rates at the same seed (20..24). Each run's
# path after the joint fit is scored against the range of its setting's runs alone. PASS (fixed before):
# within that range everywhere, and better beyond it (mean under the alone runs' lowest) on 5027 and 74f9.
import sys, os, re, subprocess, statistics as st
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import joint as J

S, RAW = sys.argv[1], sys.argv[2]
GROUP = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
         'c4f26ee668': 'phone-2026-11-30', '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
RECS = sys.argv[3:] or list(GROUP)
SEEDS = [20, 21, 22, 23, 24]
OUT = f'{S}/jt/fit'
os.makedirs(OUT, exist_ok=True)


def err(rec, files):
    o = subprocess.run([S + '/reference_check', f'{RAW}/{GROUP[rec]}/{rec}'] + files, capture_output=True, text=True).stdout
    return [float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x', o)][:len(files)]


def spread(info, k):
    v = [s for (r, _), s in info['seg_scales'].items() if r == k]
    return float(np.ptp(np.log10(v))) if len(v) > 1 else 0.0


for rec in RECS:
    runs = {(lab, s): J.load(f'{S}/jt/{rec}_{lab}_{s}') for lab in ('std', 'fps15') for s in SEEDS}
    alone_files, alone_spread, alone_bias = {}, {}, {}
    for key, run in runs.items():
        fits, info = J.joint_fit([run])
        f = f'{OUT}/{rec}_{key[0]}_{key[1]}_alone.txt'; J.write(run[1], *fits[0], f)
        alone_files[key] = f; alone_spread[key] = spread(info, 0); alone_bias[key] = info['ba']
    ae = dict(zip(alone_files, err(rec, list(alone_files.values()))))
    rng = {lab: (min(ae[(lab, s)] for s in SEEDS), max(ae[(lab, s)] for s in SEEDS), st.mean(ae[(lab, s)] for s in SEEDS)) for lab in ('std', 'fps15')}
    print(f'== {rec}: alone, every frame {rng["std"][2]:.1f} ({rng["std"][0]:.1f}-{rng["std"][1]:.1f}), '
          f'every second frame {rng["fps15"][2]:.1f} ({rng["fps15"][0]:.1f}-{rng["fps15"][1]:.1f})')
    configs = {'seeds K=2': [[('std', 20), ('std', 21)], [('std', 22), ('std', 23)], [('std', 24), ('std', 20)]],
               'seeds K=3': [[('std', 20), ('std', 21), ('std', 22)]],
               'two rates': [[('std', s), ('fps15', s)] for s in SEEDS]}
    for name, sets in configs.items():
        res = {'std': [], 'fps15': []}; nt, tr, sp, db = [], [], [], []
        for keys in sets:
            fits, info = J.joint_fit([runs[k] for k in keys])
            files = []
            for k, (p, src) in zip(keys, fits):
                f = f'{OUT}/{rec}_{name.replace(" ", "")}_{k[0]}_{k[1]}_{"_".join(str(x[1]) for x in keys)}.txt'
                J.write(runs[k][1], p, src, f); files.append((k, f))
            for (k, f), e in zip(files, err(rec, [f for _, f in files])):
                res[k[0]].append((e, ae[k]))
            nt.append(info['ties']); tr.append(info['tie_residual'] or 0)
            sp += [(alone_spread[k], spread(info, i)) for i, k in enumerate(keys)]
            db.append(np.linalg.norm(info['ba'] - alone_bias[keys[0]]))
        for lab, v in res.items():
            if not v: continue
            je = [a for a, _ in v]; al = [b for _, b in v]
            within = all(rng[lab][0] - 1e-9 <= x <= rng[lab][1] + 1e-9 for x in je)
            better = st.mean(je) < rng[lab][0]
            print(f'   {name:10s} {("every frame" if lab == "std" else "every second frame"):18s}: joint {st.mean(je):6.1f} '
                  f'({min(je):.1f}-{max(je):.1f}) against the same runs alone {st.mean(al):.1f}; paired better on {sum(a < b for a, b in v)} of {len(v)}; '
                  f'{"within" if within else "OUTSIDE"} the alone range{"; beyond it on the good side" if better else ""}')
        print(f'   {name:10s} ties {st.mean(nt):.0f} per fit, tie residual median {100*st.mean(tr):.1f} %; scale spread per run (log10) '
              f'alone {st.mean(a for a, _ in sp):.2f} -> joint {st.mean(b for _, b in sp):.2f}; bias change {st.mean(db):.3f} m/s^2')
