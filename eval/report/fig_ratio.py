"""Fig. 6: each sequence's SE3 ATE relative to ORB-SLAM3 run by us (its median = 1), log scale.

Dots: PhoneVIO final's median; whiskers: min-max over the five runs; grey bar: the spread of
ORB-SLAM3's own runs. Points beyond the axis sit on its edge as triangles.

    uv run python eval/report/fig_ratio.py <scores_main.json> <scores_hilti.json> <out.pdf> \
        <bench14/main.json>

ORB-SLAM3 from the report's data/scores_main.json and data/scores_hilti.json; PhoneVIO from
score_final.py (report: data/b14_main.json).
"""

from __future__ import annotations

import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

C = {"cpp": "#257de0", "pass": "#f47230", "dmvio": "#00b894"}
GROUPS = [
    (
        "EuRoC test",
        ["MH_02", "MH_03", "MH_04", "MH_05", "V1_02", "V1_03", "V2_01", "V2_02", "V2_03"],
    ),
    ("TUM-VI corridors", [f"corridor{i}" for i in range(1, 6)]),
    (
        "Development",
        ["MH_01", "V1_01"] + [f"room{i}" for i in range(1, 7)] + ["hilti-exp14", "hilti-uzh2"],
    ),
]
LABEL = {"hilti-exp14": "Hilti exp14", "hilti-uzh2": "Hilti UZH 2"}
LO, HI = 0.1, 50.0


def ok(r):
    v = r.get("se3")
    return v is not None and v == v


def main() -> None:
    main_scores, hilti, out, ours = sys.argv[1:5]
    sc = json.load(open(main_scores))
    sc.update(json.load(open(hilti)))
    for q, v in json.load(open(ours)).items():  # PhoneVIO's runs: build 14 (score_final.py)
        if q in sc:
            sc[q]["pass"] = v
    plt.rcParams.update(
        {
            "font.size": 7,
            "font.family": "serif",
            "axes.edgecolor": "#666666",
            "xtick.color": "#666666",
            "ytick.color": "#191919",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "pdf.fonttype": 42,
        }
    )

    fig, ax = plt.subplots(figsize=(3.4, 3.6))
    y, ticks, labels, seps = 0, [], [], []
    for gname, qs in GROUPS:
        ax.text(LO * 1.08, y, gname, fontsize=6.5, style="italic", color="#666666", va="center")
        y += 1.0
        for q in qs:
            cpp = [r["se3"] for r in sc[q]["cpp"]["runs"] if ok(r)]
            base = np.median(cpp)
            lo, hi = min(cpp) / base, max(cpp) / base
            ax.plot(
                [max(lo, LO), min(hi, HI)],
                [y, y],
                color="#d0d0d0",
                lw=3.0,
                solid_capstyle="butt",
                zorder=1,
            )
            for k, (m, dy) in enumerate((("pass", 0.0),)):
                v = [r["se3"] for r in sc[q][m]["runs"] if ok(r)]
                if not v:
                    continue
                med, a, b = np.median(v) / base, min(v) / base, max(v) / base
                ax.plot([max(a, LO), min(b, HI)], [y + dy, y + dy], color=C[m], lw=0.8, zorder=2)
                if med >= HI:
                    ax.plot(HI, y + dy, marker=">", color=C[m], ms=4, zorder=3, clip_on=False)
                else:
                    ax.plot(
                        med,
                        y + dy,
                        marker="o" if m == "pass" else "^",
                        color=C[m],
                        ms=3.2,
                        zorder=3,
                        markeredgecolor="white",
                        markeredgewidth=0.4,
                    )
            ticks.append(y)
            labels.append(LABEL.get(q, q))
            y += 1
        seps.append(y - 0.4)
        y += 0.3
    for s in seps[:-1]:
        ax.axhline(s, color="#e6e6e6", lw=0.6, zorder=0)
    ax.axvline(1, color=C["cpp"], lw=1.0, zorder=1)
    ax.axvspan(LO, 1, color="#f4f4f4", zorder=0, lw=0)
    ax.set_xscale("log")
    ax.set_xlim(LO, HI)
    ax.set_ylim(y - 0.5, -0.4)
    ax.set_xticks([0.1, 0.2, 0.5, 1, 2, 5, 10, 50])
    ax.set_xticklabels(["0.1", "0.2", "0.5", "1", "2", "5", "10", "50"])
    ax.set_yticks(ticks)
    ax.set_yticklabels(labels)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("SE3 ATE relative to ORB-SLAM3 (run by us)")
    ax.text(
        0.316,
        1.0,
        "better than ORB-SLAM3",
        fontsize=6.5,
        color="#666666",
        ha="center",
        va="bottom",
        transform=ax.get_xaxis_transform(),
    )
    ax.text(
        5,
        1.0,
        "worse",
        fontsize=6.5,
        color="#666666",
        ha="center",
        va="bottom",
        transform=ax.get_xaxis_transform(),
    )
    h = [
        plt.Line2D(
            [],
            [],
            color=C["pass"],
            marker="o",
            lw=0.8,
            ms=3.6,
            label="PhoneVIO final: median, range of runs",
        ),
        plt.Line2D([], [], color="#d0d0d0", lw=3.0, label="ORB-SLAM3: range of its own runs"),
    ]
    ax.legend(
        handles=h,
        fontsize=6.5,
        frameon=False,
        loc="upper center",
        bbox_to_anchor=(0.4, -0.13),
        ncol=1,
        handlelength=1.6,
        columnspacing=1.0,
    )
    fig.tight_layout()
    fig.savefig(out)
    print(out)


if __name__ == "__main__":
    main()
