# Gate progress — ORBIT

Kept per `docs_modules/15_GATE_MASTER_PROMPT.md` Section 6. Updated after every step that matters.

## Now
- **Stage:** 0 — Measure (started 3 Dec 2026)
- **Branch:** `claude/funny-knuth-w6dibj` (module 13's one-working-branch rule wins over Stage 0's "work on a new branch" — prompt rule 8)
- **Exact next action:** see the checklist below; the first unticked step

## Stage 0 checklist
- [x] 1. Fetch; read the repo's rules, layout, tests, CI — no CI exists (`.github/workflows` absent)
- [x] 2. Dev tools only: ruff 0.17.6 pinned in `requirements-dev.txt`; `gate/exclusions.md` (Samy's 181); `tools/cr_triage.py` (three numbers, type-hint skip, exclusions) and `tools/cr_batch.py` (split/merge)
- [x] 3. Test suite once — 217 passed, 6.5 s (`stage0/03-tests-once.txt`)
- [x] 4. Ten random-order runs (seeds 101–110) — 0 flips, 69.4 s (`stage0/04-flaky-10-runs.txt`)
- [x] 5. Coverage — 242/242 lines, 72/72 branches, all three files 100%, 16.5 s (`stage0/05-coverage.txt`)
- [ ] 6. Mutation on every gated file, in batches; control run first; type-hint mutants left out up front
- [x] 7. Lint — 2 warnings in the gated files with ruff 0.17.6's default rules (`stage0/07-lint.txt`)
- [x] 8. Requirement links — 19 of 138 test units name an ID; 9 of 47 requirements have a test (`stage0/08-requirement-links.txt`)
- [ ] 9. Every step timed
- [ ] Stage 0 report written; then stop

## Evidence
Raw outputs of each step are in `backend/gate/stage0/` (committed). Mutation session databases stay in the scratch area (not committed).

## Running jobs
Mutation (step 6): 5 batches in scratch copies (`stage0_mut/tree-1..4`), logs `stage0_mut/log-1..4.txt`. Departure batch done (20/20); stop_agent batches 1–3 and campus_graph running.

## Assumptions
- Gate files live under `backend/gate/` because everything the gate covers is under `backend/`.
- `docs/GATE-LOG.md` (prompt Section 3) becomes `backend/gate/GATE-LOG.md`: the repo has no `docs/`, and `docs_modules/` is Chatty's. Same columns as Section 8.
- Gated files today: `agents/stop_agent.py`, `contracts/departure.py`, `route_map/campus_graph.py` (Section 0). `simulation/` is empty since Block 2 task 1.
- ruff 0.17.6's *default* rule set is wide (UP, B, SIM, RUF, pylint, isort…), not the classic E/F set; there is no ruff config in the repo. Stage 1 should pin the rule selection in a config so the count does not move with the ruff version.
- Rule 5 ("every number from a command run in this session"): Block 1's mutation numbers are compared against, not reused; every gated file is re-run here.

## Needs the owner
- Pass marks (Section 0A): choose between the two sets in the Stage 0 report.
