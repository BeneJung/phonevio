"""Accelerometer alignment on a simulated hand-held motion with known scale and gravity."""

import numpy as np
from scipy.spatial.transform import Rotation

from phone2vio.vio.frontend import Sequence
from phone2vio.vio.inertial import align
from phone2vio.vio.vo import VOResult, refine_pose, refine_two_view


def _motion(t):
    """Position (m), acceleration and orientation of a phone waved about by hand."""
    w = np.array([1.9, 2.6, 3.3])
    amp = np.array([0.25, 0.15, 0.2])
    ph = np.array([0.0, 1.0, 2.0])
    p = amp * np.sin(np.outer(t, w) + ph)
    a = -amp * w**2 * np.sin(np.outer(t, w) + ph)
    rv = np.stack([0.3 * np.sin(0.7 * t), 0.4 * np.sin(0.5 * t + 1), 0.2 * np.sin(0.9 * t)], 1)
    return p, a, Rotation.from_rotvec(rv)


def _simulate(scales, gap_s=0.3, bias=(0.05, -0.08, 0.03)):
    g = np.array([0.3, -9.7, 1.2])
    g *= 9.81 / np.linalg.norm(g)
    t_imu = np.arange(0, 16, 0.005)
    p, a, R = _motion(t_imu)
    accel = R.inv().apply(a - g) + np.array(bias)
    rel = (R[:-1].inv() * R[1:]).as_rotvec() / 0.005
    gyro = np.vstack([rel, rel[-1:]])
    t = np.arange(0.2, 15.8, 1 / 30)
    pf, _, Rf = _motion(t)
    seg_len = len(t) // len(scales)
    gap = int(round(gap_s * 30))
    segment = np.minimum(np.arange(len(t)) // seg_len, len(scales) - 1)
    posed = np.ones(len(t), bool)
    p_vo = np.zeros_like(pf)
    for s, sc in enumerate(scales):
        k = np.flatnonzero(segment == s)
        if s > 0:
            posed[k[:gap]] = False
            k = k[gap:]
            p_vo[k[0] - gap:k[0]] = p_vo[k[0] - gap - 1]  # position held while coasting
            start = p_vo[k[0] - 1]
        else:
            start = np.zeros(3)
        p_vo[k] = start + (pf[k] - pf[k[0]]) / sc
    seq = Sequence(t=t, images=[], imu_t=t_imu, gyro_cam=gyro, K=np.eye(3), size=(640, 480),
                   readout_s=None, readout_axis=None, accel_cam=accel)
    vo = VOResult(t=t, R=[Rf[i] for i in range(len(t))], p=p_vo, posed=posed, segment=segment,
                  keyframes=[], points=np.zeros((0, 3)))
    return seq, vo, pf, g


def test_scale_and_gravity_one_segment():
    seq, vo, p_true, g = _simulate([0.05])
    res = align(seq, vo)
    assert np.nanmax(np.abs(res.scale / 0.05 - 1)) < 0.03
    assert np.degrees(np.arccos(res.gravity[100] @ g / 9.81**2)) < 0.5
    err = np.linalg.norm((res.p - res.p[0]) - (p_true - p_true[0]), axis=1)
    assert err.max() < 0.03


def test_segments_with_different_scale_are_joined_in_metres():
    seq, vo, p_true, _ = _simulate([0.05, 0.2])
    res = align(seq, vo)
    m = vo.posed
    assert np.nanmax(np.abs(res.scale[m & (vo.segment == 0)] / 0.05 - 1)) < 0.05
    assert np.nanmax(np.abs(res.scale[m & (vo.segment == 1)] / 0.2 - 1)) < 0.05
    assert (res.source[~m] == 2).all()
    err = np.linalg.norm((res.p - res.p[0]) - (p_true - p_true[0]), axis=1)
    assert err.max() < 0.05


def test_refine_pose_recovers_orientation_error():
    rng = np.random.default_rng(1)
    X = rng.uniform([-2, -2, 3], [2, 2, 8], (60, 3))
    R_true = Rotation.from_rotvec([0.02, -0.03, 0.01])
    p_true = np.array([0.1, -0.05, 0.2])
    rays = R_true.inv().apply(X - p_true)
    rays /= np.linalg.norm(rays, axis=1, keepdims=True)
    w, p = refine_pose(rays, X, Rotation.identity(), np.zeros(3), 0.1, 1 / 500)
    assert (Rotation.from_rotvec(w).inv() * R_true).magnitude() < 1e-3
    assert np.linalg.norm(p - p_true) < 5e-3


def test_refine_two_view_recovers_orientation_error():
    rng = np.random.default_rng(2)
    X = rng.uniform([-2, -2, 3], [2, 2, 8], (80, 3))
    t_true = np.array([0.3, 0.05, 0.02])
    R2 = Rotation.from_rotvec([0.01, 0.02, -0.015])
    d1 = X / np.linalg.norm(X, axis=1, keepdims=True)
    rays2 = R2.inv().apply(X - t_true)
    rays2 /= np.linalg.norm(rays2, axis=1, keepdims=True)
    t0 = np.array([1.0, 0.1, 0.0]) / np.linalg.norm([1.0, 0.1, 0.0])
    w, t = refine_two_view(d1, rays2, Rotation.identity(), t0, 0.1, 1 / 500)
    assert (Rotation.from_rotvec(w).inv() * R2).magnitude() < 2e-3
    assert abs(t @ t_true / np.linalg.norm(t_true)) > 0.999


def test_inertial_prior_carried_to_the_next_keyframe():
    """Marginalising the old keyframe: with bias and gravity known, an unknown velocity
    becomes as well known as the accelerometer and the two positions allow; a well known
    one stays well known; bias and gravity only widen by their random walk."""
    from phone2vio.vio.vo import advance_inertial_prior

    dt, acc = 0.2, 0.03
    sig_p, sig_v = 0.5 * acc * dt**2 + 1e-3, acc * dt + 5e-3
    RA, RB = 0.5 * dt**2 * np.eye(3), dt * np.eye(3)
    tight = 1e-10
    for prior_v in (0.5, 0.01):
        cov = np.diag(np.r_[np.full(3, prior_v**2), np.full(6, tight)])
        out = advance_inertial_prior(cov, dt, RA, RB, acc, 0.0, 0.0)
        # v_i from the two positions (sigma sig_p / dt) fused with the prior, then one
        # accelerometer step (sigma sig_v) to v_j
        var_i = 1.0 / (1.0 / prior_v**2 + dt**2 / sig_p**2)
        assert np.allclose(np.diag(out)[:3], var_i + sig_v**2, rtol=1e-3)
        assert np.all(np.diag(out)[3:] < 2 * tight)
    out = advance_inertial_prior(np.diag(np.full(9, 1e-4)), dt, RA, RB, acc, 0.002, 0.02)
    assert np.all(np.linalg.eigvalsh(out) > 0)
    wide = advance_inertial_prior(np.diag(np.full(9, 1e-4)), dt, RA, RB, acc, 0.02, 0.2)
    assert np.all(np.diag(wide)[3:] > np.diag(out)[3:])
