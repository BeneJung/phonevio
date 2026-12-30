"""Fig. 7: the time-offset test.

Left: SE3 ATE per run against the injected camera-IMU offset (log scale, runs as dots, median as
line, ORB-SLAM3 crashes as x at the top). Right: PhoneVIO's estimated minus injected offset.

    uv run python eval/report/fig_offset.py <offsets.json> <out.pdf>

Input from score_offsets.py (report: data/b14_offsets.json).
"""

from __future__ import annotations

import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main() -> None:
    d = json.load(open(sys.argv[1]))
    OURS, ORB = "#e4682e", "#3d85c6"
    plt.rcParams.update(
        {
            "font.size": 7,
            "font.family": "serif",
            "pdf.fonttype": 42,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )
    fig, (a, b) = plt.subplots(1, 2, figsize=(3.4, 1.8), gridspec_kw={"width_ratios": [1.35, 1]})
    off = np.array([e["offset_ms"] for e in d], float)
    rng = np.random.default_rng(0)
    for key, col, dx, lab in (
        ("ours_cm", OURS, -1.2, "PhoneVIO final"),
        ("orb_cm", ORB, 1.2, "ORB-SLAM3"),
    ):
        med = []
        for e in d:
            v = np.array(e[key], float)
            ok = np.isfinite(v)
            a.scatter(
                e["offset_ms"] + dx + rng.uniform(-0.5, 0.5, ok.sum()),
                v[ok],
                s=4,
                color=col,
                alpha=0.45,
                lw=0,
            )
            if (~ok).any():
                a.scatter([e["offset_ms"] + dx], [340], marker="x", s=14, color=col, lw=1)
                a.annotate(
                    f"{(~ok).sum()} crashed",
                    (e["offset_ms"] + dx, 340),
                    xytext=(4, -1),
                    textcoords="offset points",
                    fontsize=5.5,
                    color=col,
                    va="center",
                )
            med.append(np.median(v[ok]))
        a.plot(off + dx, med, "-o", color=col, ms=3, lw=1.2, label=lab)
    a.set_yscale("log")
    a.set_ylim(1.5, 500)
    a.set_yticks([2, 5, 10, 20, 50, 100])
    a.set_yticklabels(["2", "5", "10", "20", "50", "100"])
    a.set_xticks(off)
    a.set_xlabel("injected offset [ms]")
    a.set_ylabel("SE3 ATE [cm]")
    fig.legend(
        *a.get_legend_handles_labels(),
        fontsize=6,
        frameon=False,
        loc="upper center",
        ncol=2,
        bbox_to_anchor=(0.5, 1.0),
    )
    a.grid(axis="y", lw=0.3, alpha=0.5)
    for e in d:
        est = np.unique(
            np.round(e["estimated_ms"], 3)
        )  # one estimate per flight (same for its three runs)
        b.scatter(
            np.full(len(est), e["offset_ms"]) + rng.uniform(-1.2, 1.2, len(est)),
            est - e["offset_ms"],
            s=9,
            color=OURS,
            lw=0,
        )
    b.axhline(0, color="0.4", lw=0.6, ls=":")
    b.set_xticks(off)
    b.set_ylim(-3, 3)
    b.set_xlabel("injected offset [ms]")
    b.set_ylabel("estimated $-$ injected [ms]")
    b.grid(axis="y", lw=0.3, alpha=0.5)
    fig.tight_layout(pad=0.2, w_pad=0.8, rect=(0, 0, 1, 0.9))
    fig.savefig(sys.argv[2], dpi=400)
    errs = np.concatenate([np.unique(np.round(e["estimated_ms"], 3)) - e["offset_ms"] for e in d])
    print(
        "cases",
        len(errs),
        "max |err| %.2f ms, median %.2f ms" % (np.abs(errs).max(), np.median(np.abs(errs))),
    )


if __name__ == "__main__":
    main()
