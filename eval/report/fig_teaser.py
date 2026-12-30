"""Fig. 1: top views of two walks recorded and computed on the phone.

Map points in their own colour, final path, live path dotted, start (o) and end (x).

    uv run python eval/report/fig_teaser.py <dir with unpacked walks> <out.pdf> \
        <walk id>=<title> <walk id>=<title>

The report: walks 4 (8be5f9f6f0) and 11 (5b80f42c8d), see README.md.
"""

from __future__ import annotations

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.spatial.transform import Rotation as Rot


def main() -> None:
    W, out = sys.argv[1:3]
    WALKS = [tuple(a.split("=", 1)) for a in sys.argv[3:5]]
    plt.rcParams.update({"font.size": 7, "font.family": "serif", "pdf.fonttype": 42})
    fig, axes = plt.subplots(1, 2, figsize=(3.4, 1.9))
    for ax, (d, title) in zip(axes, WALKS):
        lines = open(f"{W}/{d}/result/map.ply").read().split("end_header\n")[1].split("\n")
        m = np.array([ln.split() for ln in lines if ln.strip()], float)
        F = np.loadtxt(f"{W}/{d}/result/trajectory_tum.txt")[:, 1:4]
        # The live path is stored in its own frame. Start it where the final path starts, as the user sees
        # both: the rigid transform that maps the live path's first pose onto the final path's pose at that time.
        Lr = np.loadtxt(f"{W}/{d}/phone_vio/live_trajectory.txt")
        Fw = np.loadtxt(f"{W}/{d}/result/trajectory_tum.txt")
        k = np.argmin(np.abs(Fw[:, 0] - Lr[0, 0] / 1e9))
        Rf, Rl = Rot.from_quat(Fw[k, 4:8]).as_matrix(), Rot.from_quat(Lr[0, 4:8]).as_matrix()
        Rw = Rf @ Rl.T
        L = (Lr[:, 1:4] - Lr[0, 1:4]) @ Rw.T + Fw[k, 1:4]
        print(
            d,
            "dt %.3f s" % (Fw[k, 0] - Lr[0, 0] / 1e9),
            "live extent",
            np.round(L.max(0) - L.min(0), 1),
            "end gap live-final %.2f m" % np.linalg.norm(L[-1] - F[-1]),
        )
        keep = np.abs(m[:, 2] - np.median(F[:, 2])) < 2.5  # floor to ceiling around the walk
        ax.scatter(m[keep, 0], m[keep, 1], s=0.15, c=m[keep, 3:6] / 255, lw=0, rasterized=True)
        ax.plot(L[:, 0], L[:, 1], color="#f2a600", lw=0.8, ls=":", label="live path")
        ax.plot(F[:, 0], F[:, 1], color="#f47230", lw=1.1, label="final path")
        ax.plot(*F[0, :2], "o", color="#191919", ms=3.5, mfc="white", mew=0.9)
        ax.plot(*F[-1, :2], "x", color="#191919", ms=3.5, mew=0.9)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)
        lo = np.minimum(F[:, :2].min(0), L[:, :2].min(0)) - 1
        hi = np.maximum(F[:, :2].max(0), L[:, :2].max(0)) + 1
        ax.set_xlim(lo[0], hi[0])
        ax.set_ylim(lo[1], hi[1])
        x0 = lo[0] + 0.3
        y0 = lo[1] + 0.3
        ax.plot([x0, x0 + 2], [y0, y0], color="#191919", lw=1)
        ax.text(x0 + 1, y0 + 0.25, "2 m", ha="center", fontsize=6)
        ax.set_title(title, fontsize=7, pad=2)
    axes[0].legend(
        fontsize=6,
        frameon=False,
        loc="upper left",
        bbox_to_anchor=(0, -0.02),
        ncol=2,
        handlelength=1.5,
    )
    fig.tight_layout(pad=0.2, w_pad=0.4)
    fig.savefig(out, dpi=400)
    print(out)


if __name__ == "__main__":
    main()
