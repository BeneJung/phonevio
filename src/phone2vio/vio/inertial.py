"""Metric scale, gravity and gap bridging for the visual odometry, from the accelerometer.

First principles. The accelerometer measures specific force f in the phone frame; with the
orientation R (known from the odometry) the acceleration in the world frame is

    p'' = R (f - b) + g,          b: accelerometer bias, g: gravity vector.

Integrate twice: W(t) = double integral of R f, B(t) = double integral of R. Then

    q(t) = s p_vo(t) - W(t) + B(t) b - 1/2 g t^2

is a straight line in t inside one map segment (s: metres per odometry unit). The second
difference of q over three frames is therefore zero, which is linear in s, g and b, needs no
velocities, and integrates the IMU instead of differentiating the visual trajectory twice
(the closed-form idea of Martinelli, VAMR L13).

Neither s nor g is constant in practice. Monocular odometry drifts in scale (measured here:
40 % in 10 s of turning), and its orientation drifts by degrees, which tilts gravity. Both
are therefore piecewise linear in time (a value every few seconds), which keeps the problem
linear: the metric step between two frames is s(t) times the odometry step. Bias is shared.
A new map segment starts with an unknown scale; the velocity must be continuous across the
gap, which ties its scale to the segment before.

Where the odometry had no map (fast turns, rotation on the spot), the position is carried
by the same equation from the last located frame ("dead reckoning"). The velocity at the far
end is known again once the next segment has a scale, and the mismatch there is taken out
as a constant acceleration error over the gap.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from .frontend import GyroRotation, Sequence
from .vo import VOResult

G = 9.81


@dataclass
class InertialConfig:
    spans_s: tuple[float, ...] = (0.5, 1.0)  # half-width of the three-frame stencils
    scale_node_s: float = 3.0  # spacing of the scale values within a segment
    scale_step_sigma: float = 0.15  # allowed relative change between two scale values
    gravity_node_s: float = 4.0  # 1 degree of tilt puts 0.17 m/s^2 into the horizontal
    gravity_step_sigma: float = 1.0  # m/s^2 between two gravity values
    bias_sigma: float = 0.15  # m/s^2, prior on the accelerometer bias
    velocity_span_s: float = 0.4  # for the velocity at a segment end
    stencil_sigma: float = 0.01  # m
    velocity_sigma: float = 0.03  # m/s, plus gap_accel_sigma times the gap length
    gap_accel_sigma: float = 0.15  # m/s^2


@dataclass
class InertialResult:
    p: np.ndarray  # (N, 3) metric positions, odometry world frame
    source: np.ndarray  # (N,) 0 none, 1 vision, 2 accelerometer only
    scale: np.ndarray  # (N,) metres per odometry unit at each frame (nan outside segments)
    gravity: np.ndarray  # (N, 3) per frame, odometry world frame, |g| = 9.81
    tilt_drift_deg: float  # largest angle between two of the gravity estimates
    gravity_free_norm: float  # |g| from a fit without the 9.81 constraint
    accel_bias: np.ndarray
    residual_rms: float  # m, per stencil
    stencils: np.ndarray  # (S,) per segment
    log: list[str] = field(default_factory=list)


class _Imu:
    """World-frame integrals of the accelerometer along the odometry's orientation."""

    def __init__(self, seq: Sequence, vo: VOResult):
        t, gyro = seq.imu_t, GyroRotation(seq.imu_t, seq.gyro_cam)
        keep = np.r_[True, np.diff(t) > 0]
        self.t = t[keep]
        f = seq.accel_cam[keep]
        # Orientation at each IMU sample: nearest frame's, turned on by the gyro.
        k = np.clip(np.searchsorted(vo.t, self.t), 1, len(vo.t) - 1)
        k = np.where(np.abs(vo.t[k - 1] - self.t) < np.abs(vo.t[k] - self.t), k - 1, k)
        Rk = Rotation.concatenate(vo.R)[k]
        R = Rk * (gyro.at(vo.t[k]).inv() * gyro.at(self.t))
        a = R.apply(f)
        self.V = cumulative_trapezoid(a, self.t, axis=0, initial=0)
        self.W = cumulative_trapezoid(self.V, self.t, axis=0, initial=0)
        self.VB = cumulative_trapezoid(R.as_matrix(), self.t, axis=0, initial=0)
        self.B = cumulative_trapezoid(self.VB, self.t, axis=0, initial=0)

    def at(self, name: str, tq) -> np.ndarray:
        arr = getattr(self, name)
        tq = np.atleast_1d(tq)
        flat = arr.reshape(len(arr), -1)
        out = np.stack([np.interp(tq, self.t, flat[:, c]) for c in range(flat.shape[1])], 1)
        return out.reshape((len(tq),) + arr.shape[1:])


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Index ranges [a, b) where mask is True."""
    d = np.diff(np.r_[0, mask.astype(int), 0])
    return list(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))


def _stencils(vo: VOResult, cfg: InertialConfig):
    """Frame triples (i0, i1, i2, segment) inside uninterrupted located stretches."""
    out = []
    fps = 1.0 / np.median(np.diff(vo.t))
    for seg in range(int(vo.segment.max()) + 1):
        for a, b in _runs(vo.posed & (vo.segment == seg)):
            for span in cfg.spans_s:
                n = max(2, int(round(span * fps)))
                step = max(1, n // 3)
                out += [(i - n, i, i + n, seg) for i in range(a + n, b - n, step)]
    return np.array(out, int).reshape(-1, 4)


class _Nodes:
    """Piecewise-linear function of time on several disjoint intervals (one per group)."""

    def __init__(self, spans: list[tuple[float, float]], spacing: float):
        self.t, self.off = [], [0]
        for a, b in spans:
            m = max(1, int(np.ceil((b - a) / spacing))) + 1
            self.t.append(np.linspace(a, max(b, a + 1e-6), m))
            self.off.append(self.off[-1] + m)
        self.n = self.off[-1]

    def weights(self, group, tq):
        """Indices (n, 2) and weights (n, 2) of the two values around each time."""
        group = np.broadcast_to(np.asarray(group), np.shape(tq))
        idx = np.zeros((len(tq), 2), int)
        w = np.zeros((len(tq), 2))
        for g in np.unique(group):
            m = group == g
            tn = self.t[g]
            j = np.clip(np.searchsorted(tn, tq[m], side="right") - 1, 0, len(tn) - 2)
            al = np.clip((tq[m] - tn[j]) / (tn[j + 1] - tn[j]), 0.0, 1.0)
            idx[m] = self.off[g] + np.stack([j, j + 1], 1)
            w[m] = np.stack([1 - al, al], 1)
        return idx, w

    def steps(self) -> np.ndarray:
        """Pairs of neighbouring values within a group."""
        return np.array([(self.off[g] + j, self.off[g] + j + 1)
                         for g in range(len(self.t)) for j in range(len(self.t[g]) - 1)], int)


def align(seq: Sequence, vo: VOResult, cfg: InertialConfig | None = None) -> InertialResult:
    cfg = cfg or InertialConfig()
    imu = _Imu(seq, vo)
    S = int(vo.segment.max()) + 1
    N = len(vo.t)
    log: list[str] = []
    fps = 1.0 / np.median(np.diff(vo.t))
    runs = sorted((a, b, s) for s in range(S) for a, b in _runs(vo.posed & (vo.segment == s)))
    seg_span = []
    for s in range(S):
        k = np.flatnonzero(vo.posed & (vo.segment == s))
        seg_span.append((vo.t[k[0]], vo.t[k[-1]]))
    sc = _Nodes(seg_span, cfg.scale_node_s)
    gr = _Nodes([(vo.t[0], vo.t[-1])], cfg.gravity_node_s)
    ns, ng = sc.n, 3 * gr.n
    Vt, Wt = imu.at("V", vo.t), imu.at("W", vo.t)
    VBt, Bt = imu.at("VB", vo.t), imu.at("B", vo.t)

    rows_A, rows_y = [], []

    def add(seg_terms, g_terms, B_term, y, weight):
        """One 3-vector equation: sum(c * s[idx] * vec) + sum(c * g[idx]) + B b = y."""
        A = np.zeros((3, ns + ng + 3))
        for idx, c, vec in seg_terms:
            A[:, idx] += c * vec
        for idx, c in g_terms:
            A[np.arange(3), ns + 3 * idx + np.arange(3)] += c
        A[:, ns + ng:] = B_term
        rows_A.append(A * weight)
        rows_y.append(y * weight)

    def scale_terms(seg, i, j, factor):
        """factor * s(mid time) * (p_j - p_i) as terms on the two scale values."""
        idx, w = sc.weights(seg, np.array([0.5 * (vo.t[i] + vo.t[j])]))
        step = vo.p[j] - vo.p[i]
        return [(idx[0, 0], factor * w[0, 0], step), (idx[0, 1], factor * w[0, 1], step)]

    def gravity_terms(tq, factor):
        idx, w = gr.weights(0, np.array([tq]))
        return [(idx[0, 0], factor * w[0, 0]), (idx[0, 1], factor * w[0, 1])]

    # Stencils: second difference of q is zero.
    st = _stencils(vo, cfg)
    count = np.bincount(st[:, 3], minlength=S) if len(st) else np.zeros(S, int)
    w_st = 1.0 / cfg.stencil_sigma
    for i0, i1, i2, seg in st.tolist():
        ta, tb = vo.t[i1] - vo.t[i0], vo.t[i2] - vo.t[i1]
        tm = 0.5 * (ta + tb)
        wa, wb = tm / ta, tm / tb
        add(scale_terms(seg, i1, i2, wb) + scale_terms(seg, i0, i1, -wa),
            gravity_terms(vo.t[i1], -0.5 * (tb**2 * wb + ta**2 * wa)),
            (Bt[i2] - Bt[i1]) * wb - (Bt[i1] - Bt[i0]) * wa,
            (Wt[i2] - Wt[i1]) * wb - (Wt[i1] - Wt[i0]) * wa, w_st)
    n_st = len(st)
    # Gaps: velocity at the start of a segment = velocity at the end of the one before,
    # carried across by the accelerometer.
    nv = max(3, int(round(cfg.velocity_span_s * fps)))
    seen = set()
    prev = None
    gaps = []
    for a, b, s in runs:
        if s not in seen and prev is not None:
            pa, pb, ps = prev
            e = pb - 1
            i, j = max(pa, e - nv), min(b - 1, a + nv)
            if e - i >= 2 and j - a >= 2:
                te, ta_, dg = vo.t[e] - vo.t[i], vo.t[j] - vo.t[a], vo.t[a] - vo.t[e]
                # v_a = [s dp_a - dW_a + dB_a b - g ta^2/2] / ta
                # v_e = [s dp_e - dW_e + dB_e b - g te^2/2] / te + dV_e - dVB_e b + g te
                dWa = Wt[j] - Wt[a] - Vt[a] * ta_
                dBa = Bt[j] - Bt[a] - VBt[a] * ta_
                dWe = Wt[e] - Wt[i] - Vt[i] * te
                dBe = Bt[e] - Bt[i] - VBt[i] * te
                tg = 0.5 * (vo.t[e] + vo.t[a])
                add(scale_terms(s, a, j, 1 / ta_) + scale_terms(ps, i, e, -1 / te),
                    gravity_terms(tg, -0.5 * ta_ + 0.5 * te - te - dg),
                    dBa / ta_ - dBe / te + (VBt[e] - VBt[i]) + (VBt[a] - VBt[e]),
                    dWa / ta_ - dWe / te + (Vt[e] - Vt[i]) + (Vt[a] - Vt[e]),
                    1.0 / (cfg.velocity_sigma + cfg.gap_accel_sigma * dg))
            gaps.append((e, a, s))
        seen.add(s)
        prev = (a, b, s)
    A = np.concatenate(rows_A)
    y = np.concatenate(rows_y)
    if n_st < 20:
        raise ValueError("too few located frames in a row to use the accelerometer")

    # 1. Start: constant scale per segment, one gravity vector, no bias (linear).
    Cs = np.zeros((ns, S))
    for s in range(S):
        Cs[sc.off[s]:sc.off[s + 1], s] = 1
    Cg = np.tile(np.eye(3), (gr.n, 1))
    A0 = np.c_[A[:, :ns] @ Cs, A[:, ns:ns + ng] @ Cg]
    x0 = np.linalg.lstsq(A0, y, rcond=None)[0]
    g_free = x0[S:]
    s0 = np.where(x0[:S] > 0, x0[:S], np.nan)
    if not np.isfinite(s0).any():
        raise ValueError("the accelerometer does not fix the scale")
    s0 = np.where(np.isfinite(s0), s0, np.nanmedian(s0))
    # 2. Scale and gravity piecewise linear, |g| = 9.81, bias under a prior, robust.
    s_steps, g_steps = sc.steps(), gr.steps()

    def unpack(x):
        gn = x[ns:ns + ng].reshape(-1, 3)
        gn = gn / np.linalg.norm(gn, axis=1, keepdims=True) * G
        return np.r_[np.exp(x[:ns]), gn.ravel(), x[ns + ng:]]

    def res(x):
        gn = x[ns:ns + ng].reshape(-1, 3)
        parts = [A @ unpack(x) - y, x[ns + ng:] / cfg.bias_sigma]
        if len(s_steps):
            parts.append((x[s_steps[:, 1]] - x[s_steps[:, 0]]) / cfg.scale_step_sigma)
        if len(g_steps):
            parts.append((gn[g_steps[:, 1]] - gn[g_steps[:, 0]]).ravel() / cfg.gravity_step_sigma)
        return np.concatenate(parts)

    start = np.r_[np.log(Cs @ s0), np.tile(g_free, gr.n), np.zeros(3)]
    sol = least_squares(res, start, loss="huber", f_scale=2.0, x_scale="jac")
    x = unpack(sol.x)
    r = ((A @ x - y)[:3 * n_st] / w_st).reshape(-1, 3)
    rms = float(np.sqrt(np.mean(np.sum(r**2, axis=1))))
    s_nodes, g_nodes, ba = x[:ns], x[ns:ns + ng].reshape(-1, 3), x[ns + ng:]
    gi, gw = gr.weights(0, vo.t)
    g_t = g_nodes[gi[:, 0]] * gw[:, :1] + g_nodes[gi[:, 1]] * gw[:, 1:]
    un = g_nodes / G
    tilt = float(np.degrees(np.arccos(np.clip(un @ un.T, -1, 1))).max())
    scale = np.full(N, np.nan)
    in_seg = vo.segment >= 0
    si, sw = sc.weights(vo.segment[in_seg], vo.t[in_seg])
    scale[in_seg] = s_nodes[si[:, 0]] * sw[:, 0] + s_nodes[si[:, 1]] * sw[:, 1]

    # 3. Metric trajectory: odometry steps times the local scale; gaps by the accelerometer.
    p = np.zeros((N, 3))
    source = np.zeros(N, int)

    def carried(e, k, ve):
        """Position change from frame e to k for start velocity ve, and velocity at k."""
        dt = vo.t[k] - vo.t[e]
        g = g_t[e]
        dV = Vt[k] - Vt[e] - (VBt[k] - VBt[e]) @ ba + g * dt
        dP = (Wt[k] - Wt[e] - Vt[e] * dt) - (Bt[k] - Bt[e] - VBt[e] * dt) @ ba + 0.5 * g * dt**2
        return ve * dt + dP, ve + dV

    def velocity_at_start(i, j, step):
        """Velocity at frame i, given that the phone moved by `step` from frame i to j."""
        return (step - carried(i, j, np.zeros(3))[0]) / (vo.t[j] - vo.t[i])

    def metric_steps(a, b):
        """Positions of frames a..b-1 relative to frame a."""
        mid = 0.5 * (vo.t[a:b - 1] + vo.t[a + 1:b])
        idx, w = sc.weights(int(vo.segment[a]), mid)
        sm = s_nodes[idx[:, 0]] * w[:, 0] + s_nodes[idx[:, 1]] * w[:, 1]
        return np.r_[np.zeros((1, 3)), np.cumsum(sm[:, None] * np.diff(vo.p[a:b], axis=0), axis=0)]

    prev_end = None
    seen = set()
    for a, b, s in runs:
        rel = metric_steps(a, b)
        if prev_end is None:
            origin = np.zeros(3)
        elif s in seen:  # same map after a few frames that could not be located
            mid_scale = scale[prev_end]
            origin = p[prev_end] + mid_scale * (vo.p[a] - vo.p[prev_end])
            for k in range(prev_end + 1, a):
                p[k], source[k] = p[prev_end], 2
        else:
            e = prev_end
            i = e - nv
            ve = np.zeros(3)
            if i >= 0 and (source[i:e + 1] == 1).all():
                ve = carried(i, e, velocity_at_start(i, e, p[e] - p[i]))[1]
            dt = vo.t[a] - vo.t[e]
            _, v_pred = carried(e, a, ve)
            c = np.zeros(3)  # constant acceleration error over the gap
            note = ""
            j = min(b - 1, a + nv)
            if j - a >= 2:
                va = velocity_at_start(a, j, rel[j - a])
                c = (v_pred - va) / dt
                note = f", end velocity off by {np.linalg.norm(v_pred - va):.2f} m/s (taken out)"
            for k in range(e + 1, a + 1):
                tk = vo.t[k] - vo.t[e]
                p[k] = p[e] + carried(e, k, ve)[0] - 0.5 * c * tk**2
                source[k] = 2
            origin = p[a].copy()
            log.append(f"gap {vo.t[e]:.2f}-{vo.t[a]:.2f} s ({dt:.2f} s) bridged by the "
                       f"accelerometer: moved {np.linalg.norm(p[a] - p[e]):.3f} m{note}")
        p[a:b] = origin + rel
        source[a:b] = 1
        prev_end = b - 1
        seen.add(s)
    for k in range(1, N):  # frames after the last located one
        if source[k] == 0 and source[k - 1] != 0:
            p[k], source[k] = p[k - 1], 2
    for s in range(S):
        v = s_nodes[sc.off[s]:sc.off[s + 1]]
        log.append(f"segment {s} ({seg_span[s][0]:.1f}-{seg_span[s][1]:.1f} s): scale "
                   f"{v.min():.4f}-{v.max():.4f} m/unit, {count[s]} stencils")
    return InertialResult(p=p, source=source, scale=scale, gravity=g_t, tilt_drift_deg=tilt,
                          gravity_free_norm=float(np.linalg.norm(g_free)), accel_bias=ba,
                          residual_rms=rms, stencils=count, log=log)
