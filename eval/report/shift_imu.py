"""Time-offset test (Sec. 4.5, Fig. 7): copies of four EuRoC flights with a shifted IMU clock.

    uv run python eval/report/shift_imu.py

For each flight and d in -30, -10, 10, 30 ms, <work>/broot/off-<seq>_off<m|p><dd>/ is the prepared
sequence with every IMU timestamp d ms later (as if the IMU were stamped late); images and ground
truth stay as they are. recording/ is what the app reads (run_final.sh, variant off),
euroc/ what ORB-SLAM3 reads (run_orbslam3.py shifted).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from _work import BROOT
from sequences import FOLDER, OFFSET_SEQS, OFFSET_TAG


def link_others(src: Path, dst: Path, skip: str) -> None:
    """Links everything in `src` except `skip` into the new folder `dst`."""
    dst.mkdir(parents=True)
    for p in src.iterdir():
        if p.name != skip:
            (dst / p.name).symlink_to(p.resolve())


def shift_app_imu(src: Path, dst: Path, ms: int) -> None:
    """imu.csv of an app recording: time in s."""
    head, *rows = src.read_text().splitlines()
    split = (r.split(",", 1) for r in rows)
    dst.write_text("\n".join([head, *(f"{float(t) + ms / 1000:.9f},{r}" for t, r in split)]) + "\n")


def shift_euroc_imu(src: Path, dst: Path, ms: int) -> None:
    """imu0/data.csv of a EuRoC export: time in ns."""
    head, *rows = src.read_text().splitlines()
    split = (r.split(",", 1) for r in rows)
    dst.write_text("\n".join([head, *(f"{int(t) + ms * 1_000_000},{r}" for t, r in split)]) + "\n")


def main() -> None:
    for q in OFFSET_SEQS:
        src = BROOT / FOLDER[q]
        for ms, tag in OFFSET_TAG.items():
            dst = BROOT / f"off-{q}_{tag}"
            if not (dst / "recording").exists():
                link_others(src / "recording", dst / "recording", "imu.csv")
                shift_app_imu(src / "recording" / "imu.csv", dst / "recording" / "imu.csv", ms)
            if not (dst / "euroc").exists():
                # a copy, not links: Docker sees only the export and the images its links point to
                shutil.copytree(src / "euroc", dst / "euroc", symlinks=True)
                imu = Path("euroc") / "mav0" / "imu0" / "data.csv"
                shift_euroc_imu(src / imu, dst / imu, ms)
                shutil.copy(src / "orbslam3.yaml", dst)
            print(dst.name)


if __name__ == "__main__":
    main()
