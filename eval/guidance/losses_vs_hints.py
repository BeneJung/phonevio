# losses_vs_hints.py <recording folder> <final_check log>: what the hints showed around each map loss
# of the full pass. guidance.csv: level 0 ok, 1 warning (yellow), 2 error (red); mappable = tracked
# points seen from two places (rotation-compensated parallax over the tracker's limit).
import re
import sys
import numpy as np

folder, log = sys.argv[1], sys.argv[2]
g = np.genfromtxt(folder + "/guidance.csv", delimiter=",", names=True, dtype=None, encoding=None, autostrip=True)
od = np.genfromtxt(folder + "/odometry.csv", delimiter=",", skip_header=1)
t0 = od[0, 0]
tg = g["timestamp"] - t0
level = g["level"].astype(int)
mappable = g["mappable"].astype(float)
codes = g["code"]
losses = [float(m) for m in re.findall(r"frame \d+ \(([\d.]+) s\): map lost", open(log).read())]
dur = tg[-1] - tg[0]
print(f"{folder.split('/')[-1]}: {len(losses)} losses in {dur:.0f} s; hints at {len(tg) / dur:.0f} lines/s; "
      f"time shown yellow {100 * np.mean(level == 1):.0f} %, red {100 * np.mean(level == 2):.0f} %")
lead_y, lead_r, none = [], [], 0
for tl in losses:
    before = (tg >= tl - 3) & (tg <= tl + 0.3)
    if not before.any():
        continue
    shown = level[before].max()
    w = tg[before]
    first_y = w[level[before] >= 1].min() if (level[before] >= 1).any() else None
    first_r = w[level[before] >= 2].min() if (level[before] >= 2).any() else None
    if shown == 0:
        none += 1
    if first_y is not None:
        lead_y.append(tl - first_y)
    if first_r is not None:
        lead_r.append(tl - first_r)
    near = (tg >= tl - 0.3) & (tg <= tl + 0.1)
    c = ",".join(sorted(set(codes[near]))) if near.any() else "-"
    print(f"  loss at {tl:6.2f} s: shown {['nothing', 'yellow', 'red'][shown]:7s} "
          f"first yellow {('%.1f s before' % (tl - first_y)) if first_y is not None else '-':14s} "
          f"mappable min {mappable[near].min() if near.any() else float('nan'):4.0f}  codes {c}")
print(f"  no hint in the 3 s before: {none} of {len(losses)}")
