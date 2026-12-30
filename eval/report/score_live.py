"""Score the live stage on the nine EuRoC test flights (Sec. 4.2 "Live path", Figs. 4 and 5).

    uv run python eval/report/score_live.py <out.json>

Runs: out/livefix/<seq>_<seed>.txt.live (strictly live: each position at the scale known when its
frame came in) and <seq>_<seed>.txt (scale fitted at the stop), from `run_live.sh`. Both are scored
with `phonevio.bench.score_all`; the result has the keys "live" and "at_stop" (report:
data/b14_livefix.json).
"""

from __future__ import annotations

import json
import re
import shutil
import sys

from _work import BROOT, OUT, SETS, WORK
from sequences import TEST

from phonevio import bench


def main() -> None:
    src_dir = OUT / "livefix"
    seqs_all, sets = bench.load_sets(SETS, BROOT)
    seqs = [seqs_all[n] for n in sets["report"] if n in TEST]
    result = {}
    for kind, suffix in (("live", ".txt.live"), ("at_stop", ".txt")):
        root = WORK / f"bench_livefix_{kind}"
        if root.exists():
            shutil.rmtree(root)
        for q in seqs:
            for k in range(5):
                src = src_dir / f"{q.name}_{k}{suffix}"
                if not src.is_file() or not src.stat().st_size:
                    continue
                dst = root / q.name / "path" / f"run{k}.txt"
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(src, dst)
                log = src_dir / f"{q.name}_{k}.log"
                m = (
                    re.search(r"^([\d.]+) s (\d+) kB", log.read_text(errors="replace"), re.M)
                    if log.is_file()
                    else None
                )
                (dst.parent / f"work{k}").mkdir(exist_ok=True)
                dst.with_suffix(".run.json").write_text(
                    json.dumps(
                        {
                            "sequence": q.name,
                            "method": "path",
                            "run": k,
                            "exit": 0,
                            "wall_s": float(m.group(1)) if m else 0.0,
                            "rss_mb": None,
                            "command": ["(run_live.sh)", str(src)],
                        }
                    )
                    + "\n"
                )
        # not named "live": the bench would then pick the file to score itself
        scores = bench.score_all([q for q in seqs if (root / q.name).is_dir()], ["path"], root, {})
        result[kind] = {q: {"live": s["path"]} for q, s in scores.items()}
    json.dump(result, open(sys.argv[1], "w"), indent=1, default=str)
    print("written", sys.argv[1])


if __name__ == "__main__":
    main()
