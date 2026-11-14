"""Trajectory statistics, alignment against a reference, and a plot."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def load_trajectory(path: Path, time_unit: str = "s") -> tuple[np.ndarray, np.ndarray]:
    """TUM-like file -> (t [s], xyz). ORB-SLAM3 writes nanoseconds: pass time_unit="ns"."""
    data = np.loadtxt(path, ndmin=2)
    t = data[:, 0] * (1e-9 if time_unit == "ns" else 1.0)
    return t, data[:, 1:4]


def umeyama(src: np.ndarray, dst: np.ndarray, with_scale: bool):
    """Least-squares similarity transform dst ~ s R src + t."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    U, D, Vt = np.linalg.svd(xd.T @ xs / len(src))
    S = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        S[2, 2] = -1
    R = U @ S @ Vt
    s = float(np.trace(np.diag(D) @ S) / xs.var(0).sum()) if with_scale else 1.0
    return s, R, mu_d - s * R @ mu_s


def evaluate(traj_path: Path, out_dir: Path, reference: Path | None = None,
             title: str = "", time_unit: str = "ns") -> dict:
    out_dir = Path(out_dir)
    t, p = load_trajectory(traj_path, time_unit)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    summary: dict = {
        "poses": len(t), "duration_s": float(t[-1] - t[0]),
        "path_length": float(seg.sum()), "start_end_distance": float(np.linalg.norm(p[-1] - p[0])),
        "largest_jump": float(seg.max()) if len(seg) else 0.0,
    }
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    ref_aligned = None
    if reference is not None and Path(reference).is_file():
        tr, pr = load_trajectory(reference)
        inside = (t >= tr[0]) & (t <= tr[-1])
        if inside.sum() >= 10:
            pr_i = np.stack([np.interp(t[inside], tr, pr[:, k]) for k in range(3)], axis=1)
            est = p[inside]
            for name, with_scale in (("sim3", True), ("se3", False)):
                s, R, tt = umeyama(est, pr_i, with_scale)
                err = np.linalg.norm(est @ (s * R).T + tt - pr_i, axis=1)
                summary[f"ate_rmse_{name}"] = float(np.sqrt(np.mean(err**2)))
                if with_scale:
                    summary["scale_est_to_ref"] = s
                    p_al = p @ (s * R).T + tt
            summary["reference_path_length"] = float(
                np.linalg.norm(np.diff(pr_i, axis=0), axis=1).sum())
            ref_aligned, p = pr_i, p_al
    # Plot in the two axes with the largest extent.
    ax_order = np.argsort(-np.ptp(p, axis=0))
    a, b, c = ax_order
    lab = "xyz"
    if ref_aligned is not None:
        axes[0].plot(ref_aligned[:, a], ref_aligned[:, b], color="0.6", lw=2,
                     label="phone tracker (reference)")
    axes[0].plot(p[:, a], p[:, b], color="tab:blue", lw=1.3, label="estimate")
    axes[0].plot(*p[0, [a, b]], "go", label="start")
    axes[0].plot(*p[-1, [a, b]], "rs", label="end")
    axes[0].set_xlabel(f"{lab[a]} [m]"); axes[0].set_ylabel(f"{lab[b]} [m]")
    axes[0].axis("equal"); axes[0].grid(alpha=0.3); axes[0].legend(fontsize=8)
    axes[1].plot(t - t[0], p[:, c], color="tab:blue", lw=1.2)
    axes[1].set_xlabel("time [s]"); axes[1].set_ylabel(f"{lab[c]} [m]"); axes[1].grid(alpha=0.3)
    sub = f"path {summary['path_length']:.1f} m, start-end {summary['start_end_distance']:.2f} m"
    if "ate_rmse_se3" in summary:
        sub += (f", ATE {summary['ate_rmse_se3']:.3f} m (SE3) / {summary['ate_rmse_sim3']:.3f} m "
                f"(Sim3), scale {summary['scale_est_to_ref']:.3f}")
    fig.suptitle(f"{title}\n{sub}" if title else sub, fontsize=10)
    fig.tight_layout()
    fig.savefig(out_dir / "trajectory.png", dpi=130)
    plt.close(fig)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary
