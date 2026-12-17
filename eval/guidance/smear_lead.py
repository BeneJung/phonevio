# smear_lead.py <recording folder> <final_check log> ...: does the expected smear warn before a map loss?
# Smear in px at the tracker's 240 rows = |turn rate| x focal length at 240 rows x exposure time.
# Turn rate from imu.csv (rad/s), exposure from camera.csv (once a second, interpolated), focal from
# odometry.csv. Losses from final_check logs (time from the first frame). Per level: share of losses
# with the smear over it in the 0.3 s before; lead = time since it last rose over it (up to 3 s);
# crossings over it with no loss in the next 1.5 s; share of the time over it.
import re, sys
import numpy as np

pairs = list(zip(sys.argv[1::2], sys.argv[2::2]))
series = []
for folder, log in pairs:
    imu = np.genfromtxt(folder + '/imu.csv', delimiter=',', skip_header=1)
    cam = np.genfromtxt(folder + '/camera.csv', delimiter=',', names=True, autostrip=True)
    od = np.genfromtxt(folder + '/odometry.csv', delimiter=',', skip_header=1)
    ti, w = imu[:, 0], np.linalg.norm(imu[:, 4:7], axis=1)
    fx240 = np.median(od[:, 9]) * 240.0 / round(2 * np.median(od[:, 12]))
    exp = np.interp(ti, cam['timestamp'], cam['exposure_s'])
    smear = w * fx240 * exp
    t0 = od[0, 0]
    losses = [t0 + float(m) for m in re.findall(r'frame \d+ \(([\d.]+) s\): map lost', open(log).read())]
    series.append((ti, smear, losses, folder.split('/')[-1], exp))
    print(f"{folder.split('/')[-1]}: exposure {1000*np.median(exp):.1f} ms median ({1000*exp.min():.1f}-{1000*exp.max():.1f}), "
          f"smear median {np.median(smear):.2f} px, 95th percentile {np.percentile(smear, 95):.2f} px, {len(losses)} losses")
for L in (0.5, 1, 2, 3, 5):
    leads, warned, n, false, above, total = [], 0, 0, 0, 0.0, 0.0
    for ti, sm, losses, _, _ in series:
        dt = np.diff(ti, prepend=ti[0])
        over = sm >= L
        above += dt[over].sum(); total += dt.sum()
        ups = np.flatnonzero(over[1:] & ~over[:-1]) + 1
        for u in ups:
            if not any(0 <= tl - ti[u] <= 1.5 for tl in losses):
                false += 1
        for tl in losses:
            n += 1
            m = (ti >= tl - 0.3) & (ti <= tl)
            if not over[m].any():
                leads.append(0.0); continue
            warned += 1
            i = np.flatnonzero(m & over)[-1]
            while i > 0 and over[i - 1] and tl - ti[i - 1] <= 3: i -= 1
            leads.append(tl - ti[i])
    print(f"smear >= {L} px: over it before {100*warned/n:.0f} % of {n} losses, median lead {np.median(leads):.2f} s "
          f"(of the warned {np.median([x for x in leads if x > 0]) if warned else 0:.2f} s); "
          f"over it {100*above/total:.0f} % of the time; rises with no loss in 1.5 s: {false}")
