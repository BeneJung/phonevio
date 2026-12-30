"""DM-VIO column of Table 2: runs DM-VIO in Docker (dmvio/Dockerfile) on the report's sequences.

    uv run python eval/report/run_dmvio.py [sequence ...] [--runs 5] [--parallel 2]

Default: all 22 EuRoC and TUM-VI sequences and the two Hilti ones. Settings are DM-VIO's own
(configs/euroc.yaml, configs/tumvi.yaml), always from the first frames of a sequence:
  EuRoC   the calibration and crop of dm-vio-python-tools, plus the two settings its configs
          recommend for starting at the first frame; no photometric calibration (mode=1)
  TUM-VI  the dataset's dso/ folder (16-bit images, vignette) and DM-VIO's TUM-VI calibration
  Hilti   as TUM-VI, but cam0's own calibration (from orbslam3.yaml, written by hilti_to_asl.py),
          rectified to a 640x480 pinhole of 100 deg, 8-bit images, mode=1
start=2 is needed: without it dmvio_dataset died at once with std::bad_alloc on EuRoC.

Reads <work>/data/euroc/<flight>/mav0, <work>/data/<seq>/dataset-<seq>_512_16 (with dso/) and
<work>/data/hilti/<name>/mav0; the exports in <work>/broot give the clock the scorer uses.
Writes <work>/bench/<seq>/dmvio/run<k>.txt (time [ns], IMU poses) and .run.json, as `phonevio bench`;
finished runs are kept. Score with score_baselines.py.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from _work import BROOT, WORK
from sequences import EUROC, FOLDER, HILTI, REPORT

DATA = WORK / "data"
PREPARED = WORK / "dmvio_in"  # small input files DM-VIO needs beside the images
CONFIGS = "/opt/dm-vio/configs"
COMMON = ["preset=0", "nogui=1", "useimu=1", "quiet=1", "start=2", "resultsPrefix=/out/"]
EUROC_CAMERA = (
    "458.654 457.296 367.215 248.375 -0.28340811 0.07395907 0.00019359 1.76187114e-05\n"
    "752 480\ncrop\n640 480\n"
)


def asl_folder(q: str) -> Path:
    """The dataset's mav0 folder of a sequence."""
    if q in EUROC:
        return DATA / "euroc" / EUROC[q] / "mav0"
    if q in HILTI:
        return DATA / "hilti" / FOLDER[q].removeprefix("hilti-") / "mav0"
    return DATA / q / f"dataset-{q}_512_16" / "mav0"


def stamps(csv: Path) -> np.ndarray:
    """First column of an ASL csv, in ns."""
    return np.loadtxt(csv, delimiter=",", comments="#", dtype=np.int64, usecols=0)


def image_times(mav0: Path) -> list[int]:
    return stamps(mav0 / "cam0" / "data.csv").tolist()


def prepare_euroc(mav0: Path, d: Path) -> None:
    """The layout download_euroc.py of dm-vio-python-tools leaves, without the images."""
    cam, gt = d / "cam0", d / "state_groundtruth_estimate0"
    (cam / "data").mkdir(parents=True, exist_ok=True)  # mount point of the images
    gt.mkdir(exist_ok=True)
    (gt / "data.csv").write_bytes((mav0 / gt.name / "data.csv").read_bytes())
    # Byte for byte dm-vio-python-tools' time files. Do not round: with times rounded to 1 us,
    # 11 of 17 runs on MH_04 diverged, against 2 of 9 with these.
    (cam / "times.txt").write_text("".join(f"{t} {t / 1e9}\n" for t in image_times(mav0)))
    (cam / "camera.txt").write_text(EUROC_CAMERA)
    rows = (mav0 / "imu0" / "data.csv").read_bytes().splitlines(keepends=True)
    imu = b"".join(r.replace(b",", b" ") for r in rows if not r.startswith(b"#"))
    (cam / "imu.txt").write_bytes(imu)


def prepare_hilti(mav0: Path, d: Path, settings: Path) -> None:
    """Camera, camera-IMU transformation and IMU rows (one at every image time, interpolated)."""
    (d / "cam0" / "images").mkdir(parents=True, exist_ok=True)  # mount point of the images
    times = "".join(f"{t} {t / 1e9:.9f}\n" for t in image_times(mav0))
    (d / "cam0" / "times.txt").write_text(times)

    text = settings.read_text()

    def value(key: str) -> float:
        return float(re.search(rf"^{re.escape(key)}:\s*([-\d.e]+)", text, re.M).group(1))

    keys = ("fx", "fy", "cx", "cy", "k1", "k2", "k3", "k4")
    camera = " ".join(str(value(f"Camera1.{k}")) for k in keys)
    size = f"{int(value('Camera.width'))} {int(value('Camera.height'))}"
    f = 270.0  # focal length of the rectified 640x480 image: 100 deg horizontal field of view
    (d / "cam0" / "camera.txt").write_text(
        f"EquiDistant {camera}\n{size}\n{f / 640} {f / 480} 0.499 0.499 0\n640 480\n"
    )
    m = re.search(r"IMU\.T_b_c1:.*?data:\s*\[([^\]]*)\]", text, re.S)
    T_cam_imu = np.linalg.inv(np.array([float(v) for v in m.group(1).split(",")]).reshape(4, 4))
    rows = "\n".join("  - [" + ", ".join(repr(float(v)) for v in r) + "]" for r in T_cam_imu)
    (d / "camchain.yaml").write_text(f"cam0:\n  T_cam_imu:\n{rows}\n")

    csv = mav0 / "imu0" / "data.csv"
    imu, t_imu = np.loadtxt(csv, delimiter=",", comments="#"), stamps(csv)
    t_cam = stamps(mav0 / "cam0" / "data.csv")
    t = np.union1d(t_imu, t_cam[(t_cam >= t_imu[0]) & (t_cam <= t_imu[-1])])
    x, x_imu = (t - t_imu[0]).astype(float), (t_imu - t_imu[0]).astype(float)
    v = np.stack([np.interp(x, x_imu, imu[:, c]) for c in range(1, 7)], 1)
    with open(d / "imu.txt", "w") as out:
        out.write("# timestamp[ns] w.x w.y w.z a.x a.y a.z\n")
        for ti, row in zip(t, v):
            out.write(f"{ti} " + " ".join(f"{a:.9f}" for a in row) + "\n")


def inputs(q: str) -> tuple[list[str], str, list[str]]:
    """Docker mounts, working folder in the container and dmvio_dataset's options for a sequence."""
    mav0, d = asl_folder(q), PREPARED / q
    images = str((mav0 / "cam0" / "data").resolve())
    if q in EUROC:
        prepare_euroc(mav0, d)
        return [f"{d}:/mav0:ro", f"{images}:/mav0/cam0/data:ro"], "/mav0/cam0", [
            "files=./data", "calib=./camera.txt", "mode=1", f"settingsFile={CONFIGS}/euroc.yaml",
            "init_ba_skipFirstKFs=1", "init_requestFullResetNormalizedErrorThreshold=0.8",
        ]  # fmt: skip
    if q in HILTI:
        prepare_hilti(mav0, d, BROOT / FOLDER[q] / "orbslam3.yaml")
        return [f"{d}:/seq:ro", f"{images}:/seq/cam0/images:ro"], "/seq/cam0", [
            "files=./images", "calib=./camera.txt", "imuFile=../imu.txt",
            "imuCalib=../camchain.yaml", "mode=1", "use16Bit=0",
            f"settingsFile={CONFIGS}/tumvi.yaml",
        ]  # fmt: skip
    calib = f"{CONFIGS}/tumvi_calib"
    return [f"{mav0.parent}:/seq:ro"], "/seq/dso/cam0", [
        "files=./images", f"calib={calib}/camera02.txt", f"gamma={calib}/pcalib.txt",
        "vignette=vignette.png", "imuFile=../imu.txt", "gtFile=../gt_imu.csv",
        f"imuCalib={calib}/camchain.yaml", "mode=0", "use16Bit=1",
        f"settingsFile={CONFIGS}/tumvi.yaml",
    ]  # fmt: skip


def clock_shift_s(q: str) -> int:
    """Whole seconds by which make_export.py moved the dataset's clock (DM-VIO keeps it)."""
    first = int(stamps(asl_folder(q) / "cam0" / "data.csv")[0])
    exported = int((BROOT / FOLDER[q] / "euroc" / "timestamps.txt").read_text().split()[0])
    shift, rest = divmod(first - exported, 1_000_000_000)
    if rest:
        raise ValueError(f"{q}: export and dataset differ by {first - exported} ns, not whole s")
    return shift


def run(q: str, k: int, mounts: list[str], cwd: str, options: list[str]) -> None:
    out = WORK / "bench" / q / "dmvio" / f"run{k}.txt"
    meta = out.with_suffix(".run.json")
    if meta.is_file():
        return
    work = out.parent / f"work{k}"
    work.mkdir(parents=True, exist_ok=True)
    cmd = ["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}"]
    for m in [*mounts, f"{work}:/out"]:
        cmd += ["-v", m]
    cmd += ["-w", cwd, "vamr/dmvio", "/opt/dm-vio/build/bin/dmvio_dataset", *options, *COMMON]
    t0 = time.monotonic()
    with open(work / "log.txt", "w") as log:
        code = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT).returncode
    wall = time.monotonic() - t0
    result, shift = work / "resultScaled.txt", clock_shift_s(q)
    lines = []
    for ln in result.read_text().splitlines() if result.is_file() else []:
        t, *pose = ln.split()
        lines.append(f"{(float(t) - shift) * 1e9:.0f} {' '.join(pose[:7])}\n")
    out.write_text("".join(lines))
    info = {"sequence": q, "method": "dmvio", "run": k, "exit": code, "wall_s": wall}
    meta.write_text(json.dumps({**info, "rss_mb": None, "command": cmd}) + "\n")
    print(f"{q} run{k}: exit {code}, {len(lines)} poses, {wall:.0f} s", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="DM-VIO runs for Table 2")
    ap.add_argument("sequences", nargs="*", default=REPORT + HILTI)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--parallel", type=int, default=2)
    args = ap.parse_args()
    with ThreadPoolExecutor(args.parallel) as pool:
        jobs = []
        for q in args.sequences:
            prepared = inputs(q)
            jobs += [pool.submit(run, q, k, *prepared) for k in range(args.runs)]
        for job in jobs:
            job.result()


if __name__ == "__main__":
    main()
