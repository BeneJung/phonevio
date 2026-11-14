"""Check the computer: is everything needed for the demo present and working?"""

from __future__ import annotations

import platform
import shutil
import subprocess
from pathlib import Path

from .checks import ERROR, INFO, OK, WARN, Finding
from .runners.orbslam3 import IMAGE, image_available


def _run(cmd: list[str], timeout: int = 20) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, str(e)


def run_doctor(workdir: Path) -> list[Finding]:
    out = [Finding(INFO, "host", f"{platform.system()} {platform.machine()}, "
                   f"Python {platform.python_version()}")]
    try:
        import cv2
        ffmpeg = "FFMPEG:                      YES" in cv2.getBuildInformation()
        level = OK if ffmpeg or platform.system() == "Darwin" else WARN
        out.append(Finding(level, "opencv", f"OpenCV {cv2.__version__} "
                           f"({'with' if ffmpeg else 'without'} FFmpeg video decoding)",
                           "Without FFmpeg, phone videos may not decode: "
                           "pip install --force-reinstall opencv-python-headless"))
    except ImportError:
        out.append(Finding(ERROR, "opencv", "OpenCV is not installed.", "Run `uv sync`."))

    if shutil.which("ffprobe"):
        out.append(Finding(OK, "ffprobe", "ffprobe found (exact frame counts)."))
    else:
        out.append(Finding(WARN, "ffprobe", "ffprobe not found; frame counts come from the "
                           "video header and may be off.",
                           "macOS: brew install ffmpeg   Ubuntu: sudo apt install ffmpeg"))

    if not shutil.which("docker"):
        out.append(Finding(ERROR, "docker", "Docker is not installed.",
                           "Install Docker Desktop (macOS/Windows) or docker.io (Linux)."))
    else:
        rc, text = _run(["docker", "info", "--format",
                         "{{.ServerVersion}}|{{.Architecture}}|{{.NCPU}}|{{.MemTotal}}"])
        if rc != 0:
            hint = ("Start Docker Desktop and wait for the whale icon to settle."
                    if platform.system() != "Linux" else
                    "sudo systemctl start docker; add yourself to the docker group.")
            out.append(Finding(ERROR, "docker", "Docker is installed but the daemon is not "
                               "running or not reachable.", hint))
        else:
            ver, arch, ncpu, mem = text.split("|")
            gb = int(mem) / 2**30
            out.append(Finding(OK, "docker", f"Docker {ver} ({arch}, {ncpu} CPUs, "
                               f"{gb:.1f} GB RAM for containers)."))
            if gb < 5.5:
                out.append(Finding(WARN, "docker_mem", f"Docker has only {gb:.1f} GB RAM.",
                                   "Building ORB-SLAM3 needs about 6 GB: Docker Desktop > "
                                   "Settings > Resources > Memory."))
            if image_available():
                out.append(Finding(OK, "image", f"Image {IMAGE} is built."))
            else:
                out.append(Finding(WARN, "image", f"Image {IMAGE} is not built yet.",
                                   "Run `phone2vio setup` once (20-25 minutes)."))

    free_gb = shutil.disk_usage(workdir).free / 2**30
    out.append(Finding(OK if free_gb > 10 else WARN, "disk", f"{free_gb:.0f} GB free disk space.",
                       "A converted one-minute recording takes about 0.5 GB; the Docker build "
                       "needs about 6 GB."))

    if shutil.which("adb"):
        rc, text = _run(["adb", "devices"])
        devs = [ln for ln in text.splitlines()[1:] if ln.strip() and "daemon" not in ln]
        if any("unauthorized" in d for d in devs):
            out.append(Finding(WARN, "adb", "Android phone connected but not authorised.",
                               "Unlock the phone and accept the 'Allow USB debugging' prompt."))
        elif devs:
            out.append(Finding(OK, "adb", f"Android phone connected ({devs[0].split()[0]})."))
        else:
            out.append(Finding(INFO, "adb", "adb found, no Android phone connected "
                               "(only needed for `phone2vio pull`)."))
    else:
        out.append(Finding(INFO, "adb", "adb not found (only needed to pull recordings from "
                           "Android over USB)."))
    return out
