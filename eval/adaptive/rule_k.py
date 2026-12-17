# rule_k.py <scratch dir> <data/raw>: rule K of step 3. Per recording and seed, run both rates (every frame,
# every second frame) and keep the one with fewer breaks (ties: every frame). Its error against ARKit,
# beside both fixed rates; whether it picks the same rate on at least 4 of 5 seeds.
import sys, re, subprocess, statistics as st
S, D = sys.argv[1], sys.argv[2]
recs = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
        'c4f26ee668': 'phone-2026-11-30', '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
SEEDS = [20, 21, 22, 23, 24]
def err(label, r, g):
    fs = [f'{S}/r7/{label}/{r}_{s}.txt' for s in SEEDS]
    o = subprocess.run([S + '/reference_check', f'{D}/{g}/{r}'] + fs, capture_output=True, text=True).stdout
    return [float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x', o)][:len(fs)]
def breaks(label, r):
    return [len(re.findall(r'map segment \d+ started', open(f'{S}/r7/{label}/{r}_{s}.txt.log').read())) for s in SEEDS]
allk, allstd = [], []
for r, g in recs.items():
    e1, e2 = err('s2_std', r, g), err('s2_fps15', r, g)
    b1, b2 = breaks('s2_std', r), breaks('s2_fps15', r)
    pick = [2 if b2[i] < b1[i] else 1 for i in range(len(SEEDS))]
    ek = [e2[i] if pick[i] == 2 else e1[i] for i in range(len(SEEDS))]
    n2 = pick.count(2)
    stable = max(n2, len(SEEDS) - n2) >= 4
    better = 'every 2nd' if st.mean(e2) < st.mean(e1) else 'every frame'
    allk.append(st.mean(ek)); allstd.append(st.mean(e1))
    print(f'{r}: every frame {st.mean(e1):.1f} ({min(e1):.1f}-{max(e1):.1f}) breaks {b1}; every 2nd {st.mean(e2):.1f} ({min(e2):.1f}-{max(e2):.1f}) breaks {b2}; '
          f'K picks every 2nd on {n2} of 5 seeds -> {st.mean(ek):.1f} ({min(ek):.1f}-{max(ek):.1f}); better fixed: {better}; stable: {stable}')
import math
print(f'mean over the seven: K {st.mean(allk):.2f} cm, standard {st.mean(allstd):.2f} cm; geometric mean ratio K/standard '
      f'{math.exp(st.mean(math.log(a / b) for a, b in zip(allk, allstd))):.3f}')
