# Gate progress — ORBIT

Kept per `docs_modules/15_GATE_MASTER_PROMPT.md` Section 6. Updated after every step that matters.

## Now
- **Stage:** 0 — Measure (started 3 Dec 2026)
- **Branch:** `claude/funny-knuth-w6dibj` (module 13's one-working-branch rule wins over Stage 0's "work on a new branch" — prompt rule 8)
- **Exact next action:** see the checklist below; the first unticked step

## Stage 0 checklist
- [ ] 1. Fetch; read the repo's rules, layout, tests, CI
- [ ] 2. Dev tools only (no product code, no existing tests): ruff for lint
- [ ] 3. Test suite once — count, pass/fail, time
- [ ] 4. Ten random-order runs — flips, with seeds
- [ ] 5. Line and branch coverage per gated file
- [ ] 6. Mutation on every gated file, in batches; control run first; type-hint mutants left out up front
- [ ] 7. Lint warnings counted
- [ ] 8. Requirement links counted; requirements with no test listed
- [ ] 9. Every step timed
- [ ] Stage 0 report written; then stop

## Evidence
Raw outputs of each step are in `backend/gate/stage0/` (committed). Mutation session databases stay in the scratch area (not committed).

## Running jobs
(none)

## Assumptions
- Gate files live under `backend/gate/` because everything the gate covers is under `backend/`.
- `docs/GATE-LOG.md` (prompt Section 3) becomes `backend/gate/GATE-LOG.md`: the repo has no `docs/`, and `docs_modules/` is Chatty's. Same columns as Section 8.
- Gated files today: `agents/stop_agent.py`, `contracts/departure.py`, `route_map/campus_graph.py` (Section 0). `simulation/` is empty since Block 2 task 1.
- Rule 5 ("every number from a command run in this session"): Block 1's mutation numbers are compared against, not reused; every gated file is re-run here.

## Needs the owner
- Pass marks (Section 0A): choose between the two sets in the Stage 0 report.
