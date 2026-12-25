"""Fig. 4: top views of MH_04 and V2_03 against ground truth.

For each method the run with the median SE3 ATE is drawn, SE3-aligned as in the scores.
PhoneVIO final: out/main; PhoneVIO live: out/livefix/<seq>_<seed>.txt.live (strictly live);
ORB-SLAM3: bench/<seq>/cpp/run<k>.txt. DM-VIO is left out (it crashed when rerun for this figure).

    uv run python eval/report/fig_traj.py <out.pdf>
"""

from __future__ import annotations

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from _work import BROOT, OUT, SETS, WORK

from phonevio import bench
from phonevio.evaluate import near_reference, umeyama

PANELS = [("MH_04", "EuRoC MH_04 (test)"), ("V2_03", "EuRoC V2_03 (test, fast motion)")]


def aligned(seq, ref, path, body):
    t, p, _ = bench.load_poses(path, body, seq.R_imu_cam())
    if len(t) < 10:
        return None, np.inf
    m = near_reference(t, ref[:, 0]) & (t >= ref[0, 0]) & (t <= ref[-1, 0])
    g = np.stack([np.interp(t[m], ref[:, 0], ref[:, k]) for k in (1, 2, 3)], 1)
    _, R, tr = umeyama(p[m], g, False)
    q = p @ R.T + tr
    return q, 100 * np.sqrt(np.mean(np.sum((q[m] - g) ** 2, 1)))


def median_run(seq, ref, files, body=None):
    res = [aligned(seq, ref, f, body) for f in files]
    res = [r for r in res if r[0] is not None]
    if not res:
        return None, None, 0
    res.sort(key=lambda r: r[1])
    q, e = res[len(res) // 2]
    return q, e, len(res)


def main():
    seqs, _ = bench.load_sets(SETS, BROOT)
    plt.rcParams.update({"font.family": "serif", "font.size": 8})
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.7))
    handles = {}
    for ax, (q, title) in zip(axes, PANELS):
        seq = seqs[q]
        ref = np.loadtxt(seq.reference, ndmin=2)
        ref[:, 0] *= 1e-9 if ref[0, 0] > 1e6 else 1.0
        methods = [
            (
                "PhoneVIO live",
                sorted((OUT / "livefix").glob(f"{q}_[0-9].txt.live")),
                None,
                dict(ls=":", color="#E69F00", lw=1.1, zorder=2),
            ),
            (
                "ORB-SLAM3",
                sorted((WORK / "bench" / q / "cpp").glob("run[0-9].txt")),
                seq.t_imu_cam(),
                dict(ls="-", color="#1F6FD0", lw=1.0, zorder=4),
            ),
            (
                "PhoneVIO final",
                sorted((OUT / "main").glob(f"{q}_[0-9].txt")),
                None,
                dict(ls="-", color="#F26B21", lw=1.0, zorder=6),
            ),
        ]
        h = ax.plot(ref[:, 1], ref[:, 2], "-", color="black", lw=1.4, zorder=5)[0]
        handles["ground truth"] = h
        for name, files, body, style in methods:
            p, e, n = median_run(
                seq, ref, [f for f in files if f.exists() and f.stat().st_size], body
            )
            if p is None:
                print(f"{q} {name}: no runs")
                continue
            print(f"{q} {name}: median of {n} runs {e:.1f} cm")
            handles[name] = ax.plot(p[:, 0], p[:, 1], **style)[0]
        ax.set_title(title, fontsize=8, pad=3)
        ax.set_aspect("equal", adjustable="datalim")
        ax.set_xlabel("x [m]")
        ax.grid(True, color="0.88", lw=0.5)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0].set_ylabel("y [m]")
    order = [
        k for k in ("ground truth", "ORB-SLAM3", "PhoneVIO live", "PhoneVIO final") if k in handles
    ]
    fig.legend(
        [handles[k] for k in order],
        order,
        loc="center left",
        bbox_to_anchor=(0.84, 0.5),
        frameon=False,
        fontsize=7.5,
    )
    fig.subplots_adjust(left=0.07, right=0.83, wspace=0.25)
    fig.savefig(sys.argv[1], bbox_inches="tight")


if __name__ == "__main__":
    main()
