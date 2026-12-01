"""Evaluate the odometry of the app (Swift, app/StrayScanner/StrayScanner/Odometry) on the
same recordings and with the same error measure as scripts/eval_own_vio.py.

    uv run python scripts/eval_swift_vio.py LABEL --binary PATH/vio_check --tracks-dir DIR
        [--seeds 5] [--runs runs/advio-15 ...] [--out eval/] [--set name=value ...]

    --binary      the command line check, built from the app's scripts/vio_check
    --tracks-dir  DIR/<run name>.csv (frame,id,x,y): tracks of the phone's tracker
                  (scripts/track_dump) or, with --python-tracks, written here from the
                  cached tracks of the Python front end (eval/tracks/<run>_default.pkl)
"""

from __future__ import annotations

import argparse
import json
import pickle
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from eval_own_vio import DEFAULT_RUNS, _ate, _reference, summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("label")
    ap.add_argument("--binary", type=Path, required=True)
    ap.add_argument("--tracks-dir", type=Path)
    ap.add_argument("--raw-root", type=Path,
                    help="the binary is scripts/final_check: it reads the recording as the app stored it, "
                         "found as RAW_ROOT/*/<run name>")
    ap.add_argument("--live", action="store_true",
                    help="the binary is scripts/live_check: it tracks by itself and also writes what was shown live")
    ap.add_argument("--python-tracks", action="store_true")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--out", type=Path, default=Path("eval"))
    ap.add_argument("--runs", nargs="*", type=Path, default=[Path("runs") / n for n in DEFAULT_RUNS])
    ap.add_argument("--set", nargs="*", default=[], dest="settings")
    a = ap.parse_args()
    out = a.out / a.label
    out.mkdir(parents=True, exist_ok=True)
    if a.tracks_dir:
        a.tracks_dir.mkdir(parents=True, exist_ok=True)
    if a.python_tracks:
        for run in a.runs:
            target = a.tracks_dir / f"{run.name}.csv"
            if target.is_file():
                continue
            tracks = pickle.loads((a.out / "tracks" / f"{run.name}_default.pkl").read_bytes())
            rows = sorted((k, i, x, y) for i, obs in tracks.tracks.items() for k, x, y in obs)
            target.write_text("frame,id,x,y\n" + "".join(f"{k},{i},{x:.3f},{y:.3f}\n" for k, i, x, y in rows))

    def one(job):
        run, seed = job
        target = out / f"{run.name}_{seed}.json"
        if target.is_file():
            return
        traj = out / f"{run.name}_{seed}.txt"
        source = [] if a.live or a.raw_root else [str(a.tracks_dir / f"{run.name}.csv")]
        data = run / "euroc"
        if a.raw_root:
            found = sorted(a.raw_root.glob(f"*/{run.name}"))
            if not found:
                print(run.name, "has no stored recording under", a.raw_root)
                return
            data = found[0]
        r = subprocess.run([str(a.binary), str(data), *source, str(traj), f"seed={seed}", *a.settings],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(run.name, seed, "failed:", r.stderr.strip()[-300:])
            return
        d = np.loadtxt(traj, ndmin=2)
        t, p = d[:, 0] * 1e-9, d[:, 1:4]
        ref = _reference(run)
        rigid, _ = _ate(t, p, ref, False)
        freed, s = _ate(t, p, ref, True)
        last = Path(str(traj) + ".log").read_text().strip().splitlines()[-1]
        maps = int(last.split("maps ")[1].split(",")[0])
        vision = float(last.split("by vision ")[1].split(" %")[0])
        seconds = float(last.rsplit(", ", 1)[1].split(" s")[0])
        extra = {}
        if a.live:
            d = np.loadtxt(str(traj) + ".live", ndmin=2)
            extra["shown_cm"] = 100 * _ate(d[:, 0] * 1e-9, d[:, 1:4], ref, False)[0]
            f = np.genfromtxt(str(traj) + ".fits", delimiter=",", skip_header=1, ndmin=2)
            ok = np.isfinite(f[:, 1]) & np.isfinite(f[:, 2])
            extra["first_scale_s"] = float(f[ok, 0][0]) if ok.any() else float("nan")
            extra["scale_off_pct"] = float(100 * np.median(np.abs(f[ok, 1] / f[ok, 2] - 1))) if ok.any() else float("nan")
            extra["scale_off_max_pct"] = float(100 * np.max(np.abs(f[ok, 1] / f[ok, 2] - 1))) if ok.any() else float("nan")
        target.write_text(json.dumps({**extra,
            "run": run.name, "seed": seed, "metric_cm": 100 * rigid, "scale_pct": 100 * (1 / s - 1),
            "freed_cm": 100 * freed, "maps": maps, "vision_pct": vision, "seconds": seconds,
            "metres_from": last.split("metres from ")[1].split(",")[0]}))

    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(one, [(r, s) for r in a.runs for s in range(a.seeds)]))
    text = summary(a.label, a.runs, out)
    secs = [json.loads(f.read_text())["seconds"] for f in out.glob("*.json")]
    text += f"\n  odometry time per recording: mean {np.mean(secs):.1f} s, longest {np.max(secs):.1f} s"
    if a.live:
        rows = [json.loads(f.read_text()) for f in sorted(out.glob("*.json"))]
        text += "\n  shown live (scale as known when each frame came in), mean over seeds:"
        means = []
        for run in a.runs:
            mine = [r for r in rows if r["run"] == run.name]
            if not mine:
                continue
            g = lambda key: float(np.nanmean([r[key] for r in mine]))
            means.append(g("shown_cm"))
            text += (f"\n    {run.name:13s} {g('shown_cm'):5.1f} cm | first scale after {g('first_scale_s'):4.1f} s | "
                     f"live scale against the final one: median {g('scale_off_pct'):4.1f} %, largest {g('scale_off_max_pct'):5.1f} %")
        text += f"\n    mean over recordings: {np.mean(means):.1f} cm"
    (out / "summary.txt").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
