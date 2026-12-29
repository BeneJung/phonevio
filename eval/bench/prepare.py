"""Writes a benchmark sequence folder (`phonevio bench`, src/phonevio/bench.py) from a dataset.

  euroc <ASL sequence folder>    -> <root>/euroc-<name>/: euroc/ (make_export.py), recording/
                                     (make_recording.py), orbslam3.yaml (upstream's
                                     Monocular-Inertial/EuRoC.yaml)
  tumvi <dataset-roomN_512_16>   -> <root>/tumvi-roomN/: the same, with Monocular-Inertial/TUM-VI.yaml
                                     (also dataset-corridorN_512_16 -> tumvi-corridorN/)
  hilti <ASL folder>             -> <root>/hilti-<name>/: the same, with the folder's own
                                     orbslam3.yaml (`hilti_to_asl.py` writes both from a bag)
  phone <session folder>         -> <root>/<session>/: euroc/ and orbslam3.yaml by
                                     `phonevio run --engine own`, recording/ a link to the session

<root> is code/runs, or PHONEVIO_BENCH_ROOT. Upstream's settings are read from the C++ build
folder (ORBSLAM3_UPSTREAM_WORK, default ~/.orbslam3-upstream: upstream/ORB_SLAM3/Examples) or
from --examples <folder>. An existing part is kept; delete it to write it again.

usage: uv run python -I eval/bench/prepare.py euroc|tumvi|hilti|phone <folder> [--examples <dir>]
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE = HERE.parents[1]
GT = CODE / "eval" / "ground_truth"


def _examples(args: list[str]) -> Path:
    if "--examples" in args:
        return Path(args[args.index("--examples") + 1])
    work = Path(os.environ.get("ORBSLAM3_UPSTREAM_WORK", Path.home() / ".orbslam3-upstream"))
    return work / "upstream" / "ORB_SLAM3" / "Examples"


def _py(script: Path, *args: Path) -> None:
    subprocess.run([sys.executable, "-I", str(script), *map(str, args)], check=True, cwd=GT)


def _video_size(recording: Path) -> None:
    """size.txt (width height), which the Linux build of eval/report reads."""
    size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=width,height", "-of", "csv=p=0:s=\\ ",
                           str(recording / "rgb.mp4")], check=True, capture_output=True, text=True)
    (recording / "size.txt").write_text(size.stdout)


def dataset(kind: str, seq: Path, root: Path, examples: Path) -> Path:
    if kind == "euroc":
        name, settings = f"euroc-{seq.name}", examples / "Monocular-Inertial" / "EuRoC.yaml"
    elif kind == "hilti":
        name, settings = f"hilti-{seq.name}", seq / "orbslam3.yaml"
    else:
        m = re.search(r"(?:room|corridor)\d", seq.name)
        if not m:
            raise SystemExit(f"{seq.name}: expected a TUM-VI room or corridor (dataset-roomN_512_16)")
        name, settings = f"tumvi-{m.group()}", examples / "Monocular-Inertial" / "TUM-VI.yaml"
    if not settings.is_file():
        raise SystemExit(f"no settings at {settings} (--examples <ORB_SLAM3/Examples>)")
    out = root / name
    out.mkdir(parents=True, exist_ok=True)
    extra = [settings] if kind in ("tumvi", "hilti") else []
    if not (out / "euroc" / "timestamps.txt").is_file():
        _py(GT / "make_export.py", seq, out / "euroc", *extra)
    if not (out / "recording" / "imu.csv").is_file():
        _py(GT / "make_recording.py", seq, out / "recording", *extra)
    if not (out / "recording" / "size.txt").is_file() and shutil.which("ffprobe"):
        _video_size(out / "recording")
    if not (out / "orbslam3.yaml").is_file():
        shutil.copy(settings, out / "orbslam3.yaml")
    return out


def phone(session: Path, root: Path) -> Path:
    out = root / session.name
    if not (out / "euroc" / "timestamps.txt").is_file():
        subprocess.run(["uv", "run", "phonevio", "run", str(session), "--out", str(out),
                        "--engine", "own", "--no-open"], check=True, cwd=CODE)
    link = out / "recording"
    if not link.exists():
        link.symlink_to(session.resolve())
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) < 2 or args[0] not in ("euroc", "tumvi", "hilti", "phone"):
        raise SystemExit(__doc__)
    root = Path(os.environ.get("PHONEVIO_BENCH_ROOT", CODE / "runs"))
    folder = Path(args[1]).resolve()
    done = (phone(folder, root) if args[0] == "phone"
            else dataset(args[0], folder, root, _examples(args)))
    print(f"ready: {done}")
