import numpy as np

from phone2vio.vio.vo import locate, translation_direction, triangulate


def _scene(rng, n=80):
    return np.c_[rng.uniform(-2, 2, n), rng.uniform(-1.5, 1.5, n), rng.uniform(3, 9, n)]


def _dirs(X, p):
    v = X - p
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def test_translation_direction_with_known_rotation():
    rng = np.random.default_rng(0)
    X = _scene(rng)
    p2 = np.array([0.3, -0.05, 0.1])
    d1, d2 = _dirs(X, np.zeros(3)), _dirs(X, p2)
    d2[:10] = _dirs(rng.normal(size=(10, 3)) + [0, 0, 5], np.zeros(3))  # wrong matches
    t, inl = translation_direction(d1, d2, 2.0 / 450, rng)
    assert np.allclose(t, p2 / np.linalg.norm(p2), atol=0.02)
    assert inl[10:].all()


def test_no_translation_gives_no_direction():
    rng = np.random.default_rng(0)
    d = _dirs(_scene(rng), np.zeros(3))
    t, _ = translation_direction(d, d.copy(), 2.0 / 450, rng)
    assert t is None


def test_triangulate_and_locate():
    rng = np.random.default_rng(1)
    X = _scene(rng)
    cams = np.array([[0, 0, 0], [0.4, 0, 0], [0.2, 0.3, 0.1]], float)
    Xi, depth = triangulate(np.stack([_dirs(X[:1], c)[0] for c in cams]), cams)
    assert np.allclose(Xi, X[0], atol=1e-9) and (depth > 0).all()
    p_true = np.array([0.25, -0.1, 0.3])
    d = _dirs(X, p_true)
    d[:15] = _dirs(rng.normal(size=(15, 3)) + [0, 0, 5], np.zeros(3))
    p, inl = locate(d, X, 2.0 / 450, rng, 40, np.zeros(3))
    assert np.allclose(p, p_true, atol=1e-6) and inl[15:].all()
