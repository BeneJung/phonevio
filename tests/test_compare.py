"""`phonevio compare` on one sequence (phonevio.compare), with made-up trajectories only."""

from __future__ import annotations

import numpy as np

from phonevio import compare


def _sequence(root, name="euroc-X"):
    seq = root / name
    (seq / "euroc").mkdir(parents=True)
    t = np.arange(400) / 20.0
    p = np.stack([np.cos(0.2 * t), np.sin(0.3 * t), 0.1 * t], 1)
    (seq / "euroc" / "timestamps.txt").write_text("\n".join(str(int(x * 1e9)) for x in t) + "\n")
    np.savetxt(seq / "euroc" / "reference_tum.txt", np.column_stack([t, p]))
    return seq, t, p


def _write(path, t, p):
    np.savetxt(path, np.column_stack([t * 1e9, p, np.tile([0, 0, 0, 1.0], (len(t), 1))]),
               fmt="%.6f")


def test_loaded_trajectories_scored_and_table_written(tmp_path):
    folder, t, p = _sequence(tmp_path)
    exact, scaled = tmp_path / "exact.txt", tmp_path / "scaled.txt"
    _write(exact, t, p)
    _write(scaled, t[:200], 0.5 * p[:200])
    out = tmp_path / "out"
    text, skipped = compare.compare(folder, out, [], load={"a": exact, "b": scaled})
    assert skipped == [] and (out / "table.md").read_text() == text
    assert "ground truth" in text
    rows = {ln.split("|")[1].strip(): ln for ln in text.splitlines() if ln.startswith("| ")}
    assert "| 0.0 |" in rows["a"] and "| 100 |" in rows["a"]
    assert "2.000" in rows["b"] and "| 50 |" in rows["b"]


def test_phone_sequence_says_arkit_and_failed_run(tmp_path):
    folder, t, p = _sequence(tmp_path, "74f9")
    (folder / "recording").mkdir()
    seq = compare.sequence(folder)
    assert seq.kind == "phone" and "ARKit" in compare.reference_kind(seq)
    empty = tmp_path / "empty.txt"
    empty.write_text("")
    text, _ = compare.compare(folder, tmp_path / "out", [], load={"cpp": empty})
    assert "failed (exit 0)" in text


def test_not_a_recording(tmp_path):
    try:
        compare.sequence(tmp_path)
    except ValueError as e:
        assert "neither" in str(e)
    else:
        raise AssertionError("expected ValueError")
