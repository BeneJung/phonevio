"""Runs of the app's final stage for the report, in priority order (read by run_final.sh).

Prints one job per line: variant, folder, sequence, seed, extra options.
  main    every sequence incl. Hilti, seeds 0-4 (Table 2, Figs. 4-6)
  odo / noloop / nofit   ablation, seed 0 (Sec. 4.3, Table 3 "no LC" and "odom.")
  calib   the calibrated lever arm instead of the estimated one, seed 0 (Sec. 4.5)
  off     IMU clock shifted on four test flights, seeds 0-2 (Fig. 7); offset 0 = the main runs
"""

from __future__ import annotations

from sequences import FOLDER, HILTI, OFFSET_SEQS, OFFSET_TAG, REPORT

FOLDER = dict(FOLDER)
JOBS: list[tuple[str, str, int, str]] = []
for seed in range(5):
    for q in REPORT + HILTI:
        JOBS.append(("main", q, seed, ""))
for variant, options in (
    ("odo", "loop=0 wholeFit=0"),
    ("noloop", "loop=0"),
    ("nofit", "wholeFit=0"),
    ("calib", "LEVER"),
):
    for q in REPORT:
        JOBS.append((variant, q, 0, options))
for q in OFFSET_SEQS:
    for tag in OFFSET_TAG.values():
        name = f"{q}_{tag}"
        FOLDER[name] = f"off-{name}"
        for seed in range(3):
            JOBS.append(("off", name, seed, ""))

if __name__ == "__main__":
    for variant, q, seed, options in JOBS:
        print(variant, FOLDER[q], q, seed, options)
