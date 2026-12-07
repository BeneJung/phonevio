"""Do the picture misfits left by the whole-recording fit depend on what a frame looks like?

Reads what `final_check wholeFit=1 residuals=<file>` writes (one line per observation, and
`<file>.frames` with one line per fitted frame) and, per recording, relates the spread of the
misfit in a frame to the frame's brightness, sharpness, turn rate, image motion, number of
points, their spread over the image and their age. Reasoning and results: docs/OWN_VIO.md,
"Per-frame weights in the whole fit".

usage: residual_diag.py <name>=<file.res>[,<recording folder>] ...
       (the folder is for camera.csv, the exposure time; optional)
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

CHI2_MEDIAN = 1.3863  # median of the sum of two squared unit normals


def _rank(a: np.ndarray) -> np.ndarray:
    return np.argsort(np.argsort(a)).astype(float)


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 20 or np.ptp(a[ok]) == 0 or np.ptp(b[ok]) == 0:
        return float("nan")
    return float(np.corrcoef(_rank(a[ok]), _rank(b[ok]))[0, 1])


def robust_sigma(r2: np.ndarray) -> float:
    """Sigma per image axis from squared misfits (x^2 + y^2), by their median."""
    return float(np.sqrt(np.median(r2) / CHI2_MEDIAN)) if len(r2) else float("nan")


def fifths(prop: np.ndarray, frame_of_obs: np.ndarray, r2: np.ndarray) -> tuple[float, float]:
    """Sigma of all observations in the frames of the lowest and of the highest fifth of prop."""
    ok = np.isfinite(prop)
    lo, hi = np.quantile(prop[ok], [0.2, 0.8])
    p = prop[frame_of_obs]
    return robust_sigma(r2[p <= lo]), robust_sigma(r2[p >= hi])


def load(res: Path, folder: Path | None) -> dict:
    o = np.loadtxt(res)
    f = np.loadtxt(str(res) + ".frames")
    n = len(f)
    j = o[:, 0].astype(int)
    track = o[:, 3].astype(int)
    r2 = o[:, 6] ** 2 + o[:, 7] ** 2
    # per observation: its number within the track, the track's length, how far the point moved
    # in the image since the fitted frame before
    order = np.lexsort((j, track))
    age = np.zeros(len(o))
    length = np.zeros(len(o))
    flow = np.full(len(o), np.nan)
    prev_r = np.full((len(o), 2), np.nan)
    ts = track[order]
    bounds = np.flatnonzero(np.diff(ts)) + 1
    for a, b in zip(np.r_[0, bounds], np.r_[bounds, len(o)]):
        idx = order[a:b]
        age[idx] = np.arange(b - a)
        length[idx] = b - a
        step = np.hypot(np.diff(o[idx, 4]), np.diff(o[idx, 5]))
        consecutive = np.diff(j[idx]) == 1
        flow[idx[1:]] = np.where(consecutive, step, np.nan)
        prev_r[idx[1:]] = np.where(consecutive[:, None], o[idx[:-1], 6:8], np.nan)
    per = {k: np.full(n, np.nan) for k in
           ("sigma", "rms", "count", "spread", "flow", "age", "common", "blur")}
    for q in range(n):
        m = j == q
        c = int(m.sum())
        per["count"][q] = c
        if c < 8:
            continue
        per["sigma"][q] = robust_sigma(r2[m])
        per["rms"][q] = np.sqrt(r2[m].mean() / 2)
        per["spread"][q] = np.sqrt(o[m, 4].var() + o[m, 5].var())
        per["flow"][q] = np.nanmedian(flow[m]) if np.isfinite(flow[m]).any() else np.nan
        per["age"][q] = np.median(age[m])
        # the frame's mean misfit against what independent errors of this size would leave
        per["common"][q] = np.hypot(*o[m, 6:8].mean(0)) / (per["rms"][q] * np.sqrt(2 / c))
    per["turn"] = np.degrees(f[:, 3])
    per["brightness"] = f[:, 4]
    per["sharpness"] = f[:, 5]
    per["sharp/bright"] = f[:, 5] / np.maximum(f[:, 4], 1)
    if folder is not None and (folder / "camera.csv").exists():
        cam = np.genfromtxt(folder / "camera.csv", delimiter=",", skip_header=1)
        exposure = np.interp(f[:, 2], cam[:, 0], cam[:, 4])
        dt = np.median(np.diff(f[:, 2]))
        per["exposure"] = 1000 * exposure
        per["blur"] = per["flow"] * exposure / dt  # px the image moves while the shutter is open
    ok = np.isfinite(prev_r[:, 0])
    lag = np.corrcoef(np.r_[o[ok, 6], o[ok, 7]], np.r_[prev_r[ok, 0], prev_r[ok, 1]])[0, 1]
    return {"o": o, "j": j, "r2": r2, "age": age, "length": length, "flow": flow, "per": per,
            "lag": lag}


PROPS = ("brightness", "sharpness", "sharp/bright", "turn", "flow", "blur", "exposure", "count",
         "spread", "age")


def main(argv: list[str]) -> None:
    data = {}
    for a in argv:
        name, rest = a.split("=", 1)
        parts = rest.split(",")
        data[name] = load(Path(parts[0]), Path(parts[1]) if len(parts) > 1 else None)

    print("== per recording: misfit per image axis [px at the tracker's rows], all observations")
    print(f"{'recording':12} {'frames':>6} {'obs':>7} {'sigma':>6} {'rms':>6} {'>3px':>6} "
          f"{'lag-1':>6} {'common':>7} {'frame sigma p10/p50/p90':>24}")
    for name, d in data.items():
        p = d["per"]
        s = p["sigma"][np.isfinite(p["sigma"])]
        q = np.quantile(s, [0.1, 0.5, 0.9])
        print(f"{name:12} {len(p['sigma']):6d} {len(d['r2']):7d} {robust_sigma(d['r2']):6.2f} "
              f"{np.sqrt(d['r2'].mean() / 2):6.2f} {100 * (d['r2'] > 9).mean():5.1f}% "
              f"{d['lag']:6.2f} {np.nanmedian(p['common']):7.2f} "
              f"{q[0]:8.2f} /{q[1]:5.2f} /{q[2]:5.2f}")
    print("   lag-1: correlation of a point's misfit with its misfit in the fitted frame before.")
    print("   common: a frame's mean misfit over what independent errors would leave (1 = none).")

    print("\n== frame sigma against frame properties: Spearman rho; sigma of the observations in")
    print("   the lowest fifth -> highest fifth of the property's frames")
    for prop in PROPS:
        print(f"-- {prop}")
        for name, d in data.items():
            p = d["per"]
            if prop not in p or not np.isfinite(p[prop]).any():
                continue
            rho = spearman(p["sigma"], p[prop])
            lo, hi = fifths(p[prop], d["j"], d["r2"])
            ok = np.isfinite(p[prop])
            q = np.quantile(p[prop][ok], [0.1, 0.5, 0.9])
            print(f"   {name:12} rho {rho:+.2f}   sigma {lo:5.2f} -> {hi:5.2f} (x{hi / lo:4.2f})   "
                  f"property p10/p50/p90 {q[0]:.3g} / {q[1]:.3g} / {q[2]:.3g}")

    print("\n== per observation, all frames: sigma by bin")
    bins = {
        "age in fitted frames": ("age", [0, 1, 2, 4, 8, 16, 32, 1000]),
        "track length": ("length", [4, 6, 10, 20, 40, 1000]),
        "depth m": (None, [0, 0.5, 1, 2, 4, 8, 1000]),
        "radius px": ("radius", [0, 60, 100, 140, 180, 1000]),
        "own image motion px": ("flow", [0, 1, 3, 6, 12, 25, 1000]),
    }
    for label, (key, edges) in bins.items():
        print(f"-- {label}: bins {edges}")
        for name, d in data.items():
            o = d["o"]
            if key is None:
                v = o[:, 8]
            elif key == "radius":
                v = np.hypot(o[:, 4], o[:, 5])
            else:
                v = d[key]
            cells = []
            for a, b in zip(edges[:-1], edges[1:]):
                m = (v >= a) & (v < b)
                cells.append(f"{robust_sigma(d['r2'][m]):5.2f} ({100 * m.mean():2.0f}%)"
                             if m.sum() >= 50 else "    -      ")
            print(f"   {name:12} " + "  ".join(cells))


if __name__ == "__main__":
    main(sys.argv[1:])
