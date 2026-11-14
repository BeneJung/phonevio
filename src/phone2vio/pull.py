"""Copy MARS Logger sessions from an Android phone over USB (adb)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

# Newer app versions export to Documents; old ones write to the app's external data folder.
PHONE_DIRS = ["/sdcard/Documents/MarsLogger",
              "/sdcard/Android/data/edu.osu.pcv.marslogger/files/data"]


class PullError(Exception):
    pass


def _adb(*args: str, timeout: int = 600) -> str:
    if not shutil.which("adb"):
        raise PullError("adb not found. macOS: brew install android-platform-tools; "
                        "Ubuntu: sudo apt install adb")
    r = subprocess.run(["adb", *args], capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip()
        if "no devices" in msg:
            msg = ("No phone found. Connect it by USB, enable Developer options > USB "
                   "debugging, and accept the prompt on the phone.")
        elif "unauthorized" in msg:
            msg = "Phone not authorised: unlock it and accept 'Allow USB debugging'."
        raise PullError(msg)
    return r.stdout


def list_sessions() -> list[str]:
    found: list[str] = []
    for d in PHONE_DIRS:
        try:
            out = _adb("shell", f"ls -d {d}/*/ 2>/dev/null")
        except PullError as e:
            if "No phone" in str(e) or "authorised" in str(e) or "adb not found" in str(e):
                raise
            continue
        found += [ln.strip().rstrip("/") for ln in out.splitlines() if ln.strip()]
    return sorted(found, key=lambda p: p.rsplit("/", 1)[-1])


def pull_session(remote: str, dest_root: Path) -> Path:
    dest_root.mkdir(parents=True, exist_ok=True)
    _adb("pull", remote, str(dest_root))
    return dest_root / remote.rsplit("/", 1)[-1]
