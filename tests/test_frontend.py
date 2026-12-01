import numpy as np
from scipy.spatial.transform import Rotation

from phone2vio.vio.frontend import GyroRotation, two_point_ransac


def test_gyro_rotation_constant_rate():
    t = np.arange(0, 1.0, 0.01)
    w = np.array([0.3, -1.2, 0.5])
    g = GyroRotation(t, np.tile(w, (len(t), 1)))
    rel = g.at(np.array([0.203])).inv() * g.at(np.array([0.457]))
    assert np.allclose(rel.as_rotvec()[0], w * (0.457 - 0.203), atol=1e-9)
    # A static distant point: seen along f at t1, along R_rel^-1 f at t2.
    f = np.array([[0.1, -0.2, 1.0]]) / np.linalg.norm([0.1, -0.2, 1.0])
    f2 = g.rays_forward(f, np.array([0.203]), np.array([0.457]))
    assert np.allclose(f2, rel.inv().apply(f), atol=1e-12)


def test_two_point_ransac_finds_translation_inliers():
    rng = np.random.default_rng(1)
    n = 120
    P = np.c_[rng.uniform(-2, 2, n), rng.uniform(-1.5, 1.5, n), rng.uniform(2, 8, n)]
    R = Rotation.from_rotvec([0.02, -0.05, 0.01])  # camera 2 orientation in camera 1
    tvec = np.array([0.08, 0.01, 0.03])
    f1 = P / np.linalg.norm(P, axis=1, keepdims=True)
    P2 = R.inv().apply(P - tvec)
    f2 = P2 / np.linalg.norm(P2, axis=1, keepdims=True)
    g1 = R.inv().apply(f1)  # what the gyro predicts
    bad = rng.choice(n, 30, replace=False)
    f2[bad] += rng.normal(0, 0.02, (30, 3))
    f2 /= np.linalg.norm(f2, axis=1, keepdims=True)
    inl = two_point_ransac(g1, f2, 1.5 / 450, rng, iters=100)
    good = np.setdiff1d(np.arange(n), bad)
    assert inl[good].mean() > 0.95
    # An epipolar test cannot see an error along the epipolar line, so some wrong points pass.
    assert inl[bad].mean() < 0.4


def test_two_point_ransac_pure_rotation_keeps_all():
    rng = np.random.default_rng(2)
    f = rng.normal(size=(50, 3)) + [0, 0, 5]
    f /= np.linalg.norm(f, axis=1, keepdims=True)
    assert two_point_ransac(f, f.copy(), 1.5 / 450, rng).all()
