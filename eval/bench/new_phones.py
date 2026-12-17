"""Builds the set `new-phones` (`phonevio bench`) from the newest recordings in data/raw.

Every recording folder (one with imu.csv and rgb.mp4) under data/raw, one or two levels deep,
last changed on or after --since, or named in --ids, is prepared as `prepare.py phone` does
(kept if already there) and listed as kind phone with start_end true (walks that end on the
spot they started from). Writes a manifest: eval/bench/sets.yaml plus these sequences and the
set new-phones, and prints its path on the last line.

usage: uv run python -I eval/bench/new_phones.py [--since 2026-12-11] [--ids a,b]
                                                [--raw <data/raw>] [--manifest <out.yaml>]
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
CODE = HERE.parents[1]


def recordings(raw: Path) -> list[Path]:
    found = []
    for d in sorted(raw.glob("*")) + sorted(raw.glob("*/*")):
        if d.is_dir() and (d / "imu.csv").is_file() and (d / "rgb.mp4").is_file():
            found.append(d)
    return found


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", default="2026-12-11", help="first day (YYYY-MM-DD), local time")
    ap.add_argument("--ids", default="", help="recordings to take whatever their date, comma separated")
    ap.add_argument("--raw", type=Path, default=CODE.parent / "data" / "raw")
    ap.add_argument("--manifest", type=Path, default=None,
                    help="default: <root>/new-phones.yaml (root: code/runs or PHONEVIO_BENCH_ROOT)")
    a = ap.parse_args()
    root = Path(os.environ.get("PHONEVIO_BENCH_ROOT", CODE / "runs"))
    since = dt.datetime.fromisoformat(a.since).timestamp()
    ids = {i.strip() for i in a.ids.split(",") if i.strip()}
    chosen = [d for d in recordings(a.raw) if d.name in ids or (not ids and d.stat().st_mtime >= since)]
    if ids - {d.name for d in chosen}:
        sys.exit(f"not found under {a.raw}: {sorted(ids - {d.name for d in chosen})}")
    for d in chosen:
        print(f"preparing {d.name} ({dt.datetime.fromtimestamp(d.stat().st_mtime):%Y-%m-%d %H:%M})", flush=True)
        subprocess.run([sys.executable, "-I", str(HERE / "prepare.py"), "phone", str(d)], check=True, cwd=CODE)
    data = yaml.safe_load((HERE / "sets.yaml").read_text())
    for d in chosen:
        data["sequences"][d.name] = {"kind": "phone", "start_end": True}
    data["sets"]["new-phones"] = [d.name for d in chosen]
    out = a.manifest or root / "new-phones.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("# written by eval/bench/new_phones.py\n" + yaml.safe_dump(data, sort_keys=False))
    print(f"{len(chosen)} recording(s): {', '.join(d.name for d in chosen) or 'none'}")
    print(out)


if __name__ == "__main__":
    main()
