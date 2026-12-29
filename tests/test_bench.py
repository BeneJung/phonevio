"""Benchmark scoring and planning (phonevio.bench), on made-up trajectories."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from phonevio import bench


def _path(n: int = 400, hz: float = 20.0) -> tuple[np.ndarray, np.ndarray]:
    t = np.arange(n) / hz
    p = np.stack([np.cos(0.2 * t), np.sin(0.3 * t), 0.1 * t], 1)
    return t, p


def _write_traj(path: Path, t: np.ndarray, p: np.ndarray, q: np.ndarray | None = None) -> None:
    q = np.tile([0.0, 0.0, 0.0, 1.0], (len(t), 1)) if q is None else q
    rows = np.column_stack([t * 1e9, p, q])
    np.savetxt(path, rows, fmt="%.6f")


def test_score_perfect_and_scaled():
    t, p = _path()
    ref = np.column_stack([t, p])
    r = bench.score_run(t, p, ref, len(t))
    assert r["se3"] < 1e-6 and r["coverage"] == 1.0
    assert r["drift10"] < 1e-6 and np.isnan(r["drift30"])  # 20 s: no 30 s window
    R = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    r = bench.score_run(t, 0.5 * p @ R.T + 3.0, ref, len(t))
    assert r["sim3"] < 1e-6 and abs(r["scale"] - 2.0) < 1e-9 and r["se3"] > 1.0


def test_score_leaves_out_gaps_in_the_reference():
    # A curve whose ground truth has a 2 s gap: a straight line across it is not the truth,
    # so the poses there are left out instead of scored against it.
    t, p = _path()
    keep = (t < 8.0) | (t > 10.0)
    ref = np.column_stack([t[keep], p[keep]])
    r = bench.score_run(t, p, ref, len(t))
    # Left: a pose up to 2.5 reference periods past the last sample before the gap is still
    # scored against the line (0.03 cm here); across the whole gap it would be 0.49 cm.
    assert r["se3"] < 0.1
    tm = np.array([0.0, 0.004, 0.5, 9.0, 19.9])
    assert list(bench.near_reference(tm, ref[:, 0])) == [True, True, True, False, True]


def test_score_without_reference_keeps_start_end():
    t, p = _path()
    r = bench.score_run(t, p, None, 2 * len(t))
    assert np.isnan(r["se3"]) and r["coverage"] == 0.5
    assert abs(r["start_end_cm"] - 100 * np.linalg.norm(p[-1] - p[0])) < 1e-9


def test_body_pose_moved_to_camera(tmp_path):
    t, p = _path(50)
    # body turned 90 deg about z: the camera 0.1 m along body x lies along world y
    q = np.tile([0.0, 0.0, np.sin(np.pi / 4), np.cos(np.pi / 4)], (len(t), 1))
    f = tmp_path / "f_x.txt"
    _write_traj(f, t, p, q)
    _, cam = bench.load_positions(f, np.array([0.1, 0.0, 0.0]))
    assert np.allclose(cam - p, [0.0, 0.1, 0.0], atol=1e-6)


def _sequence(root: Path, name: str, kind: str = "euroc", reference: bool = True) -> None:
    seq = root / name
    (seq / "euroc").mkdir(parents=True)
    t, p = _path()
    (seq / "euroc" / "timestamps.txt").write_text("\n".join(str(int(x * 1e9)) for x in t) + "\n")
    (seq / "orbslam3.yaml").write_text("%YAML:1.0\n")
    (seq / "euroc" / "calibration.json").write_text(json.dumps({"t_imu_cam": [0, 0, 0]}))
    if reference:
        np.savetxt(seq / "euroc" / "reference_tum.txt", np.column_stack([t, p]))


def test_sets_plan_score_table_gate(tmp_path):
    _sequence(tmp_path, "a")
    _sequence(tmp_path, "b", kind="tumvi")
    manifest = tmp_path / "sets.yaml"
    manifest.write_text("sequences:\n  A: {folder: a}\n  B: {folder: b, kind: tumvi}\n"
                        "sets:\n  quick: [A, B]\n")
    seqs, sets = bench.load_sets(manifest, tmp_path)
    chosen = [seqs[n] for n in sets["quick"]]
    jobs, skipped = bench.plan_jobs(chosen, ["live", "pass", "port"], 3, tmp_path / "out")
    # pass: no recording/; live: not on TUM-VI; port: once
    assert len([j for j in jobs if j.method == "live"]) == 3
    assert len([j for j in jobs if j.method == "port"]) == 2
    assert any("B live" in s for s in skipped) and any("A pass" in s for s in skipped)

    t, p = _path()
    for job in jobs:  # pretend they ran: live 1-3 cm off, port exact
        job.out.parent.mkdir(parents=True, exist_ok=True)
        off = 0.0 if job.method == "port" else 0.01 * (job.run + 1)
        wobble = np.sin(np.arange(len(t)))[:, None]
        _write_traj(job.out, t, p + off * wobble)
        if job.base == "live":  # as known live: three times as far off as at the stop
            _write_traj(job.out.with_name(job.out.name + ".live"), t, p + 3 * off * wobble)
        job.meta.write_text(json.dumps({"exit": 0, "wall_s": 4.0, "rss_mb": 100.0}))
    scores = bench.score_all(chosen, ["live", "port"], tmp_path / "out")
    assert scores["A"]["port"]["se3"]["median"] < 1e-3  # file rounding only
    assert scores["A"]["live"]["se3"]["n"] == 3
    live = scores["A"]["live"]  # scored as known live; the fit at the stop is kept beside it
    assert abs(live["se3"]["median"] / live["se3_at_stop"]["median"] - 3.0) < 0.05
    assert "se3_at_stop" not in scores["A"]["port"]
    assert abs(scores["A"]["live"]["ms_per_frame"]["median"] - 10.0) < 1e-9
    text = bench.table(scores, ["live", "port"])
    assert "| A |" in text and "**0.0**" in text

    worse = json.loads(json.dumps(scores))
    worse["A"]["live"]["se3"]["median"] += 5.0
    verdicts = {(r["sequence"], r["method"]): r["verdict"] for r in bench.compare(worse, scores)}
    assert verdicts[("A", "live")] == "worse" and verdicts[("A", "port")] == "level"


def test_live_without_live_file_is_not_scored_at_stop(tmp_path):
    _sequence(tmp_path, "a")
    seq = bench.Sequence("A", tmp_path / "a", "euroc")
    t, p = _path()
    folder = tmp_path / "out" / "A"
    for name in ("live", "variant", "pass"):
        (folder / name).mkdir(parents=True)
        _write_traj(folder / name / "run0.txt", t, p)
        (folder / name / "run0.run.json").write_text(
            json.dumps({"exit": 0, "wall_s": 1.0, "rss_mb": None}))
    s = bench.score_all([seq], ["live", "variant", "pass"], tmp_path / "out",
                        {"variant": "live"})["A"]
    for name in ("live", "variant"):
        assert s[name]["failed"] == 1 and s[name]["coverage"]["median"] == 0.0
    assert s["pass"]["failed"] == 0


def test_variants_plan_and_command(tmp_path):
    from phonevio import bench
    f = tmp_path / "v.yaml"
    f.write_text("variants:\n  base: {binary: /x/live_check}\n  b: {binary: /x/live_check, options: a=1 b=2}\n")
    vs = bench.load_variants(f)
    assert vs["b"].options == ("a=1", "b=2") and vs["base"].method == "live"
    seq = bench.Sequence("s", tmp_path / "s", "phone")
    (seq.export).mkdir(parents=True)
    (seq.export / "timestamps.txt").write_text("1\n")
    jobs, skipped = bench.plan_jobs([seq], list(vs), 2, tmp_path / "out", vs)
    assert len(jobs) == 4 and not skipped
    cmd, _ = bench._command(jobs[-1], {}, None, {})
    assert cmd[0] == "/x/live_check" and cmd[-2:] == ["a=1", "b=2"] and "seed=1" in cmd
    assert jobs[-1].out.parent.name == "b"


def test_map_events(tmp_path):
    from phonevio import bench
    t = tmp_path / "run0.txt"
    (tmp_path / "run0.txt.log").write_text("map started from frame 0\nmap lost, coasting\nstarted from frame 9\n")
    assert bench.map_events(t) == (1, 2)
