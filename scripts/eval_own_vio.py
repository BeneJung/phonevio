"""Evaluate the own odometry on processed recordings, over several random seeds.

    uv run python scripts/eval_own_vio.py LABEL [--seeds 5] [--jobs 5] [--out eval/]
        [--runs runs/advio-15 runs/9559250e9a ...] [--set key=value ...] [--frontend key=value ...]
        [--tracks-dir DIR]

    --set       VOConfig fields, e.g. --set inertial=0 metric_min_s=6
    --frontend  FrontendConfig fields, e.g. --frontend gain_sigma=0
    --tracks-dir  take the tracks from DIR/<run name>.csv (frame,id,x,y) instead of the
                front end here, e.g. those of the phone's tracker (the app's
                scripts/track_dump)

Every run directory needs euroc/ (written by `phone2vio run`). The reference is
euroc/reference_tum.txt (the phone's own tracker or ground truth) or, without it,
f_inertial.txt (ORB-SLAM3 with the IMU). Tracks are computed once per recording and
frontend setting and cached in the output folder.

Why seeds: the RANSAC steps draw random samples, and the error of one run on the same data
varies by up to 5 cm with them (docs/OWN_VIO.md). A change is judged on the mean.

Reported per recording: position error after a rigid alignment without scale (metres as
they come out), the scale error a similarity alignment would have removed, the error with
that scale freed, the number of maps needed and the share of frames located by vision.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import pickle
import subprocess
import sys
from pathlib import Path

import numpy as np

DEFAULT_RUNS = ["advio-15", "9559250e9a", "76f5cdbb01", "iphone-lego1", "iphone-lego2",
                "iphone-lego3", "iphone-pots1", "iphone-pots2"]


def _typed(cls, pairs):
    out = {}
    defaults = cls()
    for pair in pairs:
        key, value = pair.split("=", 1)
        default = getattr(defaults, key)
        if isinstance(default, bool):
            out[key] = value in ("1", "true", "True")
        elif isinstance(default, str) or default is None:
            out[key] = value
        else:
            out[key] = type(default)(float(value))
    return out


def _reference(run: Path):
    ref = run / "euroc" / "reference_tum.txt"
    if ref.is_file():
        d = np.loadtxt(ref, ndmin=2)
        return d[:, 0], d[:, 1:4]
    d = np.loadtxt(run / "f_inertial.txt", ndmin=2)  # ORB-SLAM3: nanoseconds, repeats possible
    _, first = np.unique(d[:, 0], return_index=True)
    d = d[np.sort(first)]
    return d[:, 0] * 1e-9, d[:, 1:4]


def _ate(t, p, ref, with_scale):
    from phone2vio.evaluate import umeyama

    tr, pr = ref
    m = (t >= tr[0]) & (t <= tr[-1])
    pri = np.stack([np.interp(t[m], tr, pr[:, k]) for k in range(3)], axis=1)
    s, R, tt = umeyama(p[m], pri, with_scale)
    err = np.linalg.norm(p[m] @ (s * R).T + tt - pri, axis=1)
    return float(np.sqrt(np.mean(err**2))), float(s)


def one(run: Path, seed: int, vo_kw: dict, fe_kw: dict, out: Path,
        tracks_dir: Path | None = None) -> None:
    from phone2vio.vio.frontend import FrontendConfig, FrontendResult, load_euroc, run_frontend
    from phone2vio.vio.pipeline import run_own_vio
    from phone2vio.vio.vo import VOConfig

    target = out / f"{run.name}_{seed}.json"
    if target.is_file():
        return
    seq = load_euroc(run / "euroc")
    tag = "-".join(f"{k}{v}" for k, v in sorted(fe_kw.items())) or "default"
    cache = out.parent / "tracks" / f"{run.name}_{tag}.pkl"
    cache.parent.mkdir(parents=True, exist_ok=True)
    if tracks_dir is not None:
        rows = np.loadtxt(tracks_dir / f"{run.name}.csv", delimiter=",", skiprows=1, ndmin=2)
        by_id: dict[int, list[tuple[int, float, float]]] = {}
        for k, i, x, y in rows:
            by_id.setdefault(int(i), []).append((int(k), float(x), float(y)))
        tracks = FrontendResult(stats=[], track_lengths=[len(v) for v in by_id.values()],
                                tracks=by_id)
    elif cache.is_file():
        tracks = pickle.loads(cache.read_bytes())
    else:
        tracks = run_frontend(seq, FrontendConfig(**fe_kw), keep_tracks=True)
        tmp = cache.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_bytes(pickle.dumps(tracks))
        tmp.replace(cache)
    res = run_own_vio(seq, tracks, VOConfig(seed=seed, **vo_kw))
    ref = _reference(run)
    v = res.valid
    rigid, _ = _ate(res.t[v], res.p[v], ref, False)
    freed, s = _ate(res.t[v], res.p[v], ref, True)
    target.write_text(json.dumps({
        "run": run.name, "seed": seed, "metric_cm": 100 * rigid, "scale_pct": 100 * (1 / s - 1),
        "freed_cm": 100 * freed, "maps": int(res.vo.segment.max() + 1),
        "vision_pct": 100 * float(res.from_vision.mean()), "metres_from": res.metres_from}))


def summary(label: str, runs: list[Path], out: Path) -> str:
    rows = [json.loads(f.read_text()) for f in sorted(out.glob("*.json"))]
    lines = [f"== {label}: {len(rows)} runs"]
    means, worst = [], []
    for run in runs:
        r = [x for x in rows if x["run"] == run.name]
        if not r:
            continue
        m = np.array([x["metric_cm"] for x in r])
        sc = np.array([x["scale_pct"] for x in r])
        means.append(m.mean())
        worst.append(m.max())
        lines.append(
            f"  {run.name:13s} metric {m.mean():5.1f} +- {m.std():4.1f} cm ({m.min():5.1f} to "
            f"{m.max():5.1f}) | scale {sc.mean():+5.1f} +- {sc.std():4.1f} % | scale freed "
            f"{np.mean([x['freed_cm'] for x in r]):5.1f} cm | maps "
            f"{np.mean([x['maps'] for x in r]):.1f} | by vision "
            f"{np.mean([x['vision_pct'] for x in r]):5.1f} % | {len(r)} seeds")
    if means:
        lines.append(f"  mean over recordings: {np.mean(means):.1f} cm; "
                     f"mean of the worst seed: {np.mean(worst):.1f} cm")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("label")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--out", type=Path, default=Path("eval"))
    ap.add_argument("--runs", nargs="*", type=Path,
                    default=[Path("runs") / n for n in DEFAULT_RUNS])
    ap.add_argument("--set", nargs="*", default=[], dest="vo")
    ap.add_argument("--frontend", nargs="*", default=[])
    ap.add_argument("--tracks-dir", type=Path)
    ap.add_argument("--one", nargs=2, metavar=("RUN", "SEED"), help=argparse.SUPPRESS)
    a = ap.parse_args()
    from phone2vio.vio.frontend import FrontendConfig
    from phone2vio.vio.vo import VOConfig

    vo_kw, fe_kw = _typed(VOConfig, a.vo), _typed(FrontendConfig, a.frontend)
    assert {f.name for f in dataclasses.fields(VOConfig)} >= set(vo_kw)
    out = a.out / a.label
    out.mkdir(parents=True, exist_ok=True)
    if a.one:
        one(Path(a.one[0]), int(a.one[1]), vo_kw, fe_kw, out, a.tracks_dir)
        return
    # One process per run and one thread per process: a pool hangs when a worker dies, and
    # several processes with a full set of BLAS threads each slow one another down.
    env = dict(os.environ, VECLIB_MAXIMUM_THREADS="1", OMP_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1")
    todo = [(r, s) for r in a.runs for s in range(a.seeds)]
    running: list[subprocess.Popen] = []
    base = [sys.executable, __file__, a.label, "--out", str(a.out)]
    if a.vo:
        base += ["--set", *a.vo]
    if a.frontend:
        base += ["--frontend", *a.frontend]
    if a.tracks_dir:
        base += ["--tracks-dir", str(a.tracks_dir)]
    while todo or running:
        running = [p for p in running if p.poll() is None]
        while todo and len(running) < a.jobs:
            r, s = todo.pop(0)
            running.append(subprocess.Popen(base + ["--one", str(r), str(s)], env=env))
        if running:
            try:
                running[0].wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
    text = summary(a.label, a.runs, out)
    (out / "summary.txt").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
