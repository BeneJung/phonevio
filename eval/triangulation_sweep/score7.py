# score7.py <data/raw> <standard label> <label> ...: ratio to the standard over the seven phone recordings
import sys, subprocess, re, glob, os, math, statistics as st
S = os.path.dirname(os.path.abspath(__file__)); D = sys.argv[1]
recs = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30', 'c4f26ee668': 'phone-2026-11-30',
        '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
def get(l):
    out = {}
    for r, g in recs.items():
        fs = sorted(glob.glob(f'{S}/r7/{l}/{r}_[0-9].txt'))
        o = subprocess.run([S + '/reference_check', f'{D}/{g}/{r}'] + fs, capture_output=True, text=True).stdout
        v = [float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x', o)][:len(fs)]
        maps = [len(re.findall(r'map segment \d+ started', open(f + '.log').read())) for f in fs]
        out[r] = (v, maps)
    return out
base = get(sys.argv[2])
print('standard (%s), per recording: mean cm (lowest-highest of 5 seeds), maps median' % sys.argv[2])
for r in recs:
    v, m = base[r]; print(f'  {r[:4]}: {st.mean(v):6.1f} ({min(v):.1f}-{max(v):.1f}), maps {st.median(m):.0f}')
print('%-14s %6s %6s %6s  %s' % ('value', 'ratio', 'worst', 'best', 'per recording: mean cm [maps median]'))
for l in sys.argv[2:]:
    res = base if l == sys.argv[2] else get(l)
    rat = [st.mean(res[r][0]) / st.mean(base[r][0]) for r in recs]
    g = math.exp(st.mean(math.log(x) for x in rat))
    per = '  '.join(f'{r[:4]} {st.mean(res[r][0]):5.1f} [{st.median(res[r][1]):.0f}]' for r in recs)
    print('%-14s %6.2f %6.2f %6.2f  %s' % (l, g, max(rat), min(rat), per))
