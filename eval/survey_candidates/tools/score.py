"""Score run.sh outputs: live chain on the eight EuRoC exports (cm from euroc/reference_tum.txt)
and the full pass on the five phone recordings (reference_check against ARKit)."""
import sys, glob, re, subprocess, statistics as st
import numpy as np
from phonevio.evaluate import umeyama
B = "/private/tmp/claude-501/s/902072571976/scratchpad/cand"
C = "/Users/bejung/Documents/01 Studium/Master ETH-UZH/Kurse/VAMR - Vision Algorithms for Mobile Robotics (UZH)/4 Projekt/Mini-Project 2026 - Smartphone VIO/code"
LIVE = ["advio-15", "9559250e9a", "76f5cdbb01", "iphone-lego1", "iphone-lego2", "iphone-lego3", "iphone-pots1", "iphone-pots2"]
FULL = {"74f9907916": "phone-2026-11-30", "5027634d8d": "phone-2026-11-30", "77140aa721": "phone-2026-11-30",
        "9559250e9a": "stray-nolidar", "76f5cdbb01": "stray-se"}

def ate(t, p, tr, pr):
    m = (t >= tr[0]) & (t <= tr[-1])
    pri = np.stack([np.interp(t[m], tr, pr[:, k]) for k in range(3)], 1)
    s, R, tt = umeyama(p[m], pri, False)
    return 100 * np.sqrt(np.mean(np.linalg.norm(p[m] @ R.T + tt - pri, axis=1) ** 2))

def live(label):
    out = {}
    for r in LIVE:
        import os
        rf = f"{C}/runs/{r}/euroc/reference_tum.txt"
        if os.path.isfile(rf):
            ref = np.loadtxt(rf, ndmin=2)
        else:  # object scans: ORB-SLAM3 with the IMU, as scripts/eval_own_vio.py
            d = np.loadtxt(f"{C}/runs/{r}/f_inertial.txt", ndmin=2)
            _, first = np.unique(d[:, 0], return_index=True)
            d = d[np.sort(first)]
            ref = np.c_[d[:, 0] * 1e-9, d[:, 1:4]]
        v = []
        for f in sorted(glob.glob(f"{B}/out/{label}/L_{r}_[0-9].txt")):
            d = np.loadtxt(f, ndmin=2)
            if len(d) > 10: v.append(ate(d[:, 0] * 1e-9, d[:, 1:4], ref[:, 0], ref[:, 1:4]))
        out[r] = v
    return out

def full(label):
    out = {}
    for r, g in FULL.items():
        fs = sorted(glob.glob(f"{B}/out/{label}/F_{r}_[0-9].txt"))
        if not fs: out[r] = []; continue
        txt = subprocess.run([f"{B}/base/reference_check", f"{C}/../data/raw/{g}/{r}"] + fs + fs[:1], capture_output=True, text=True).stdout
        out[r] = [float(m[1]) for m in re.finditer(r"%, ([\d.]+) cm, size x", txt)][:len(fs)]
    return out

labels = sys.argv[1:]
res = {l: (live(l), full(l)) for l in labels}
w = max(len(l) for l in labels) + 2
print("live chain, cm from reference (mean of 5 seeds)")
print(" " * 14 + "".join(f"{l:>{w}}" for l in labels))
for r in LIVE:
    print(f"{r:14s}" + "".join(f"{(st.mean(res[l][0][r]) if res[l][0][r] else float('nan')):>{w}.1f}" for l in labels))
print(f"{'mean':14s}" + "".join(f"{st.mean(st.mean(v) for v in res[l][0].values() if v):>{w}.2f}" for l in labels))
print(f"{'mean worst':14s}" + "".join(f"{st.mean(max(v) for v in res[l][0].values() if v):>{w}.2f}" for l in labels))
print("full pass, cm from ARKit (mean of 3 seeds)")
for r in FULL:
    print(f"{r:14s}" + "".join(f"{(st.mean(res[l][1][r]) if res[l][1][r] else float('nan')):>{w}.1f}" for l in labels))
print(f"{'mean':14s}" + "".join(f"{st.mean(st.mean(v) for v in res[l][1].values() if v):>{w}.2f}" for l in labels))
