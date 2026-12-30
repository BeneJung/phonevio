"""Table 3: return to start on the TUM-VI corridors, against ground truth.

The corridors have motion capture only in the room where each walk starts and ends. Each run is
aligned to the ground truth on the START block only (4-DoF: yaw and translation, gravity from the
run's own orientations and the IMU, as `bench.trajectory_up`). Its error is measured at the END
block: the distance between the mean aligned position and the mean ground truth there, i.e. how far
from the true position the walker is on returning.

    uv run python eval/report/return_to_start.py

Runs: out/main (default, seeds 0-4), out/noloop and out/odo (ablations, seed 0).
Writes <work>/bench14/rts.json (copied to the report as data/b14_rts.json) and prints the table.
"""

from __future__ import annotations

import json

import numpy as np
from _work import BROOT, OUT, SCORES, SETS

from phonevio import bench
from phonevio.evaluate import align_4dof

LENGTH_M = {
    "corridor1": 305,
    "corridor2": 322,
    "corridor3": 300,
    "corridor4": 114,
    "corridor5": 270,
}
VARIANTS = {"final": "main", "final, no loop closing": "noloop", "odometry only": "odo"}


def _blocks(t: np.ndarray, gap_s: float = 1.0) -> list[np.ndarray]:
    """Indices of the ground-truth samples, split where the motion capture has a gap."""
    cut = np.flatnonzero(np.diff(t) > gap_s) + 1
    return np.split(np.arange(len(t)), cut)


def end_error(seq: bench.Sequence, ref: np.ndarray, path) -> dict | None:
    """End error of one run after aligning on the start block, or None if it cannot be scored."""
    if not path.is_file() or path.stat().st_size == 0:
        return None
    t, p, _ = bench.load_poses(path, None, seq.R_imu_cam())
    if len(t) < 10:
        return None
    up, _ = bench.trajectory_up(seq, path, False)
    if up is None:  # no gravity direction found: no 4-DoF alignment
        return None
    blocks = _blocks(ref[:, 0])
    parts = {}
    for name, idx in (("start", blocks[0]), ("end", blocks[-1])):
        rt = ref[idx, 0]
        ok = (rt >= t[0]) & (rt <= t[-1])
        if ok.sum() < 20:
            return None
        rt = rt[ok]
        est = np.stack([np.interp(rt, t, p[:, i]) for i in range(3)], 1)
        parts[name] = (est, ref[idx][ok][:, 1:4], rt)
    R, tt = align_4dof(parts["start"][0], parts["start"][1], up, seq.reference_up())
    e_end = (parts["end"][0] @ R.T + tt).mean(0) - parts["end"][1].mean(0)
    e_start = np.sqrt(np.mean(np.sum((parts["start"][0] @ R.T + tt - parts["start"][1]) ** 2, 1)))
    return {
        "end_cm": 100 * float(np.linalg.norm(e_end)),
        "start_rms_cm": 100 * float(e_start),
        "start_s": float(parts["start"][2][-1] - parts["start"][2][0]),
        "end_s": float(parts["end"][2][-1] - parts["end"][2][0]),
    }


def main() -> None:
    seqs, _ = bench.load_sets(SETS, BROOT)
    out = {}
    for q in LENGTH_M:
        seq = seqs[q]
        ref = np.loadtxt(seq.reference, ndmin=2)
        ref[:, 0] *= 1e-9 if ref[0, 0] > 1e6 else 1.0
        for label, variant in VARIANTS.items():
            runs = [end_error(seq, ref, f) for f in sorted((OUT / variant).glob(f"{q}_[0-9].txt"))]
            out.setdefault(q, {})[label] = {"runs": runs}
    SCORES.mkdir(parents=True, exist_ok=True)
    (SCORES / "rts.json").write_text(json.dumps(out, indent=1) + "\n")

    print(
        "end error after aligning on the start block: median cm (% of the walk), [runs ok / runs]"
    )
    print("| corridor | " + " | ".join(VARIANTS) + " |")
    for q, length in LENGTH_M.items():
        cells = []
        for label in VARIANTS:
            v = [r["end_cm"] for r in out[q][label]["runs"] if r]
            n = len(out[q][label]["runs"])
            cells.append(
                f"{np.median(v):.0f} ({np.median(v) / length:.2f} %) [{len(v)}/{n}]"
                if v
                else f"- [0/{n}]"
            )
        print(f"| {q} ({length} m) | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
