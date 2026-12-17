"""What the recording app logged next to a recording: the hints it showed (guidance.csv)
and the state of camera and app once per second (camera.csv). Both are optional."""

from __future__ import annotations

import csv
from pathlib import Path

_CAUSE = {"turn": "turned too fast", "plain": "too few details in view",
          "spot": "turned on the spot"}


def _rows(path: Path) -> list[dict[str, str]]:
    with open(path, newline="") as fh:
        return [{k.strip(): (v or "").strip() for k, v in row.items() if k}
                for row in csv.DictReader(fh)]


def hint_summary(root: Path) -> list[str]:
    """Lines for the result: when the app warned or reported a loss, and why."""
    path = Path(root) / "guidance.csv"
    if not path.is_file():
        return []
    rows = _rows(path)
    if not rows:
        return []
    t0 = float(rows[0]["timestamp"])
    events, last = [], "0"
    for r in rows:
        level = r["level"]
        if level != last and level in ("1", "2"):
            cause = _CAUSE.get(r["code"].split("_")[-1], r["code"])
            events.append((float(r["timestamp"]) - t0, level, cause))
        last = level
    warn = [e for e in events if e[1] == "1"]
    lost = [e for e in events if e[1] == "2"]
    held = {r.get("orientation", "") for r in rows} - {""}
    lines = [f"app hints while recording: {len(warn)} warning(s), {len(lost)} loss(es)"
             + (f", held in {' and '.join(sorted(held))}" if held else "")]
    for t, level, cause in events:
        lines.append(f"  {'loss   ' if level == '2' else 'warning'} at {t:5.1f} s: {cause}")
    return lines


def camera_summary(root: Path) -> list[str]:
    """Lines for the result: was the focus held, did frames go missing, did memory grow."""
    path = Path(root) / "camera.csv"
    if not path.is_file():
        return []
    rows = [r for r in _rows(path) if r.get("memory_mb")]
    if not rows:
        return []
    out = []
    lens = [float(r["lens_position"]) for r in rows[1:] if r.get("lens_position")]
    if lens:
        locked = all(r.get("focus_locked") == "1" for r in rows[2:]) and len(rows) > 2
        moved = max(lens) - min(lens)
        out.append(f"focus {'held' if locked else 'automatic'}: lens position "
                   f"{min(lens):.3f} to {max(lens):.3f}" + (" (moved)" if moved > 0.01 else ""))
    dropped = int(rows[-1].get("dropped_frames") or 0)
    mem = [float(r["memory_mb"]) for r in rows]
    out.append(f"{dropped} frame(s) left out by the app, memory {mem[0]:.0f} -> {mem[-1]:.0f} MB "
               f"(highest {max(mem):.0f})")
    return out
