# Gate log — ORBIT

One row for each run worth keeping (`docs_modules/15_GATE_MASTER_PROMPT.md` Section 8).
Rows are added, never edited. Same columns in every repo.

| Date | Repo | Commit | Task | Speed | Tests | Flips | Line % | Branch % | Changed-line % | Killed / survived / timed out | Score % | Minutes | Tries to green | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-03 | ORBIT | f46e9e7 | Stage 0 baseline (measure only) | full | 217 | 0 / 10 runs | 100 | 100 | n/a | 464 / 16 / 0 (+165 type-hint, skipped) | 71.9 raw · 96.7 no hints · 100 no excluded | ~6 (mutation 4.0 wall, 13.1 batch) | n/a | 16 survivors all matched Samy's approved rows; route_map/ first mutation run, 71/71; no CI yet — reported |
| 2026-12-07 | ORBIT | 46955c1 | Stage 1 gate, clean branch | fast | 217 | 0 / 5 runs | 100 | 100 | n/a | not needed (no change) | n/a | 1.09 | 1 | --base HEAD; first green run of gate/run |
| 2026-12-07 | ORBIT | 46955c1 | Stage 1 gate, clean branch | full | 217 | 0 / 10 runs | 100 | 100 | n/a | 464 / 0 new (+16 approved) / 0 (+165 type-hint, skipped) | 71.9 raw · 96.7 no hints · 100 no excluded | 6.18 | 1 | lines 247 / branches 72 now include config/ |
| 2026-12-07 | ORBIT | 46955c1 + test-file edit | Stage 1 worst-case fast timing (scratch, never pushed) | fast | 217 | 0 / 5 runs | 100 | 100 | n/a | 464 / 0 new (+16 approved) / 0 | 71.9 raw · 96.7 no hints · 100 no excluded | 5.57 | 1 | a test-file change mutates every gated file; inside the 10-min limit |
| 2026-12-07 | ORBIT | e842fe4 (CI merge 6560bb8) | Stage 2: PR #1, gate → main (CI, 4 cores) | full | 217 | 0 / 10 runs | 100 | 100 | 100 (20 lines) | 464 / 0 new (+16 approved) / 0 | 71.9 raw · 96.7 no hints · 100 no excluded | 4.17 | n/a | integrity red by design (8 gate files new vs main); all other checks green; merged by Samy as 816ecc6 |
| 2026-12-08 | ORBIT | 816ecc6 | Stage 2: clean main, manual run (CI, 4 cores) | fast | 217 | 0 / 5 runs | 100 | 100 | n/a | not needed (no change) | n/a | 0.92 | 1 | workflow_dispatch |
| 2026-12-08 | ORBIT | 816ecc6 | Stage 2: clean main, manual run (CI, 4 cores) | full | 217 | 0 / 10 runs | 100 | 100 | n/a | 464 / 0 new (+16 approved) / 0 | 71.9 raw · 96.7 no hints · 100 no excluded | 7.05 | 1 | mutation 333 s on this runner (199–248 s on earlier runs) |
| 2026-12-08 | ORBIT | 4630a72 | Stage 2: PR #2, docs v13 (CI) | fast | 217 | 0 / 5 runs | 100 | 100 | n/a | not needed (docs only) | n/a | 0.79 | 1 | first ordinary PR through the gate; left open for Samy |
| 2026-12-08 | ORBIT | 0dc2253 | Stage 2: PR #3, demo, must fail (CI) | fast | 217 | 0 / 5 runs | 98.8 | 97.3 | 25.0 (1 of 4) | not run | n/a | 0.59 | n/a | red as intended: stop_agent.py 781–783 and both branches named; merge blocked; closed unmerged |
| 2026-12-08 | ORBIT | 6b40011 | Stage 2: PR #4, demo, must pass, test-file change (CI) | fast | 217 | 0 / 5 runs | 100 | 100 | n/a | 464 / 0 new (+16 approved) / 0 | 71.9 raw · 96.7 no hints · 100 no excluded | 3.92 | 1 | the usual Stage 3 case (a test file changed → all gated files mutated); closed unmerged |
| 2026-12-09 | ORBIT | f469013 (CI merge ed3f9ee) | Stage 3 task 1: Block 2 task 2, ETA rule (PR #6) | fast | 218 | 0 / 5 runs | 100 | 100 | 100 (2 lines) | 410 / 0 new (+16 approved) / 0 (+165 type-hint, skipped) | 69.4 raw · 96.2 no hints · 100 no excluded | 5.68 local · 4.63 CI (4 cores) | 1 | update_edge_weights() and its test deleted as agreed in module 12; campus_graph.py 17/17 mutants; lines 243, branches 70 |
