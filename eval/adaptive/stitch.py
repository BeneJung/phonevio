# stitch.py: step 4 of the condition-adaptive study. Switching between the OUTPUTS of runs that are
# left untouched, instead of switching inside the odometry. A stitched path takes run A in one stretch
# and run B in the next; at each cut B's positions are laid onto the path so far by a rigid fit
# (Kabsch) over the poses both have within 1 s of the cut (same timestamps: the 15-fps frames are a
# subset of the 30-fps ones). A cut with fewer than 8 shared poses moves on by 1 s.
#   4a  <scratch> <data/raw> a: two seeds of the same setting, alternating every 8 s.
#   4b  <scratch> <data/raw> b: every frame / every second frame by brightness (stretches of >= 4 s).
import sys, os, re, glob, subprocess, statistics as st
import numpy as np
import cv2

S, RAW, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
JOIN = sys.argv[4] if len(sys.argv) > 4 else 'shift'   # 'shift' (default) or 'rigid' (the first try)
RECS = {'74f9907916': 'phone-2026-11-30', '5027634d8d': 'phone-2026-11-30', '77140aa721': 'phone-2026-11-30',
        'c4f26ee668': 'phone-2026-11-30', '9559250e9a': 'stray-nolidar', '1b44435d50': 'stray-nolidar', '76f5cdbb01': 'stray-se'}
SEEDS = [20, 21, 22, 23, 24]
OUT = f'{S}/r7/stitched'
os.makedirs(OUT, exist_ok=True)


def load(path):
    rows = np.loadtxt(path)
    return {int(r[0]): r for r in rows}


def kabsch(src, dst, scale=False):
    ms, md = src.mean(0), dst.mean(0)
    a, b = src - ms, dst - md
    U, D, Vt = np.linalg.svd(a.T @ b)
    E = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = (U @ E @ Vt).T
    s = (D * np.diag(E)).sum() / (a ** 2).sum() if scale else 1.0
    return s, R, md - s * R @ ms


def stitch(pieces):
    """pieces: list of (run dict, t_from_s, t_to_s). Returns rows, join residuals (cm), moved cuts, similarity scales."""
    out, res, moved, scales = {}, [], 0, []
    for k, (run, a, b) in enumerate(pieces):
        keys = sorted(t for t in run if a <= t * 1e-9 < b)
        if k == 0:
            for t in keys: out[t] = run[t].copy()
            continue
        cut = a
        while True:
            shared = [t for t in run if t in out and abs(t * 1e-9 - cut) <= 1.0]
            if len(shared) >= 8 or cut > min(b, a + 2.0):   # slide at most 2 s
                break
            cut += 1.0; moved += 1
        if len(shared) < 8:
            # no overlap at all: continue from the last stitched pose with the run's own steps
            last = max(out); first = min(keys) if keys else None
            if first is None: continue
            off = out[last][1:4] - run[first][1:4]
            for t in keys: r = run[t].copy(); r[1:4] += off; out[t] = r
            res.append(np.nan); continue
        src = np.array([run[t][1:4] for t in shared]); dst = np.array([out[t][1:4] for t in shared])
        if JOIN == 'rigid':
            s_, R, c = kabsch(src, dst)
        else:   # both runs share one orientation frame (first camera frame, gyro): a join is a shift
            R, c = np.eye(3), (dst - src).mean(0)
        scales.append(kabsch(src, dst, scale=True)[0])
        res.append(100 * np.sqrt(((src @ R.T + c - dst) ** 2).sum(1).mean()))
        for t in sorted(run):
            if t * 1e-9 >= cut and t * 1e-9 < b or (t * 1e-9 >= a and t * 1e-9 < b and t not in out):
                r = run[t].copy(); r[1:4] = R @ r[1:4] + c; out[t] = r
    return [out[t] for t in sorted(out)], res, moved, scales


def write(rows, path):
    np.savetxt(path, np.array(rows), fmt=['%d'] + ['%.6f'] * 7)


def errors(rec, files):
    o = subprocess.run([S + '/reference_check', f'{RAW}/{RECS[rec]}/{rec}'] + files, capture_output=True, text=True).stdout
    return [float(m[1]) for m in re.finditer(r'%, ([\d.]+) cm, size x', o)][:len(files)]


def brightness_track(rec):
    od = np.genfromtxt(f'{RAW}/{RECS[rec]}/{rec}/odometry.csv', delimiter=',', skip_header=1)
    cap = cv2.VideoCapture(f'{RAW}/{RECS[rec]}/{rec}/rgb.mp4')
    m = []
    while True:
        ok, fr = cap.read()
        if not ok: break
        y = cv2.cvtColor(fr, cv2.COLOR_BGR2YUV)[:, :, 0]
        m.append(cv2.resize(y, (y.shape[1] * 240 // y.shape[0], 240), interpolation=cv2.INTER_AREA).mean())
    n = min(len(m), len(od))
    return od[:n, 0], np.array(m[:n])


def stretches(tb, b, level=30.0, shortest=4.0):
    """Stretches (t0, t1, dim) from the brightness smoothed over 1 s; stretches shorter than `shortest` join their neighbour."""
    k = max(1, int(round(1.0 / np.median(np.diff(tb)))))
    sm = np.convolve(b, np.ones(k) / k, mode='same')
    dim = sm < level
    segs, start = [], 0
    for i in range(1, len(dim) + 1):
        if i == len(dim) or dim[i] != dim[start]:
            segs.append([tb[start], tb[i - 1] + 1e-3, bool(dim[start])]); start = i
    changed = True
    while changed and len(segs) > 1:
        changed = False
        for i, s in enumerate(segs):
            if s[1] - s[0] < shortest:
                j = i - 1 if i > 0 else i + 1
                lo, hi = min(i, j), max(i, j)
                keep = segs[j][2]
                segs[lo:hi + 1] = [[segs[lo][0], segs[hi][1], keep]]
                changed = True; break
    merged = [segs[0]]
    for s in segs[1:]:
        if s[2] == merged[-1][2]: merged[-1][1] = s[1]
        else: merged.append(s)
    return merged


if MODE == 'a':
    print(f'4a: two seeds of the same setting, alternating every 8 s ({JOIN} joins)')
    for label in ('s2_std', 's2_fps15'):
        for rec in RECS:
            runs = {s: load(f'{S}/r7/{label}/{rec}_{s}.txt') for s in SEEDS}
            own = errors(rec, [f'{S}/r7/{label}/{rec}_{s}.txt' for s in SEEDS])
            t0 = min(min(runs[20]), min(runs[21])) * 1e-9; t1 = max(max(runs[20]), max(runs[21])) * 1e-9
            files, allres, allmoved, allscale = [], [], 0, []
            for x, y in [(20, 21), (22, 23), (24, 20)]:
                pieces, a, k = [], t0, 0
                while a < t1:
                    pieces.append((runs[x] if k % 2 == 0 else runs[y], a, a + 8.0)); a += 8.0; k += 1
                rows, res, moved, sc = stitch(pieces)
                f = f'{OUT}/a_{label}_{rec}_{x}_{y}.txt'; write(rows, f); files.append(f)
                allres += [r for r in res if r == r]; allmoved += moved; allscale += sc
            se = errors(rec, files)
            ok = all(min(own) - 1e-9 <= e <= max(own) + 1e-9 for e in se)
            print(f'  {label:8s} {rec}: own runs {st.mean(own):.1f} ({min(own):.1f}-{max(own):.1f}); stitched {", ".join(f"{e:.1f}" for e in se)}; '
                  f'join residual median {st.median(allres) if allres else float("nan"):.2f} cm over {len(allres)} joins, {allmoved} cuts moved; '
                  f'scale at joins {min(allscale) if allscale else 1:.3f}-{max(allscale) if allscale else 1:.3f} -> {"within" if ok else "OUTSIDE"}')
elif MODE == 'b':
    print('4b: every frame / every second frame stitched by brightness (under 30 over >= 4 s), same seed')
    for rec in RECS:
        tb, b = brightness_track(rec)
        segs = stretches(tb, b)
        dimtime = sum(s[1] - s[0] for s in segs if s[2]); total = segs[-1][1] - segs[0][0]
        files = []
        for s in SEEDS:
            r30, r15 = load(f'{S}/r7/s2_std/{rec}_{s}.txt'), load(f'{S}/r7/s2_fps15/{rec}_{s}.txt')
            # each run estimated its own camera delay, so time stamps differ by a few ms: the 30-fps
            # run is put on the 15-fps run's frames, nearest within 10 ms
            k30 = np.array(sorted(r30))
            moved30 = {}
            for g in r15:
                j = np.searchsorted(k30, g)
                best = min((abs(int(k30[c]) - g), int(k30[c])) for c in (j - 1, j) if 0 <= c < len(k30))
                if best[0] <= 10_000_000:
                    row = r30[best[1]].copy(); row[0] = g; moved30[g] = row
            r30 = moved30
            pieces = [(r15 if g[2] else r30, g[0] if i else -1e9, g[1] if i < len(segs) - 1 else 1e9) for i, g in enumerate(segs)]
            rows, res, moved, sc = stitch(pieces)
            f = f'{OUT}/b_{rec}_{s}.txt'; write(rows, f); files.append(f)
        e30 = errors(rec, [f'{S}/r7/s2_std/{rec}_{s}.txt' for s in SEEDS])
        e15 = errors(rec, [f'{S}/r7/s2_fps15/{rec}_{s}.txt' for s in SEEDS])
        eb = errors(rec, files)
        print(f'  {rec}: {len(segs)} stretches, dim {dimtime:.0f} of {total:.0f} s; every frame {st.mean(e30):.1f} ({min(e30):.1f}-{max(e30):.1f}); '
              f'every 2nd {st.mean(e15):.1f} ({min(e15):.1f}-{max(e15):.1f}); stitched {st.mean(eb):.1f} ({min(eb):.1f}-{max(eb):.1f})')


# 4f-1 and 4f-2 (modes f1, f2): two seeds alternating every 8 s as in 4a, shift joins, from the runs that
# carry <path>.seg (labels b_std, b_fps15; the same paths as s2_*).
def segload(label, rec, s):
    a = np.loadtxt(f'{S}/r7/{label}/{rec}_{s}.txt.seg')
    out, first = {}, {}
    for r in a:
        k = int(round(r[0])); loc = r[1] > 0 and r[3] > 0; sg = int(r[2])
        if loc: first.setdefault(sg, k)
        out[k] = (loc, (k - first[sg]) * 1e-9 if loc else -1.0)
    return out


def global_ratio(rx, ry, sx, sy):
    """median over pairs 0.5-1 s apart, both located in maps older than 2 s, of |dx| / |dy|"""
    keys = sorted(k for k in rx if k in ry and sx.get(k, (False, -1))[0] and sy.get(k, (False, -1))[0]
                  and sx[k][1] >= 2 and sy[k][1] >= 2)
    ks = np.array(keys); out = []
    for i, k in enumerate(keys[::3]):
        j = np.searchsorted(ks, k + 750_000_000)
        if j >= len(ks) or ks[j] - k > 1_000_000_000: continue
        dy = np.linalg.norm(ry[ks[j]][1:4] - ry[k][1:4])
        if dy > 0.02: out.append(np.linalg.norm(rx[ks[j]][1:4] - rx[k][1:4]) / dy)
    return (np.median(out), np.percentile(out, 75) / np.percentile(out, 25) - 1) if len(out) >= 10 else (1.0, np.nan)


def agree_cut(rx, ry, sx, sy, c):
    """the cut within +-2 s where both are located, neither started a map in the last 2 s, and their
    displacement over the surrounding second agrees best in length; c if none"""
    best = None
    for k in sorted(rx):
        tk = k * 1e-9
        if abs(tk - c) > 2.0 or k not in ry: continue
        if not (sx.get(k, (False, -1))[0] and sy.get(k, (False, -1))[0] and sx[k][1] >= 2 and sy[k][1] >= 2): continue
        lo, hi = k - 500_000_000, k + 500_000_000
        kk = [q for q in (min((q for q in rx if q >= lo), default=None), max((q for q in rx if q <= hi), default=None)) if q is not None]
        if len(kk) < 2 or kk[0] not in ry or kk[1] not in ry: continue
        dx = np.linalg.norm(rx[kk[1]][1:4] - rx[kk[0]][1:4]); dy = np.linalg.norm(ry[kk[1]][1:4] - ry[kk[0]][1:4])
        if dx < 0.02 or dy < 0.02: continue
        score = abs(np.log(dx / dy))
        if best is None or score < best[0]: best = (score, tk)
    return (best[1], True) if best else (c, False)


if MODE in ('f1', 'f2'):
    print(f'4{MODE}: two seeds alternating every 8 s, shift joins' + (', cut where the runs agree' if MODE == 'f1' else ', one size per run'))
    for label in ('b_std', 'b_fps15'):
        for rec in RECS:
            runs = {s: load(f'{S}/r7/{label}/{rec}_{s}.txt') for s in SEEDS}
            segs = {s: segload(label, rec, s) for s in SEEDS}
            own = errors(rec, [f'{S}/r7/{label}/{rec}_{s}.txt' for s in SEEDS])
            files, info = [], []
            for x, y in [(20, 21), (22, 23), (24, 20)]:
                rx, ry = runs[x], runs[y]
                if MODE == 'f2':
                    r, spread = global_ratio(rx, ry, segs[x], segs[y])
                    first = min(ry)
                    p0 = ry[first][1:4].copy()
                    ry = {k: np.r_[v[0], p0 + r * (v[1:4] - p0), v[4:]] for k, v in ry.items()}
                    info.append(f'{r:.3f}' + (f' (+-{100*spread/2:.1f} %)' if spread == spread else ''))
                t0 = min(min(rx), min(ry)) * 1e-9; t1 = max(max(rx), max(ry)) * 1e-9
                cuts = list(np.arange(t0 + 8.0, t1, 8.0))
                if MODE == 'f1':
                    moved = []
                    for i, c in enumerate(cuts):
                        out_run, in_run = (rx, ry) if i % 2 == 0 else (ry, rx)
                        so, si = (segs[x], segs[y]) if i % 2 == 0 else (segs[y], segs[x])
                        nc, ok = agree_cut(out_run, in_run, so, si, c)
                        moved.append(abs(nc - c) if ok else np.nan); cuts[i] = nc
                    info.append(f'{np.nansum(np.array(moved) > 0)} of {len(moved)} cuts moved, {np.isnan(moved).sum()} kept for want of a place')
                bounds = [t0 - 1] + cuts + [t1 + 1]
                pieces = [((rx, ry)[k % 2], bounds[k], bounds[k + 1]) for k in range(len(bounds) - 1)]
                rows, res, moved_, sc = stitch(pieces)
                f = f'{OUT}/{MODE}_{label}_{rec}_{x}_{y}.txt'; write(rows, f); files.append(f)
            se = errors(rec, files)
            ok = all(min(own) - 1e-9 <= e <= max(own) + 1e-9 for e in se)
            print(f'  {label:8s} {rec}: own {st.mean(own):.1f} ({min(own):.1f}-{max(own):.1f}); stitched {", ".join(f"{e:.1f}" for e in se)}; '
                  f'{"; ".join(info)} -> {"within" if ok else "OUTSIDE"}')
