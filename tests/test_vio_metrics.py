"""The RPG toolbox's VIO scores in phonevio.bench (4-DoF ATE, relative error) and the gravity
they need from a trajectory (phonevio.evaluate.gravity_up), on made-up trajectories."""

from __future__ import annotations

import numpy as np
from scipy.spatial.transform import Rotation

from phonevio import bench
from phonevio.evaluate import align_4dof, gravity_up


def _motion(t: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Level world, z up: positions (N, 3), accelerations (N, 3), orientations (N, 3, 3)."""
    p = np.stack([2 * np.cos(0.4 * t), 1.5 * np.sin(0.6 * t), 0.3 * np.sin(0.3 * t)], 1)
    a = np.stack([-0.32 * np.cos(0.4 * t), -0.54 * np.sin(0.6 * t), -0.027 * np.sin(0.3 * t)], 1)
    R = Rotation.from_euler("zx", np.stack([0.5 * t, 0.3 * np.sin(t)], 1)).as_matrix()
    return p, a, R


def _turn(axis: str, deg: float) -> np.ndarray:
    return Rotation.from_euler(axis, deg, degrees=True).as_matrix()


def test_align_4dof_frees_only_yaw_and_translation():
    t = np.arange(0, 30, 0.05)
    g, _, _ = _motion(t)
    up = np.array([0.0, 0.0, 1.0])
    # turned about gravity and moved: the 4-DoF alignment undoes it
    p = (g - 1.0) @ _turn("z", 70).T
    R, tt = align_4dof(p, g, up, up)
    assert np.allclose(p @ R.T + tt, g, atol=1e-9)
    # tilted by 5 deg: the SE3 alignment hides it, the 4-DoF one does not
    p = g @ _turn("x", 5).T
    assert bench._aligned_rmse(p, g, False)[0] < 1e-6
    assert bench._rmse_4dof(p, g, up, up) > 1.0
    # unless the trajectory's own up says that its frame is tilted, as for ORB-SLAM3's
    assert bench._rmse_4dof(p, g, _turn("x", 5) @ up, up) < 1e-6
    # a reference with y up (ARKit)
    y_up = _turn("x", -90)
    R, tt = align_4dof(p, g @ y_up.T, _turn("x", 5) @ up, np.array([0.0, 1.0, 0.0]))
    assert np.allclose(p @ R.T + tt, g @ y_up.T, atol=1e-9)


def test_gravity_up_from_trajectory_and_accelerometer():
    # A trajectory in a frame tilted by 20 deg, written at 20 Hz; the IMU at 200 Hz with a bias.
    t_imu = np.arange(0, 40, 0.005)
    _, a, R = _motion(t_imu)
    bias = np.array([0.1, -0.3, 0.2])
    gravity = np.array([0.0, 0.0, -9.81])
    f = np.einsum("nji,nj->ni", R, a - gravity) + bias
    tilt = _turn("y", 20) @ _turn("x", 10)
    t = t_imu[::10]
    p, _, Rp = _motion(t)
    up, info = gravity_up(t, p @ tilt.T, tilt @ Rp, t_imu, f)
    assert np.degrees(np.arccos(up @ (tilt @ [0, 0, 1]))) < 0.1
    assert abs(info["g"] - 9.81) < 0.05 and abs(info["scale"] - 1) < 0.01
    # half the size: the scale is found, gravity stays
    up, info = gravity_up(t, 0.5 * p @ tilt.T, tilt @ Rp, t_imu, f)
    assert np.degrees(np.arccos(up @ (tilt @ [0, 0, 1]))) < 0.1 and abs(info["scale"] - 2) < 0.02
    # orientations that do not belong to the motion: no plausible gravity, so no answer
    wrong = np.repeat(np.eye(3)[None], len(t), 0)
    assert gravity_up(t, p, wrong, t_imu, f)[0] is None


def test_relative_error_as_the_rpg_toolbox():
    t = np.arange(0, 60, 0.05)
    g, _, R = _motion(t)
    lengths = bench.rpe_lengths(bench.path_length(np.column_stack([t, g])))
    assert len(lengths) == 5 and lengths == sorted(lengths)
    # relative poses do not depend on the frame: a turned and moved copy has no error
    T = _turn("z", 40) @ _turn("x", 30)
    err = bench.relative_error(g @ T.T + 2.0, T @ R, g, R, lengths)
    assert set(err) == set(lengths) and max(err.values()) < 1e-9
    # on a straight walk, a path 2 % too large is 2 % off over every stretch
    line = np.column_stack([0.5 * t, np.zeros((len(t), 2))])
    lengths = bench.rpe_lengths(bench.path_length(np.column_stack([t, line])))
    assert lengths == [2.0, 5.0, 8.0, 11.0, 14.0]  # 29.95 m, floored as the RPG toolbox
    err = bench.relative_error(1.02 * line, R, line, R, lengths)
    assert np.allclose(list(err.values()), 2.0, atol=0.01)


def test_score_run_gives_rpg_scores_only_with_what_they_need():
    t = np.arange(0, 60, 0.05)
    g, _, R = _motion(t)
    q = Rotation.from_matrix(R).as_quat()
    ref = np.column_stack([t, g, q])
    up = np.array([0.0, 0.0, 1.0])
    tilt = _turn("x", 3)
    r = bench.score_run(t, g @ tilt.T, ref, len(t), up, up, tilt @ R)
    assert r["se3"] < 1e-6 and r["ate4"] > 1.0 and r["rpe"] < 1e-9
    assert len(r["rpe_by_length"]) == 5
    r = bench.score_run(t, g, ref[:, :4], len(t))  # positions only, no up: the old scores only
    assert r["se3"] < 1e-6 and np.isnan(r["ate4"]) and np.isnan(r["rpe"])
