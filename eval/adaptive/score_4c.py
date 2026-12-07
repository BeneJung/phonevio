# score_4c.py <scratch> <data/raw> [prefix c4|d1]: step 4c (or 4d-1 with prefix d1), two seeds stitched before the fit (final_check stitchSeed/stitchEvery),
# against the range of the five unstitched runs of the same setting; the fit's scale per map segment beside it.
import sys, re, glob, subprocess, statistics as st
S, D = sys.argv[1], sys.argv[2]
PRE = sys.argv[3] if len(sys.argv) > 3 else 'c4'
recs = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
        'c4f26ee668': 'phone-2026-11-30', '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
def err(files, r, g):
    o = subprocess.run([S + '/reference_check', f'{D}/{g}/{r}'] + files, capture_output=True, text=True).stdout
    return [float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x', o)][:len(files)]
npass = 0
for lab, ref in ((f'{PRE}_std', 's2_std'), (f'{PRE}_fps15', 's2_fps15')):
    for r, g in recs.items():
        own = err([f'{S}/r7/{ref}/{r}_{s}.txt' for s in range(20, 25)], r, g)
        fs = sorted(glob.glob(f'{S}/r7/{lab}/{r}_*_*.txt'))
        se = err(fs, r, g)
        scales = []
        for f in fs:
            m = re.search(r'scale per map segment:(.*)', open(f + '.log').read())
            if m: scales += [float(x.split(':')[1]) for x in m[1].split()]
        segs = [re.search(r'stitched: .*?, (\d+) map segments', open(f + '.log').read()) for f in fs]
        ok = all(min(own) - 1e-9 <= e <= max(own) + 1e-9 for e in se)
        npass += ok
        sc = f'scale per piece {min(scales):.2f}-{max(scales):.2f} (median {st.median(scales):.2f})' if scales else 'no scales'
        joins = [x for f in fs for x in __import__('re').findall(r'ratio ([\d.]+), scatter ([\d.]+) %', open(f + '.log').read())]
        jn = f'; {len(joins)} joins, ratio {min(float(a) for a, _ in joins):.2f}-{max(float(a) for a, _ in joins):.2f}, scatter up to {max(float(b) for _, b in joins):.1f} %' if joins else ''
        print(f'{lab:8s} {r}: own {st.mean(own):.1f} ({min(own):.1f}-{max(own):.1f}); stitched before the fit '
              f'{", ".join(f"{e:.1f}" for e in se)}; segments {"/".join(x[1] for x in segs if x)}; {sc}{jn} -> {"within" if ok else "OUTSIDE"}')
print(f'within: {npass} of 14')
