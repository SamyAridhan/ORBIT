# Gate progress — ORBIT

Kept per `docs_modules/15_GATE_MASTER_PROMPT.md` Section 6. Updated after every step that matters.

## Now
- **Stage:** 0 — Measure (started 3 Dec 2026)
- **Branch:** `claude/funny-knuth-w6dibj` (module 13's one-working-branch rule wins over Stage 0's "work on a new branch" — prompt rule 8)
- **Exact next action:** none — Stage 0 is finished. Waiting for Samy to choose the pass marks (Set A or Set B in `stage0/REPORT.md`) before Stage 1.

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

## Evidence
Raw outputs of each step are in `backend/gate/stage0/` (committed). Mutation session databases stay in the scratch area (not committed).

## Running jobs
(none)

## Assumptions
- Gate files live under `backend/gate/` because everything the gate covers is under `backend/`.
- `docs/GATE-LOG.md` (prompt Section 3) becomes `backend/gate/GATE-LOG.md`: the repo has no `docs/`, and `docs_modules/` is Chatty's. Same columns as Section 8.
- Gated files today: `agents/stop_agent.py`, `contracts/departure.py`, `route_map/campus_graph.py` (Section 0). `simulation/` is empty since Block 2 task 1.
- ruff 0.17.6's *default* rule set is wide (UP, B, SIM, RUF, pylint, isort…), not the classic E/F set; there is no ruff config in the repo. Stage 1 should pin the rule selection in a config so the count does not move with the ruff version.
- Rule 5 ("every number from a command run in this session"): Block 1's mutation numbers are compared against, not reused; every gated file is re-run here.

## Needs the owner
- Pass marks (Section 0A): choose Set A ("hold the line") or Set B ("one step up") in `stage0/REPORT.md`.
- Add `gate/` to the folders the gate does not cover (Section 0 predates it).
- Whether to pin the ruff rule set in a config file in Stage 1 (needed for a stable lint count).
