"""One recording, several methods, one table: `phonevio compare <recording>`.

The quick, local way to compare Our VIO with ORB-SLAM3 (and any trajectory you have) on a single
recording, without the app. It reuses the benchmark (`bench.py`): the same runs, the same
alignment and the same scores, for one sequence at a time.

What it takes:
- a prepared sequence folder (`code/runs/<name>/` with `euroc/`, `recording/`, `orbslam3.yaml`,
  as `eval/bench/prepare.py` writes it), or
- a phone session folder (`rgb.mp4`, `imu.csv`, `odometry.csv`); it is prepared first, into
  `code/runs/<session>/` (or PHONEVIO_BENCH_ROOT), with `phonevio run --engine own`.

Methods:
- `pass`: Our VIO after a recording (the app's `scripts/final_check`), one run per seed;
- `cpp`: upstream C++ ORB-SLAM3 4452a3c, mono-inertial. The native Mac build of
  `~/.orbslam3-upstream/reference/bin` (ORBSLAM3_UPSTREAM_WORK) when it is there, else the Docker
  image of `docker/orbslam3`;
- `--load name=file`: any trajectory you already have (`time[ns] x y z qx qy qz qw`, camera
  centre), e.g. the app's exported `trajectory.txt` or an older run, scored the same way.

Reference: the sequence's `reference_tum.txt`: ground truth for EuRoC and TUM-VI, ARKit for phone
recordings (then the numbers say how close each method comes to ARKit, not to the truth).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np

from . import bench

UPSTREAM = Path(os.environ.get("ORBSLAM3_UPSTREAM_WORK", Path.home() / ".orbslam3-upstream"))
COLUMNS = ("method", "runs", "ATE SE3 [cm]", "ATE Sim3 [cm]", "scale", "tracked [%]",
           "maps", "runtime [s]")


def native_cpp() -> dict[str, str] | None:
    """Commands for the native upstream build (bench's {export}, {settings}, {work}), or None."""
    bin_dir = UPSTREAM / "reference" / "bin"
    euroc, tumvi = bin_dir / "mono_inertial_euroc", bin_dir / "mono_inertial_tum_vi"
    voc = next((v for v in (UPSTREAM / "upstream" / "ORB_SLAM3" / "Vocabulary" / "ORBvoc.txt",
                            UPSTREAM / "dist" / "ORBvoc.txt") if v.is_file()), None)
    if not euroc.is_file() or voc is None:
        return None
    q = lambda p: "'" + str(p).replace("'", "'\\''") + "'"
    e = f"{q(euroc)} {q(voc)} {{settings}} {{export}} {{export}}/timestamps.txt x"
    out = {"euroc": e, "phone": e}
    if tumvi.is_file():
        out["tumvi"] = (f"{q(tumvi)} {q(voc)} {{settings}} {{export}}/mav0/cam0/data "
                        "{export}/timestamps.txt {export}/mav0/imu0/data.csv x")
    return out


def _is_session(folder: Path) -> bool:
    return (folder / "imu.csv").is_file() and (folder / "rgb.mp4").is_file()


def sequence(folder: Path, root: Path | None = None) -> bench.Sequence:
    """The bench sequence of `folder`, a prepared sequence or a phone session (prepared here)."""
    folder = folder.resolve()
    if (folder / "euroc").is_dir() or (folder / "recording").is_dir():
        name = folder.name
        # Hilti: fisheye as TUM-VI, run with ORB-SLAM3's TUM-VI example (eval/bench/prepare.py)
        kind = "tumvi" if name.startswith(("tumvi-", "hilti-")) else (
            "euroc" if name.startswith("euroc-") else "phone")
        return bench.Sequence(name, folder, kind)
    if not _is_session(folder):
        raise ValueError(f"{folder}: neither a sequence folder (euroc/, recording/) nor a phone "
                         "session (rgb.mp4, imu.csv)")
    root = (root or Path(os.environ.get("PHONEVIO_BENCH_ROOT", bench.REPO / "runs"))).resolve()
    out = root / folder.name
    if not (out / "euroc" / "timestamps.txt").is_file():
        subprocess.run(["uv", "run", "phonevio", "run", str(folder), "--out", str(out),
                        "--engine", "own", "--no-open"], check=True, cwd=bench.REPO)
    link = out / "recording"
    if not link.exists():
        link.symlink_to(folder)
    return bench.Sequence(folder.name, out, "phone")


def load_given(seq: bench.Sequence, name: str, traj: Path, out_dir: Path) -> None:
    """Puts an existing trajectory into the output folder as method `name`, run 0."""
    folder = out_dir / seq.name / name
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy(traj, folder / "run0.txt")
    meta = {"sequence": seq.name, "method": name, "run": 0, "exit": 0, "wall_s": float("nan"),
            "rss_mb": None, "command": ["loaded", str(traj)]}
    (folder / "run0.run.json").write_text(json.dumps(meta, indent=1) + "\n")


def run(seq: bench.Sequence, methods: list[str], out_dir: Path, seeds: int = 1,
        parallel: int = 2, cpp: dict[str, str] | str | None = None,
        bin_dir: Path | None = None, pass_binary: Path | None = None,
        progress=None) -> list[str]:
    """Runs `methods` (pass, cpp) on `seq` into `out_dir`; returns what was skipped and why.
    `pass_binary`: a final_check built elsewhere (e.g. from another app branch); default: built
    from the app checkout beside this repository."""
    jobs, skipped = bench.plan_jobs([seq], methods, seeds, out_dir)
    if jobs:
        need = {j.base for j in jobs} & {"live", "pass"}
        if pass_binary:
            need.discard("pass")
        tools = bench.build_tools(bin_dir or out_dir / "bin", sorted(need))
        if pass_binary:
            tools["pass"] = pass_binary.resolve()
        bench.run_all(jobs, tools, None, cpp or native_cpp() or bench.CPP_DOCKER, parallel,
                      progress)
    return skipped


def score(seq: bench.Sequence, methods: list[str], out_dir: Path) -> dict:
    """Scores of every method found for `seq` in `out_dir` (bench.score_all's per-method dict)."""
    return bench.score_all([seq], methods, out_dir).get(seq.name, {})


def reference_kind(seq: bench.Sequence) -> str:
    if seq.reference is None:
        return "none (only tracked share and runtime)"
    return "ARKit (phone; not ground truth)" if seq.kind == "phone" else "ground truth"


def _cpp_maps(folder: Path) -> int | None:
    """Maps in ORB-SLAM3's atlas, summed over runs, from its logs ("There are N maps")."""
    total, found = 0, False
    for log in sorted(folder.glob("work*/log.txt")):
        m = re.search(r"There are (\d+) maps in the atlas", log.read_text(errors="replace"))
        if m:
            total, found = total + int(m.group(1)), True
    return total if found else None


def table(seq: bench.Sequence, scores: dict, out_dir: Path) -> str:
    """Markdown table, medians over runs; (min–max) where runs differ."""
    f = lambda st, d=1: bench._fmt(st, d)
    lines = [f"Recording: {seq.name} ({seq.kind}); reference: {reference_kind(seq)}.",
             "Positions of the camera centre, aligned to the reference over the frames both "
             "have (SE3: rotation and shift; Sim3: also scale). Scale = reference / method.", "",
             "| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for m, s in scores.items():
        cov = s["coverage"]
        cov_pct = {k: (100 * v if isinstance(v, float) and k != "n" else v)
                   for k, v in cov.items()}
        wall = [r["wall_s"] for r in s["runs"] if np.isfinite(r.get("wall_s", np.nan))]
        maps = _cpp_maps(out_dir / seq.name / m) if m == "cpp" else s.get("maps")
        ate = f(s["se3"])
        if all(r["poses"] == 0 for r in s["runs"]):
            codes = sorted({r["exit"] for r in s["runs"]})
            ate = f"failed (exit {', '.join(map(str, codes))})"
        lines.append(f"| {m} | {len(s['runs'])} | {ate} | {f(s['sim3'])} | "
                     f"{f(s['scale'], 3)} | {f(cov_pct, 0)} | "
                     f"{'–' if maps is None else maps} | "
                     f"{f(bench._stats(wall), 0) if wall else '–'} |")
    return "\n".join(lines) + "\n"


def compare(folder: Path, out_dir: Path, methods: list[str], seeds: int = 1,
            load: dict[str, Path] | None = None, parallel: int = 2,
            cpp: str | None = None, pass_binary: Path | None = None,
            progress=None) -> tuple[str, list[str]]:
    """The whole command: prepare, run, load, score, write `table.md`. Returns (table, skipped)."""
    seq = sequence(folder)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    skipped = run(seq, methods, out_dir, seeds, parallel, cpp, pass_binary=pass_binary,
                  progress=progress)
    for name, traj in (load or {}).items():
        load_given(seq, name, traj, out_dir)
    scores = score(seq, [*methods, *(load or {})], out_dir)
    text = table(seq, scores, out_dir)
    (out_dir / "table.md").write_text(text)
    (out_dir / "compare.json").write_text(json.dumps(
        {"sequence": seq.name, "folder": str(seq.folder), "kind": seq.kind,
         "reference": reference_kind(seq), "methods": methods,
         "loaded": {k: str(v) for k, v in (load or {}).items()}, "seeds": seeds,
         "skipped": skipped, "wall_s": time.monotonic() - t0}, indent=1) + "\n")
    return text, skipped
