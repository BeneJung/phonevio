# joint.py: the unified fit (step 4e, reopened by the user's decision on 1 Dec 2026, night).
# Several runs of one recording measure one sequence of camera positions: they share the gyro's
# orientation and the IMU. One fit over the map segments of ALL runs: each run keeps its own segments,
# scale curves, stencils and gap equations (as phonevio.vio.inertial.align, plus the app's loose tie of
# 0.15 between consecutive maps of one run); gravity and accelerometer bias are shared (one phone); and
# where two runs' maps both cover two frames, their displacements must agree in metres:
#     s_a(t) (pA_j - pA_i) = s_b(t) (pB_j - pB_i),
# a tie, residual relative to the displacement (sigma `tie_sigma`), robust (Huber like everything).
# Ties only where trustworthy: both maps older than 1 s, neither run breaking within 1 s of i or j,
# pairs 0.75 s apart, and the local ratio of the two runs' displacements scattering under 3 % over
# the surrounding second. One run alone is the single fit, so joint and single use the same code.
# Input: final_check dumpOdometry=<base> writes <base>.frames and <base>.imu per run.
from __future__ import annotations

import sys
from types import SimpleNamespace

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from phonevio.vio.inertial import G, InertialConfig, _Imu, _Nodes, _runs

SEG_TIE = 0.15


def load(base):
    f = np.loadtxt(base + '.frames')
    imu = np.loadtxt(base + '.imu')
    keep = np.r_[True, np.diff(imu[:, 0]) > 0]
    imu = imu[keep]
    vo = SimpleNamespace(t=f[:, 0], R=[Rotation.from_quat(q) for q in f[:, 1:5]], p=f[:, 5:8],
                         posed=f[:, 8] > 0, segment=f[:, 9].astype(int), quat=f[:, 1:5])
    seq = SimpleNamespace(imu_t=imu[:, 0], gyro_cam=imu[:, 1:4], accel_cam=imu[:, 4:7])
    return seq, vo


def ties_between(va, vb, step=0.25, span=0.75):
    """Frame pairs (ia, ja, ib, jb) where both runs' maps are trustworthy, and their count per condition."""
    tb = vb.t
    def match(t):  # nearest frame of b within 20 ms
        k = np.clip(np.searchsorted(tb, t), 1, len(tb) - 1)
        k = np.where(np.abs(tb[k - 1] - t) < np.abs(tb[k] - t), k - 1, k)
        return np.where(np.abs(tb[k] - t) <= 0.02, k, -1)

    def spans(vo):  # first and last located time of each segment
        out = {}
        for s in np.unique(vo.segment[vo.posed]):
            k = np.flatnonzero(vo.posed & (vo.segment == s)); out[s] = (vo.t[k[0]], vo.t[k[-1]])
        return out
    sa, sb = spans(va), spans(vb)
    ta = va.t
    # Only frames that have a partner in b (at half rate every second frame of a full-rate run does):
    # both frames of a pair are chosen among those.
    partner = match(ta)
    has = np.flatnonzero(partner >= 0)
    cand = []
    last = -1e9
    for i in has:
        if ta[i] - last < step: continue
        jj = np.searchsorted(ta[has], ta[i] + span)
        if jj >= len(has): break
        j = has[jj]
        ib, jb = partner[i], partner[j]
        if not (va.posed[i] and va.posed[j] and vb.posed[ib] and vb.posed[jb]): continue
        ga, gb = va.segment[i], vb.segment[ib]
        if va.segment[j] != ga or vb.segment[jb] != gb: continue
        # both maps older than 1 s, and neither breaking within 1 s
        if ta[i] - sa[ga][0] < 1.0 or ta[i] - sb[gb][0] < 1.0: continue
        if sa[ga][1] - ta[j] < 1.0 or sb[gb][1] - ta[j] < 1.0: continue
        dA, dB = np.linalg.norm(va.p[j] - va.p[i]), np.linalg.norm(vb.p[jb] - vb.p[ib])
        if dA < 1e-9 or dB < 1e-9: continue
        cand.append((i, j, ib, jb, ta[i], dA / dB))
        last = ta[i]
    # local agreement: the ratio's scatter over the surrounding second under 3 %
    out = []
    if not cand: return out
    tt = np.array([c[4] for c in cand]); rr = np.array([c[5] for c in cand])
    for c in cand:
        m = np.abs(tt - c[4]) <= 0.5
        if m.sum() < 3: continue
        q1, q2, q3 = np.percentile(rr[m], [25, 50, 75])
        if (q3 - q1) / q2 < 0.03: out.append(c[:4])
    return out


def joint_fit(runs, cfg=InertialConfig(), tie_sigma=0.03, use_ties=True):
    """runs: list of (seq, vo). Returns per run (metric positions, source), the shared gravity/bias, and notes."""
    K = len(runs)
    imus = [_Imu(seq, vo) for seq, vo in runs]
    groups, spans = [], []
    for r, (_, vo) in enumerate(runs):
        for s in range(int(vo.segment.max()) + 1):
            k = np.flatnonzero(vo.posed & (vo.segment == s))
            if len(k): groups.append((r, s)); spans.append((vo.t[k[0]], vo.t[k[-1]]))
    gid = {g: i for i, g in enumerate(groups)}
    sc = _Nodes(spans, cfg.scale_node_s)
    # Gravity per run: each run's world frame comes from its own orientation chain, and the runs' orientations
    # drift apart by degrees (1-13 deg median between the two rates), so one gravity vector cannot serve all.
    # The accelerometer bias is in the sensor's own frame and stays shared.
    gr = _Nodes([(vo.t[0], vo.t[-1]) for _, vo in runs], cfg.gravity_node_s)
    ns, ng = sc.n, 3 * gr.n
    rows_A, rows_y = [], []

    def add(seg_terms, g_terms, B_term, y, weight):
        A = np.zeros((3, ns + ng + 3))
        for idx, c, vec in seg_terms: A[:, idx] += c * vec
        for idx, c in g_terms: A[np.arange(3), ns + 3 * idx + np.arange(3)] += c
        A[:, ns + ng:] = B_term
        rows_A.append(A * weight); rows_y.append(y * weight)

    def gravity_terms(tq, factor, r=0):
        idx, w = gr.weights(r, np.array([tq]))
        return [(idx[0, 0], factor * w[0, 0]), (idx[0, 1], factor * w[0, 1])]

    n_st, seg_ties = 0, []
    for r, ((seq, vo), imu) in enumerate(zip(runs, imus)):
        Vt, Wt, VBt, Bt = imu.at('V', vo.t), imu.at('W', vo.t), imu.at('VB', vo.t), imu.at('B', vo.t)

        def scale_terms(s, i, j, factor, vo=vo, r=r):
            idx, w = sc.weights(gid[(r, s)], np.array([0.5 * (vo.t[i] + vo.t[j])]))
            step = vo.p[j] - vo.p[i]
            return [(idx[0, 0], factor * w[0, 0], step), (idx[0, 1], factor * w[0, 1], step)]
        fps = 1.0 / np.median(np.diff(vo.t))
        for s in range(int(vo.segment.max()) + 1):
            for a, b in _runs(vo.posed & (vo.segment == s)):
                for span in cfg.spans_s:
                    n = max(2, int(round(span * fps))); step = max(1, n // 3)
                    for i1 in range(a + n, b - n, step):
                        i0, i2 = i1 - n, i1 + n
                        ta, tb = vo.t[i1] - vo.t[i0], vo.t[i2] - vo.t[i1]
                        tm = 0.5 * (ta + tb); wa, wb = tm / ta, tm / tb
                        add(scale_terms(s, i1, i2, wb) + scale_terms(s, i0, i1, -wa),
                            gravity_terms(vo.t[i1], -0.5 * (tb ** 2 * wb + ta ** 2 * wa), r),
                            (Bt[i2] - Bt[i1]) * wb - (Bt[i1] - Bt[i0]) * wa,
                            (Wt[i2] - Wt[i1]) * wb - (Wt[i1] - Wt[i0]) * wa, 1.0 / cfg.stencil_sigma)
                        n_st += 1
        nv = max(3, int(round(cfg.velocity_span_s * fps)))
        runs_r = sorted((a, b, s) for s in range(int(vo.segment.max()) + 1) for a, b in _runs(vo.posed & (vo.segment == s)))
        seen, prev, order = set(), None, []
        for a, b, s in runs_r:
            if s not in seen and prev is not None:
                pa, pb, ps = prev; e = pb - 1
                i, j = max(pa, e - nv), min(b - 1, a + nv)
                if e - i >= 2 and j - a >= 2:
                    te, ta_, dg = vo.t[e] - vo.t[i], vo.t[j] - vo.t[a], vo.t[a] - vo.t[e]
                    dWa = Wt[j] - Wt[a] - Vt[a] * ta_; dBa = Bt[j] - Bt[a] - VBt[a] * ta_
                    dWe = Wt[e] - Wt[i] - Vt[i] * te; dBe = Bt[e] - Bt[i] - VBt[i] * te
                    add(scale_terms(s, a, j, 1 / ta_) + scale_terms(ps, i, e, -1 / te),
                        gravity_terms(0.5 * (vo.t[e] + vo.t[a]), -0.5 * ta_ + 0.5 * te - te - dg, r),
                        dBa / ta_ - dBe / te + (VBt[e] - VBt[i]) + (VBt[a] - VBt[e]),
                        dWa / ta_ - dWe / te + (Vt[e] - Vt[i]) + (Vt[a] - Vt[e]),
                        1.0 / (cfg.velocity_sigma + cfg.gap_accel_sigma * dg))
            if s not in seen: order.append(s)
            seen.add(s); prev = (a, b, s)
        for s0, s1 in zip(order, order[1:]):   # the app's loose tie between consecutive maps of one run
            seg_ties.append((sc.off[gid[(r, s0)] + 1] - 1, sc.off[gid[(r, s1)]]))
    A = np.concatenate(rows_A); y = np.concatenate(rows_y)
    ties = []
    if use_ties and K > 1:
        for ra in range(K):
            for rb in range(ra + 1, K):
                for i, j, ib, jb in ties_between(runs[ra][1], runs[rb][1]):
                    va, vb = runs[ra][1], runs[rb][1]
                    tm = 0.5 * (va.t[i] + va.t[j])
                    ia, wa = sc.weights(gid[(ra, va.segment[i])], np.array([tm]))
                    ib_, wb = sc.weights(gid[(rb, vb.segment[ib])], np.array([tm]))
                    ties.append((ia[0], wa[0], va.p[j] - va.p[i], ib_[0], wb[0], vb.p[jb] - vb.p[ib]))
    # 1. Start: constant scale per group, one gravity, no bias (linear), from the stencils and gaps
    S = len(groups)
    Cs = np.zeros((ns, S))
    for g in range(S): Cs[sc.off[g]:sc.off[g + 1], g] = 1
    Cg = np.zeros((ng, 3 * K))
    for r in range(K):
        for node in range(gr.off[r], gr.off[r + 1]):
            Cg[3 * node:3 * node + 3, 3 * r:3 * r + 3] = np.eye(3)
    A0 = np.c_[A[:, :ns] @ Cs, A[:, ns:ns + ng] @ Cg]
    x0 = np.linalg.lstsq(A0, y, rcond=None)[0]
    s0 = np.where(x0[:S] > 0, x0[:S], np.nan); s0 = np.where(np.isfinite(s0), s0, np.nanmedian(s0))
    g_free = x0[S:S + 3 * K].reshape(K, 3)
    s_steps, g_steps = sc.steps(), gr.steps()
    seg_ties = np.array(seg_ties, int).reshape(-1, 2)

    def unpack(x):
        gn = x[ns:ns + ng].reshape(-1, 3); gn = gn / np.linalg.norm(gn, axis=1, keepdims=True) * G
        return np.r_[np.exp(x[:ns]), gn.ravel(), x[ns + ng:]]

    def res(x):
        u = unpack(x); gn = x[ns:ns + ng].reshape(-1, 3)
        parts = [A @ u - y, x[ns + ng:] / cfg.bias_sigma]
        if len(s_steps): parts.append((x[s_steps[:, 1]] - x[s_steps[:, 0]]) / cfg.scale_step_sigma)
        if len(seg_ties): parts.append((x[seg_ties[:, 1]] - x[seg_ties[:, 0]]) / SEG_TIE)
        if len(g_steps): parts.append((gn[g_steps[:, 1]] - gn[g_steps[:, 0]]).ravel() / cfg.gravity_step_sigma)
        if ties:
            s_ = u[:ns]
            for ia, wa, dA, ib, wb, dB in ties:
                ma = s_[ia[0]] * wa[0] + s_[ia[1]] * wa[1]; mb = s_[ib[0]] * wb[0] + s_[ib[1]] * wb[1]
                # on lengths: the runs' orientations differ by degrees, so their displacement vectors do too
                la, lb = ma * np.linalg.norm(dA), mb * np.linalg.norm(dB)
                parts.append(np.array([(la - lb) / (tie_sigma * max(la, 0.02))]))
        return np.concatenate(parts)

    start = np.r_[np.log(Cs @ s0), np.concatenate([np.tile(g_free[r], gr.off[r + 1] - gr.off[r]) for r in range(K)]), np.zeros(3)]
    sol = least_squares(res, start, loss='huber', f_scale=2.0, x_scale='jac', max_nfev=200)
    x = unpack(sol.x)
    s_nodes, g_nodes, ba = x[:ns], x[ns:ns + ng].reshape(-1, 3), x[ns + ng:]
    out = []
    for r, ((seq, vo), imu) in enumerate(zip(runs, imus)):
        out.append(metric(vo, imu, lambda s, tq, r=r: _scale(sc, s_nodes, gid[(r, s)], tq), gr, g_nodes, ba, cfg, r))
    tie_res = None
    if ties:
        rr = res(sol.x)[-len(ties):]
        tie_res = float(np.median(np.abs(rr)) * tie_sigma)
    seg_scales = {groups[g]: float(np.median(s_nodes[sc.off[g]:sc.off[g + 1]])) for g in range(S)}
    return out, dict(ties=len(ties), tie_residual=tie_res, ba=ba, gravity=g_nodes, seg_scales=seg_scales, cost=float(sol.cost))


def _scale(sc, s_nodes, g, tq):
    idx, w = sc.weights(g, np.atleast_1d(tq))
    return s_nodes[idx[:, 0]] * w[:, 0] + s_nodes[idx[:, 1]] * w[:, 1]


def metric(vo, imu, scale_of, gr, g_nodes, ba, cfg, r=0):
    """Metric positions of one run (as align's step 3): its steps times its scale; gaps by the accelerometer."""
    N = len(vo.t)
    Vt, Wt, VBt, Bt = imu.at('V', vo.t), imu.at('W', vo.t), imu.at('VB', vo.t), imu.at('B', vo.t)
    gi, gw = gr.weights(r, vo.t)
    g_t = g_nodes[gi[:, 0]] * gw[:, :1] + g_nodes[gi[:, 1]] * gw[:, 1:]
    fps = 1.0 / np.median(np.diff(vo.t)); nv = max(3, int(round(cfg.velocity_span_s * fps)))
    p = np.zeros((N, 3)); source = np.zeros(N, int)

    def carried(e, k, ve):
        dt = vo.t[k] - vo.t[e]; g = g_t[e]
        dV = Vt[k] - Vt[e] - (VBt[k] - VBt[e]) @ ba + g * dt
        dP = (Wt[k] - Wt[e] - Vt[e] * dt) - (Bt[k] - Bt[e] - VBt[e] * dt) @ ba + 0.5 * g * dt ** 2
        return ve * dt + dP, ve + dV

    def v_start(i, j, step):
        return (step - carried(i, j, np.zeros(3))[0]) / (vo.t[j] - vo.t[i])

    def steps(a, b):
        mid = 0.5 * (vo.t[a:b - 1] + vo.t[a + 1:b])
        sm = scale_of(int(vo.segment[a]), mid)
        return np.r_[np.zeros((1, 3)), np.cumsum(sm[:, None] * np.diff(vo.p[a:b], axis=0), axis=0)]
    runs = sorted((a, b, s) for s in range(int(vo.segment.max()) + 1) for a, b in _runs(vo.posed & (vo.segment == s)))
    prev_end, seen = None, set()
    for a, b, s in runs:
        rel = steps(a, b)
        if prev_end is None:
            origin = np.zeros(3)
        elif s in seen:
            origin = p[prev_end] + scale_of(s, vo.t[prev_end])[0] * (vo.p[a] - vo.p[prev_end])
            for k in range(prev_end + 1, a): p[k], source[k] = p[prev_end], 2
        else:
            e = prev_end; i = e - nv; ve = np.zeros(3)
            if i >= 0 and (source[i:e + 1] == 1).all(): ve = carried(i, e, v_start(i, e, p[e] - p[i]))[1]
            dt = vo.t[a] - vo.t[e]; _, v_pred = carried(e, a, ve); c = np.zeros(3)
            j = min(b - 1, a + nv)
            if j - a >= 2: c = (v_pred - v_start(a, j, rel[j - a])) / dt
            for k in range(e + 1, a + 1):
                tk = vo.t[k] - vo.t[e]; p[k] = p[e] + carried(e, k, ve)[0] - 0.5 * c * tk ** 2; source[k] = 2
            origin = p[a].copy()
        p[a:b] = origin + rel; source[a:b] = 1; prev_end = b - 1; seen.add(s)
    for k in range(1, N):
        if source[k] == 0 and source[k - 1] != 0: p[k], source[k] = p[k - 1], 2
    return p, source


def write(vo, p, source, path):
    with open(path, 'w') as f:
        for k in range(len(vo.t)):
            if source[k] > 0:
                q = vo.quat[k]
                f.write('%d %.7f %.7f %.7f %.7f %.7f %.7f %.7f\n' % (round(vo.t[k] * 1e9), *p[k], *q))


if __name__ == '__main__':
    # joint.py <out prefix> <base> [<base> ...]: fits each run alone and all jointly; writes
    # <out>_alone_<k>.txt and <out>_joint_<k>.txt per run, and prints the fit's numbers.
    out, bases = sys.argv[1], sys.argv[2:]
    runs = [load(b) for b in bases]
    for k, (seq, vo) in enumerate(runs):
        fits1, info = joint_fit([(seq, vo)]); p, src = fits1[0]
        write(vo, p, src, f'{out}_alone_{k}.txt')
        print(f'alone {k}: segments {len(info["seg_scales"])}, scale spread (log10) '
              f'{np.ptp(np.log10(list(info["seg_scales"].values()))):.2f}, bias {np.round(info["ba"], 3)}')
    fits, info = joint_fit(runs)
    for k, ((seq, vo), (p, src)) in enumerate(zip(runs, fits)):
        write(vo, p, src, f'{out}_joint_{k}.txt')
    per = ', '.join(f'{np.ptp(np.log10([v for (r, s), v in info["seg_scales"].items() if r == k])):.2f}' for k in range(len(runs)))
    print(f'joint: {info["ties"]} ties, tie residual median {info["tie_residual"]}, scale spread per run (log10) {per}, bias {np.round(info["ba"], 3)}')
