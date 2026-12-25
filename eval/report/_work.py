"""Folders shared by the report scripts.

Everything large (datasets, runs, scores) lives outside the repository in one work folder, by default
`~/vamr-eval`; set `PHONEVIO_WORK` to use another one. Layout:

    broot/<folder>/       one prepared sequence (euroc/ export, recording/ in the app's format)
    out/<variant>/        runs of the app's code: <seq>_<seed>.txt (+ .log)
    bench/<seq>/<method>/ ORB-SLAM3 (cpp) and DM-VIO runs
    bench14/              scores written by the scripts here
"""

from __future__ import annotations

import os
from pathlib import Path

WORK = Path(os.environ.get("PHONEVIO_WORK", "~/vamr-eval")).expanduser()
BROOT = WORK / "broot"
OUT = WORK / "out"
SCORES = WORK / "bench14"
SETS = Path(__file__).with_name("sets_report.yaml")
