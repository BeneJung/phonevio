# score_step2.py <scratch dir> <data/raw> <label> ...: per recording, mean cm from ARKit over the seeds
# (lowest-highest), breaks per run (median) and the accelerometer fit's residual (mm per stencil, mean).
import sys, glob, re, subprocess, statistics as st
S, D = sys.argv[1], sys.argv[2]
recs = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
        'c4f26ee668': 'phone-2026-11-30', '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
for r, g in recs.items():
    print(f'== {r}')
    for l in sys.argv[3:]:
        fs = sorted(glob.glob(f'{S}/r7/{l}/{r}_*.txt'))
        fs = [f for f in fs if re.search(r'_\d+\.txt$', f)]
        if not fs:
            continue   # this setting was not run on this recording
        o = subprocess.run([S + '/reference_check', f'{D}/{g}/{r}'] + fs, capture_output=True, text=True).stdout
        v = [float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x', o)][:len(fs)]
        logs = [open(f + '.log').read() for f in fs]
        breaks = [len(re.findall(r'map segment \d+ started', x)) for x in logs]
        res = [float(m) for x in logs for m in re.findall(r'fit residual ([\d.]+) m', x)]
        dim = [re.search(r'dim: (\d+) switches, (\d+) frames', x) for x in logs]
        dims = ', dim switches %s' % '/'.join(m[1] for m in dim if m) if any(dim) else ''
        print(f'  {l:9s} {st.mean(v):7.1f} ({min(v):.1f}-{max(v):.1f})  breaks {st.median(breaks):4.0f}  fit residual {1000*st.mean(res):5.2f} mm{dims}')
