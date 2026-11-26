# Oscar – status

**Updated:** 2026-11-26

## Working on
- Preparing the repo for Claude agents (workflow, CLAUDE.md, hooks, CI, templates)

## Blocked by
- –

## Next
- Setup, test runs, iPhone recordings

## Findings
- 2026-11-26: The macOS wheels of OpenCV 5 (in uv.lock) cannot write mp4v video, so the
  simulator-based tests failed on Macs; `simulate.py` now falls back to avc1.
- 2026-11-26: Ruff 0.17 enables many more rules by default (33 findings on our code);
  `pyproject.toml` now pins the core rule set.
