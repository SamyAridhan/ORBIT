# Gate progress — ORBIT

Kept per `docs_modules/15_GATE_MASTER_PROMPT.md` Section 6. Updated after every step that matters.

## Now
- **Stage:** 2, Enforce it in CI: finished 8 Dec 2026 (`stage2/REPORT.md`).
- **Branch:** work starts from `main`. `claude/funny-knuth-w6dibj` stays in place.
- **Exact next action:** none. Waiting for Samy's approval of Stage 3, which works branch-per-task from `main`.

## Stage 2 checklist
- [x] Docs v12 synced in its own commit (`a9cceb2`)
- [x] The layout-guard tests carry `no requirement:` (`5d6c183`)
- [x] `.github/workflows/gate.yml` and `.github/CODEOWNERS` (`47efac1`, `e842fe4`)
- [x] PR #1: integrity was the only red check in CI. Samy merged it by hand with a merge commit, as `816ecc6` on `main`.
- [x] Samy's `main` ruleset read back through the API. It matches his list, plus one default field (see the report).
- [x] Clean runs on `main` (manual): fast 0.92 min, full 7.05 min, on 4 cores
- [x] Docs v13 synced on `claude/docs-v13` through PR #2. Its `fast` check is green. Left open for Samy.
- [x] PR #3 (must fail): changed-line coverage red, merge blocked, closed unmerged
- [x] PR #4 (must pass, test-file change): green in 3.92 min, closed unmerged
- [x] GATE-LOG rows for the CI runs; Stage 2 report. Stopped.

## Stage 1 checklist
- [x] Lint rule source found (ruff 0.17.6 defaults, no config anywhere) and written into `ruff.toml` — `888ef7e`
- [x] The 2 lint warnings fixed in their own commit — `d3c8785`; stop_agent mutation re-run: nothing moved (373 killed, 16 survivors = E-01…E-15, 0 to review) — `stage1/c-…txt`
- [x] `config/` measured (lint 0; 4/4 lines, 100%) before the baseline — `stage1/d-…txt`
- [x] `gate/gate.toml` (Samy's Set B with the two changes) and `gate/baseline.json`
- [x] `gate/run fast` and `gate/run full` — clean: fast PASS 1.09 min, full PASS 6.18 min, worst-case fast PASS 5.57 min
- [x] Sabotage table on local `scratch/gate-sabotage` (never pushed, deleted): 6 required + 2 extra, each red on the right check — `stage1/sabotage-runs.txt`
- [x] GATE-LOG rows; Stage 1 report. Stopped.

## Evidence
Raw outputs of each step are in `backend/gate/stage0/` and `backend/gate/stage1/` (committed). Mutation session databases stay in the scratch area (not committed).

## Running jobs
(none)

## Assumptions
- Gate files live under `backend/gate/` because everything the gate covers is under `backend/`.
- `docs/GATE-LOG.md` (prompt Section 3) becomes `backend/gate/GATE-LOG.md`: the repo has no `docs/`, and `docs_modules/` is Chatty's. Same columns as Section 8.
- Gated files today: `agents/stop_agent.py`, `contracts/departure.py`, `route_map/campus_graph.py` (Section 0). `simulation/` is empty since Block 2 task 1.
- ruff 0.17.6's *default* rule set is wide (UP, B, SIM, RUF, pylint, isort…), not the classic E/F set; there is no ruff config in the repo. Stage 1 should pin the rule selection in a config so the count does not move with the ruff version.
- Rule 5 ("every number from a command run in this session"): Block 1's mutation numbers are compared against, not reused; every gated file is re-run here.

## Needs the owner
- Stage 0 items settled in the v11 reply: pass marks (Set B with two changes), `gate/` out of scope, ruff rule set pinned.
- Stage 2: CI must use the pull request's target as the integrity base; the first PR that brings the gate in changes every gate file, so it needs Samy's approval for that reason.
- Later (not Stage 1): `TurnedAway` to a plain Enum — see `stage1/REPORT.md`.
