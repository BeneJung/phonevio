# Team workflow

How the four of us work together in this repo with Claude Code. `docs/PLAN.md` says what we
build and when; this file says how. Draft agreed on 26 Nov 2026; change it by PR like any other file.

## 1. Split the work (preliminary)

Work packages (WP-A to WP-D) and the schedule stay in `docs/PLAN.md`. Current split as of 26 Nov:

| Who | Working on now |
| --- | --- |
| Bene | Rolling shutter and Kalibr, LiDAR; test runs by tonight |
| Oscar | Preparing the repo for Claude agents (this workflow); then setup, test runs, iPhone recordings |
| Peter | Setup, test runs, iPhone recordings |
| Benjamin | Setup, test runs, iPhone recordings |

All tasks live as GitHub Issues, one task per issue, each assigned to one person and labelled
with its work package.

## 2. Git rules

- **Nobody pushes directly to `main`.** Every change goes through a pull request (PR).
- **One branch per issue**, named like `peter/12-fix-stray-importer`.
- **Small PRs, merged within 1–2 days.** Big AI-written changes that sit open for a week cause
  the worst merge conflicts.
- **Pull `main` at least daily** so your branch stays close to everyone else's work.
- **A PR is merged when** the automatic checks pass and one teammate has approved it.
  Exception: a PR that changes only the author's own file in `docs/status/` needs no approval,
  just green checks.
- **Every PR description says** what changed, how to test it, and what someone needs to
  understand to explain it in the report.

## 3. The daily loop

1. Pick an issue assigned to you and create a branch for it.
2. In Claude Code, ask for a plan first, check it, then let Claude implement it together with tests.
3. Run it yourself and make sure you understand what it does.
4. Push and open a PR.
5. Automatic checks run; one teammate reviews.
6. Merge, then pull `main`.

## 4. Shared Claude setup

Everyone uses their own Claude subscription with Claude Code. Two files make our four Claudes
behave the same way:

- **`CLAUDE.md` (in the repo, shared):** project goal, how to run things, coding conventions
  and these workflow rules. Claude Code reads it automatically at the start of every session.
  When we decide something, it goes in here.
- **`CLAUDE.local.md` (personal, not in git):** your own preferences, e.g. "explain more" or
  "give me hints instead of full solutions".

Later, repeated tasks can become shared slash commands that everyone runs the same way. We only
add those once we see a task repeating.

## 5. Automation

| What | What it does | Why it helps us |
| --- | --- | --- |
| Automatic checks (CI) | On every PR, GitHub runs `ruff` and `pytest` | A broken PR can't be merged by accident |
| Claude Code hooks | Scripts in the shared `.claude/settings.json` that format the code after every edit Claude makes and run the tests before Claude says it is done | Claude catches its own mistakes before we see them; all four setups behave the same |
| PR and issue templates | GitHub pre-fills every PR description and offers a pain-point form (command, error, phone, machine, time lost) | Logging a problem takes 30 seconds; the pain log stays usable for the report |
| Prebuilt Docker image | GitHub Actions builds and publishes the ORB-SLAM3 image, so `phone2vio setup` becomes a download (planned in WP-D) | Faster setup for graders and teammates; a regular clean-machine test |

## 6. Pain log and data

- **Pain log:** whenever something in the pipeline is annoying, confusing or broken, open a
  GitHub Issue with the label `pain-point`: exact command, exact error, phone, machine, any
  workaround and the time it cost. The list becomes our fix-it backlog and the limitations
  section of the report.
- **Data stays out of git:** the repo ignores `data/`, `runs/`, `inbox/` and `*.bag`. We share
  recordings through one shared folder instead.

## 7. Status files

Each of us has a short file in `docs/status/` (`bene.md`, `oscar.md`, `peter.md`, `benjamin.md`)
with four sections: working on, blocked by, next, findings. One file per person means no merge
conflicts. Update your own file in every PR. Claude Code reads all four at the start of a session,
so it knows what the others are doing. Findings (e.g. "Stray Scanner timestamps are in ms") are
collected with a date and feed the report. Task ownership stays in GitHub Issues.

## Open questions

- [ ] Bene (repo owner): protect `main` and give everyone write access
- [ ] Where do we share recordings (polybox, SWITCHdrive, …)?

Already settled in `docs/PLAN.md`: iOS and macOS only, Python via `uv`, feature freeze on 6 Dec,
done by 20 Dec.
