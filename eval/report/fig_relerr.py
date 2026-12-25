"""Fig. 5: relative error per sub-trajectory length on the nine EuRoC test flights.

    uv run python eval/report/fig_relerr.py <scores_main.json> <bench14/main.json> \
        <bench14/livefix.json> <out.pdf>

Final path: score_final.py; live: score_live.py (strictly live path); ORB-SLAM3 and DM-VIO: the
report's data/scores_main.json.
"""

from __future__ import annotations

import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sequences import TEST

FRAC = [10, 20, 30, 40, 50]


def curves(runs_of):
    rows = []
    for q in TEST:
        for r in runs_of(q):
            d = r.get("rpe_by_length") or {}
            if len(d) >= 5:
                rows.append([v for _, v in sorted(d.items(), key=lambda kv: float(kv[0]))][:5])
    return np.array(rows)


def main():
    old = json.load(open(sys.argv[1]))
    new = json.load(open(sys.argv[2]))
    live = json.load(open(sys.argv[3]))["live"]
    series = [
        ("PhoneVIO live", lambda q: live[q]["live"]["runs"], "#E69F00", "D", ":"),
        ("DM-VIO", lambda q: old[q]["dmvio"]["runs"], "#009E73", "^", "--"),
        ("ORB-SLAM3", lambda q: old[q]["cpp"]["runs"], "#1F6FD0", "s", "-"),
        ("PhoneVIO final", lambda q: new[q]["runs"], "#F26B21", "o", "-"),
    ]
    plt.rcParams.update({"font.family": "serif", "font.size": 9})
    fig, ax = plt.subplots(figsize=(3.4, 2.6))
    ax.axhspan(0.1, 2.0, color="0.93", zorder=0)
    ax.text(11, 1.55, "0.1–2 % (lecture)", fontsize=7.5, color="0.4")
    for name, get, col, mk, ls in series:
        c = curves(get)
        q1, med, q3 = np.percentile(c, [25, 50, 75], axis=0)
        ax.fill_between(FRAC, q1, q3, color=col, alpha=0.15, lw=0)
        ax.plot(FRAC, med, ls=ls, marker=mk, color=col, lw=1.6, ms=5, label=f"{name} (n={len(c)})")
        print(f"{name:14s} n={len(c)} median", np.round(med, 2))
    ax.set_yscale("log")
    ax.set_ylim(0.08, 9)
    ax.set_xticks(FRAC)
    ax.set_xlabel("sub-trajectory length [% of the path]")
    ax.set_ylabel("relative error [% of length]")
    ax.grid(True, which="major", color="0.85", lw=0.5)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=False, fontsize=7.5)
    fig.savefig(sys.argv[4], bbox_inches="tight")


if __name__ == "__main__":
    main()
