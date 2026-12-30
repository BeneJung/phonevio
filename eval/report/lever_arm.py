"""Sec. 4.5: the estimated lever arm and camera delay against the datasets' calibration.

    uv run python eval/report/lever_arm.py

Reads the app's logs of the 110 default runs on EuRoC and TUM-VI (out/main/<seq>_<seed>.txt.log) and
the calibrated lever arm (recording/lever_arm.txt, written by make_recording.py). The error is the
distance between the two lever arms; the datasets' clocks are synchronised, so the true delay is 0.
(What the lever arm changes in accuracy: score_final.py calib.)
"""

from __future__ import annotations

import re

import numpy as np
from _work import BROOT, OUT
from sequences import EUROC, FOLDER, REPORT


def main() -> None:
    groups = {"EuRoC": list(EUROC), "TUM-VI": [q for q in REPORT if q not in EUROC]}
    for name, seqs in groups.items():
        errors, delays = [], []
        for q in seqs:
            text = (BROOT / FOLDER[q] / "recording" / "lever_arm.txt").read_text()
            true = np.array([float(v) for v in re.findall(r"lever[XYZ]=(\S+)", text)])
            for log in sorted((OUT / "main").glob(f"{q}_[0-9].txt.log")):
                text = log.read_text()
                m = re.search(r"lever arm estimated: (\S+) (\S+) (\S+) m", text)
                errors.append(100 * np.linalg.norm(np.array(m.groups(), float) - true))
                delays.append(float(re.search(r"camera delay (\S+) ms", text).group(1)))
        print(
            f"{name}: {len(errors)} runs, lever arm off by {np.median(errors):.1f} cm (median), "
            f"{max(errors):.1f} cm (max); delay {min(delays):.1f} to {max(delays):.1f} ms"
        )


if __name__ == "__main__":
    main()
