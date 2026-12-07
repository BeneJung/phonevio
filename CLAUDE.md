# phonevio – notes for Claude Code

Goal: phone recording + one command → VIO trajectory on screen (VAMR mini-project 2026).
What we build and when: `docs/PLAN.md`. How the team works: `docs/WORKFLOW.md`.
Open to-dos: `docs/OPEN_ITEMS.md`. Development log: `docs/OWN_VIO.md`. The iPhone app (PhoneVIO)
is the separate repository phonevio-ios, checked out beside this one as `app/PhoneVIO`.

**At the start of every session, read all files in `docs/status/`** to see what each teammate
is working on, what blocks them and what they found.

## Install and run (Python via uv)

```bash
uv sync --extra dev          # environment incl. pytest and ruff (plain `uv sync` removes them)
uv run pytest                # all tests, ~15 s; uses simulated recordings, no phone needed
uv run ruff check .          # lint; CI runs exactly this and pytest
uv run phonevio doctor      # checks Docker, memory, disk, tools
```

## Coding conventions (as in the existing code)

- Layout: `src/phonevio/` with one importer per app/format in `importers/`, tests in `tests/`.
  Importers turn every format into the same `Recording` (`recording.py`).
- Every module starts with a docstring saying what it is for, then
  `from __future__ import annotations`; type hints on function signatures (`X | None`).
- Line length 100. Ruff runs core rules only (see `pyproject.toml`); code is not auto-formatted,
  so keep the surrounding style and don't reformat untouched lines.
- Timestamps are int64 nanoseconds; units go in the name (`frame_t_ns`, `readout_ns`) or in a
  comment (`# (M, 3) rad/s, IMU frame`). Frame names in variables: `R_imu_cam`, `R_wc`.
- Time-offset convention, same as Kalibr: `t_imu = t_cam + td`.
- Private helpers start with `_`. Plain dataclasses for data (`Recording`, `Finding`).
- Problems found in a recording are reported as a `Finding` with a plain-language message and a
  hint on how to fix it, not as a bare exception.
- CLI commands live in `cli.py` (typer); terminal output uses rich.
- Tests run without a phone or Docker: they build data with `phonevio.simulate`.

## Workflow rules

- Never push to `main`. Every change goes through a pull request.
- One branch per issue: `name/<issue>-short-description`, e.g. `peter/12-fix-stray-importer`.
- Small PRs, merged within 1–2 days. Pull `main` daily.
- Every PR description says: what changed, how to test it, what to understand for the report,
  and what is untested (the PR template has these sections).
- In every PR, update the author's own file in `docs/status/` (working on, blocked by, next,
  findings with date). Only edit your own file.
- Never commit recordings or results: `data/`, `runs/`, `inbox/`, `*.bag` stay out of git.
  `CLAUDE.local.md` and `.claude/settings.local.json` are personal and stay out too.
- Problems found while running the pipeline go into a GitHub issue with the label `pain-point`
  (use the "Pain point" issue form): command, error, phone, machine, workaround, time lost.

## Hooks (`.claude/settings.json`)

- After every edit of a `.py` file, `ruff check --fix` runs on that file; fix what it reports.
- Before you finish, `pytest` runs; if it fails, you are asked to fix the tests first.
