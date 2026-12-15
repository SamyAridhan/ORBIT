# Gate log — ORBIT

One row for each run worth keeping (`docs_modules/15_GATE_MASTER_PROMPT.md` Section 8).
Rows are added, never edited. Same columns in every repo.

| Date | Repo | Commit | Task | Speed | Tests | Flips | Line % | Branch % | Changed-line % | Killed / survived / timed out | Score % | Minutes | Tries to green | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-03 | ORBIT | f46e9e7 | Stage 0 baseline (measure only) | full | 217 | 0 / 10 runs | 100 | 100 | n/a | 464 / 16 / 0 (+165 type-hint, skipped) | 71.9 raw · 96.7 no hints · 100 no excluded | ~6 (mutation 4.0 wall, 13.1 batch) | n/a | 16 survivors all matched Samy's approved rows; route_map/ first mutation run, 71/71; no CI yet — reported |
| 2026-12-07 | ORBIT | 46955c1 | Stage 1 gate, clean branch | fast | 217 | 0 / 5 runs | 100 | 100 | n/a | not needed (no change) | n/a | 1.09 | 1 | --base HEAD; first green run of gate/run |
| 2026-12-07 | ORBIT | 46955c1 | Stage 1 gate, clean branch | full | 217 | 0 / 10 runs | 100 | 100 | n/a | 464 / 0 new (+16 approved) / 0 (+165 type-hint, skipped) | 71.9 raw · 96.7 no hints · 100 no excluded | 6.18 | 1 | lines 247 / branches 72 now include config/ |
| 2026-12-07 | ORBIT | 46955c1 + test-file edit | Stage 1 worst-case fast timing (scratch, never pushed) | fast | 217 | 0 / 5 runs | 100 | 100 | n/a | 464 / 0 new (+16 approved) / 0 | 71.9 raw · 96.7 no hints · 100 no excluded | 5.57 | 1 | a test-file change mutates every gated file; inside the 10-min limit |
| 2026-12-09 | ORBIT | f469013 (CI merge ed3f9ee) | Stage 3 task 1: Block 2 task 2, ETA rule (PR #6) | fast | 218 | 0 / 5 runs | 100 | 100 | 100 (2 lines) | 410 / 0 new (+16 approved) / 0 (+165 type-hint, skipped) | 69.4 raw · 96.2 no hints · 100 no excluded | 5.68 local · 4.63 CI (4 cores) | 1 | update_edge_weights() and its test deleted as agreed in module 12; campus_graph.py 17/17 mutants; lines 243, branches 70 |
| 2026-12-15 | ORBIT | 47ead68 (gate ran on d688709, same tree; CI merge d83aa10) | Stage 3 task 2: Block 2 task 3, Bus E second path (PR #7) | fast | 229 | 0 / 5 runs | 100 | 100 | 100 (19 lines) | 475 / 0 new (+16 approved) / 0 (+176 type-hint, skipped) | 71.2 raw · 96.7 no hints · 100 no excluded | 5.36 local · 5.06 CI (4 cores) | 1 | ETA along the bus's own path (TC137); paths in config/routes.json; campus_graph.py 82/82 (+11 type-hint); lines 257, branches 78 |
