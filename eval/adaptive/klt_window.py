# klt_window.py <scratch> <data/raw>: the tracker's window and the points stuck to the picture. On the two dim
# recordings, seeds 20-24: KLT window 9, 11, 15 (standard) at 30 fps, and 15, 21 at 15 fps; per variant the
# distance from ARKit (mean, range), breaks per run (median), and in frames under brightness 30 the stuck
# points and the tracked points per frame (LiveTrackerConfig.stuckCountOnly: counted, nothing given up).
import sys, re, subprocess, statistics as st
S, D = sys.argv[1], sys.argv[2]
for rec in ['5027634d8d', '74f9907916']:
    print(f'== {rec}')
    for lab, name in [('w9', 'window 9, 30 fps'), ('w11', 'window 11, 30 fps'), ('w15', 'window 15, 30 fps (standard)'),
                      ('f15w15', 'window 15, 15 fps'), ('f15w21', 'window 21, 15 fps')]:
        fs = [f'{S}/klt/{rec}_{lab}_{s}.txt' for s in range(20, 25)]
        o = subprocess.run([S + '/reference_check', f'{D}/phone-2026-11-30/{rec}'] + fs, capture_output=True, text=True).stdout
        v = [float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x', o)][:5]
        logs = [open(f + '.log').read() for f in fs]
        br = [len(re.findall(r'map segment \d+ started', x)) for x in logs]
        stuck = [re.search(r'stuck: in (\d+) frames under 30, (\d+) stuck points found among (\d+) tracked', x) for x in logs]
        sp = st.mean(int(m[2]) / int(m[1]) for m in stuck if m)
        tp = st.mean(int(m[3]) / int(m[1]) for m in stuck if m)
        print(f'  {name:30s} {st.mean(v):6.1f} ({min(v):.1f}-{max(v):.1f})  breaks {st.median(br):3.0f}  stuck per dark frame {sp:5.1f} of {tp:5.1f} tracked ({100*sp/tp:.0f} %)')
