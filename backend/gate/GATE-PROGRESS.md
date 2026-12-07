# Gate progress — ORBIT

Kept per `docs_modules/15_GATE_MASTER_PROMPT.md` Section 6. Updated after every step that matters.

## Now
- **Stage:** 1 — Build the gate (7 Dec 2026). Stage 0 finished 3 Dec 2026.
- **Branch:** `claude/funny-knuth-w6dibj` (module 13's one-working-branch rule wins over Stage 0's "work on a new branch" — prompt rule 8)
- **Exact next action:** none — Stage 1 is finished (`stage1/REPORT.md`). Waiting for Samy / Chatty to review before Stage 2 (CI).

## Stage 0 checklist
- [x] 1. Fetch; read the repo's rules, layout, tests, CI — no CI exists (`.github/workflows` absent)
- [x] 2. Dev tools only: ruff 0.17.6 pinned in `requirements-dev.txt`; `gate/exclusions.md` (Samy's 181); `tools/cr_triage.py` (three numbers, type-hint skip, exclusions) and `tools/cr_batch.py` (split/merge)
- [x] 3. Test suite once — 217 passed, 6.5 s (`stage0/03-tests-once.txt`)
- [x] 4. Ten random-order runs (seeds 101–110) — 0 flips, 69.4 s (`stage0/04-flaky-10-runs.txt`)
- [x] 5. Coverage — 242/242 lines, 72/72 branches, all three files 100%, 16.5 s (`stage0/05-coverage.txt`)
- [x] 6. Mutation — 645 generated, 464 killed, 165 type-hint skipped, 16 survivors all approved: 71.9% / 96.7% / 100% (`stage0/06-mutation.txt`)
- [x] 7. Lint — 2 warnings in the gated files with ruff 0.17.6's default rules (`stage0/07-lint.txt`)
- [x] 8. Requirement links — 19 of 138 test units name an ID; 9 of 47 requirements have a test (`stage0/08-requirement-links.txt`)
- [x] 9. Every step timed (in each evidence file and in `stage0/REPORT.md`)
- [x] Stage 0 report written (`stage0/REPORT.md`); first row in `GATE-LOG.md`. Stopped.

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
