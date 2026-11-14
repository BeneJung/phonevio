"""Run ORB-SLAM3 in Docker on a EuRoC folder and explain failures."""

from __future__ import annotations

import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

IMAGE = "phone2vio/orbslam3"
VOCAB = "/opt/ORB_SLAM3/Vocabulary/ORBvoc.txt"


@dataclass
class RunResult:
    ok: bool
    trajectory: Path | None
    keyframes: Path | None
    log: Path
    seconds: float
    n_poses: int = 0
    coverage: float = 0.0  # fraction of input frames that have a pose
    problems: list[str] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)


def docker_running() -> bool:
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def image_available(image: str = IMAGE) -> bool:
    r = subprocess.run(["docker", "image", "inspect", image], capture_output=True)
    return r.returncode == 0


def run_orbslam3(euroc: Path, settings: Path, out: Path, inertial: bool = True,
                 image: str = IMAGE, timeout_s: int | None = None) -> RunResult:
    euroc, settings, out = Path(euroc).resolve(), Path(settings).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    name = "inertial" if inertial else "mono"
    binary = "mono_inertial_euroc" if inertial else "mono_euroc"
    log = out / f"orbslam3_{name}.log"
    for stale in (out / f"f_{name}.txt", out / f"kf_{name}.txt"):
        stale.unlink(missing_ok=True)
    n_in = sum(1 for _ in open(euroc / "timestamps.txt"))
    if timeout_s is None:
        # ORB-SLAM3 plays the sequence back in real time; allow a generous margin. It is also
        # known to hang on shutdown after a failed initialisation, hence the hard limit.
        timeout_s = int(90 + 0.1 * n_in)
    container = f"phone2vio-{name}-{os.getpid()}"
    cmd = ["docker", "run", "--rm", "--name", container, "-v", f"{euroc}:/data:ro", "-v", f"{out}:/out",
           "-v", f"{settings}:/settings.yaml:ro", "-w", "/out", image,
           binary, VOCAB, "/settings.yaml", "/data", "/data/timestamps.txt", name]
    t0 = time.time()
    with open(log, "w") as fh:
        fh.write("$ " + " ".join(cmd) + "\n")
        fh.flush()
        try:
            rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=timeout_s).returncode
        except subprocess.TimeoutExpired:
            rc = -999
            subprocess.run(["docker", "kill", container], capture_output=True)
    res = RunResult(ok=False, trajectory=None, keyframes=None, log=log, seconds=time.time() - t0)
    text = log.read_text(errors="replace")
    res.stats = {
        "tracking_lost": len(re.findall(r"Fail to track local map", text)),
        "map_resets": len(re.findall(r"Reseting active map|SYSTEM-> Reseting", text)),
        "new_maps": len(re.findall(r"Creation of new map", text)),
        "not_enough_motion": len(re.findall(r"[Nn]ot enough (acceleration|motion)", text)),
        "bad_imu": len(re.findall(r"bad imu flag|scale too small", text)),
        "imu_init": len(re.findall(r"end VIBA|start VIBA", text)),
    }
    traj = out / f"f_{name}.txt"
    if traj.is_file() and traj.stat().st_size > 0:
        res.trajectory, res.keyframes = traj, out / f"kf_{name}.txt"
        res.n_poses = int(np.loadtxt(traj, ndmin=2).shape[0])
        res.coverage = res.n_poses / max(n_in, 1)

    if rc == -999:
        res.problems.append(f"Stopped after {timeout_s} s without finishing (ORB-SLAM3 hangs "
                            "on shutdown when it never initialised).")
    elif rc == 125 or "Unable to find image" in text:
        res.problems.append(f"Docker image '{image}' is missing. Build it once with "
                            "`phone2vio setup` (20-25 minutes).")
    elif rc in (139, 134, -11, -6):
        res.problems.append("ORB-SLAM3 crashed (segmentation fault). This usually follows a "
                            "failed initialisation; see the log.")
    elif rc != 0:
        res.problems.append(f"ORB-SLAM3 exited with code {rc}; see the log.")
    if res.n_poses == 0:
        res.problems.append("No trajectory was produced: the system never initialised.")
        if inertial and res.stats["bad_imu"]:
            res.problems.append(
                f"The map was reset {res.stats['map_resets']} times because vision and IMU "
                "disagreed. Typical causes: wrong camera-IMU time offset or rotation, or "
                "acceleration without gravity. Check the self-calibration output above.")
        elif inertial:
            res.problems.append("Inertial initialisation needs a few seconds of varied motion "
                                "(rotation about two axes plus sideways translation) and a "
                                "correct camera-IMU rotation and time offset.")
    elif res.coverage < 0.6:
        res.problems.append(f"Only {res.coverage * 100:.0f} % of the frames were tracked "
                            f"({res.stats['tracking_lost']} tracking losses, "
                            f"{res.stats['map_resets']} map resets).")
    res.ok = res.n_poses > 0 and res.coverage >= 0.6
    return res
