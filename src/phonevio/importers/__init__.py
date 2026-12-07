from __future__ import annotations

from pathlib import Path

from ..recording import Recording
from .advio import load_advio, looks_like_advio
from .mars import load_mars, looks_like_mars
from .sai import load_sai, looks_like_sai
from .stray import load_stray, looks_like_stray
from .web import load_web, looks_like_web


class UnknownFormatError(Exception):
    pass


def load_recording(root: Path, preroll: bool = False) -> Recording:
    """Detect the recording app from the folder contents and load the session."""
    root = Path(root).expanduser()
    if not root.is_dir():
        raise UnknownFormatError(f"{root} is not a folder. Pass the session folder, not a file.")
    if looks_like_web(root):  # before MARS: the 2026 iOS format also has frames.csv + imu.csv
        return load_web(root)
    if looks_like_mars(root):
        return load_mars(root)
    if looks_like_stray(root):
        return load_stray(root, preroll=preroll)
    if looks_like_advio(root):
        return load_advio(root)
    if looks_like_sai(root):
        return load_sai(root)
    # A common mistake: passing the parent folder that holds several sessions.
    subs = [d for d in sorted(root.iterdir()) if d.is_dir()
            and is_session(d)]
    if subs:
        raise UnknownFormatError(
            f"{root} contains {len(subs)} session folder(s) but is not one itself. "
            f"Pass one of them, e.g. {subs[-1]}"
        )
    found = ", ".join(sorted(p.name for p in root.iterdir())[:12]) or "(empty)"
    raise UnknownFormatError(
        f"Did not recognise {root} as a recording.\n"
        "  MARS Logger needs: gyro_accel.csv, movie_metadata.csv, a video "
        "(+ frame_timestamps.txt on Android)\n"
        "  PhoneVIO / Stray Scanner needs: rgb.mp4, odometry.csv and imu.csv "
        "(ARKit poses optional)\n"
        "  Spectacular Rec needs: data.jsonl and data.mov (or data.mp4)\n"
        f"  Found: {found}"
    )


def is_session(root: Path) -> bool:
    return root.is_dir() and (looks_like_mars(root) or looks_like_stray(root)
                              or looks_like_advio(root) or looks_like_web(root)
                              or looks_like_sai(root))


def find_session(root: Path, depth: int = 3) -> Path | None:
    """The session folder at or below root (archives and AirDrop often add a wrapper folder)."""
    level = [Path(root)]
    for _ in range(depth + 1):
        nxt: list[Path] = []
        for d in level:
            if is_session(d):
                return d
            try:
                nxt += [c for c in sorted(d.iterdir())
                        if c.is_dir() and not c.name.startswith((".", "__MACOSX"))]
            except OSError:
                pass
        level = nxt
    return None


__all__ = ["UnknownFormatError", "find_session", "is_session", "load_recording"]
