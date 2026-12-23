# Gate progress — ORBIT

Kept per `docs_modules/15_GATE_MASTER_PROMPT.md` Section 6. Updated after every step that matters.

## Now
- **Stage:** 4 is done. `main` is at `38b384b` (PR #22, Block 3 task 2, merged; fetch-confirmed 23 Dec 2026).
- **Task:** requirement coverage and block sign-off in the gate (`docs_modules/16`), on `claude/festive-newton-jjo9d3`.
- **Exact next action:** Samy reviews and merges with his bypass (integrity is red by design). Then Block 3 task 3, on Samy's word.

## Requirement coverage and sign-off checklist (23 Dec 2026)
- [x] Docs v30 and PR #22's CI row in their own commit
- [x] The rules in `gate/requirement_rules.py`; that file and `16` protected
- [x] Nine breaks red, the control green (`gate/vv/sabotage-runs.txt`)
- [x] Full gate before and after: the other six checks identical (`gate/vv/before-after.txt`)
- [x] `backend/CLAUDE.md`: naming IDs, no work ahead of a sign-off, who writes sign-off rows
- [ ] CI row in GATE-LOG

## Loader task checklist (22 Dec 2026)
- [x] Docs v26 in their own commit; only `00`, `02`, `03`, `12`, `15` differ from v25
- [x] `42ada01` cherry-picked from the Stage 4 session's branch
- [x] One reader for the four data files, `route_map/data_file.py`: a name listed twice is refused
- [x] Timetable: misspelt and missing names at every level, a run with no times; every problem listed with its place
- [x] `routes.json`: one checked reader (`load_routes`) behind every function that reads it
- [x] The shipped files load identically before and after (114 legs, 0 warnings, 6 buses, 13 patterns)
- [x] Gate: green on the 1st try (8.74 min)
- [x] Pull request
- [ ] CI time in GATE-LOG, report

## Stage 4 part 1 checklist (22 Dec 2026)
- [x] Docs v25 on `claude/docs-v13` (PR #2)
- [x] Full gate on `main`: green, 12.25 min
- [x] Testing Session: R13 test, TC list, the loaders, `direction_of` / `get_eta`; findings reported, nothing fixed
- [x] Proposed baseline: `gate/stage4/baseline-proposed.json` (not in force)
- [x] Exclusions: every row re-checked; E-13 and E-14 proposed for removal
- [x] Gate time: options A, B, C, D and three more measured on PR #17's change, every verdict compared
- [x] `gate/stage4/LOG-SUMMARY.md`
- [x] GATE-LOG rows; pull request; report. Stopped.
- [x] Samy's decisions: all nine approved
- [x] Part 2 built: same verdicts per file, full gate 9.76 min, sabotage red
- [x] The flaky check shows a failing Hypothesis example again (Samy, 22 Dec 2026)
- [x] Part 2 pull request (PR #19) merged by Samy (`553d1dd` on `main`, fetch-confirmed 22 Dec 2026)

## Block 2 task 7 checklist (20 Dec 2026)
- [x] `config/class_schedule.json`: 02's sketch plus Coddy's placeholders (named in its notes); `demand/schedule_model.py` loader refuses mistakes, warns on missing numbers
- [x] `produces_expected` / `NO_EXPECTED_STOP_IDS` moved to `demand/`; the Stop Agent imports it
- [x] `test_layout.py` guards `demand/`
- [x] `gate/gate.toml`: `demand` in lint, coverage and mutation (a gate file: integrity red by design)
- [x] Gate: green on the 1st try (`--base e43a098`, the gate change alone)
- [x] GATE-LOG row; pull request; report. Stopped.
- [x] CI on PR #17: red on integrity only; the full gate it then ran was green on the rest (16.14 min)
- [x] Round 2 (Chatty, 22 Dec 2026): lecture slots per day, Friday without 12:00 and 14:00; nothing peaks inside Friday 12:40-14:00; the no-service note corrected, still a proposal; wiring into the Stop Agent is Block 5 (Samy, 22 Dec 2026)

## Direction of travel checklist (18 Dec 2026)
- [x] `routes.json` `directions`: each path's outbound / return stretch; `load_directions` checks them; `DIRECTIONS` now in `campus_graph.py` (timetable and contract import it)
- [x] Timetable loader refuses a leg that crosses the turn
- [x] `direction_of` / `both_ways_pairs` / `direction_finder`: "both directions fit" on today's Bus E data: none (all 90 pairs checked); 16 pairs are direction unknown
- [x] Stop Agent book key `(stop_id, corridor_id, direction)`, unknown = `None`; `apply_signal_anywhere(direction_of=...)`; `stop_totals`; `record_departure` refuses a wrong stop, route or direction
- [x] `DepartureFacts.direction`; `get_eta(direction=, stretches=)`
- [x] TC157–TC160; the cross-book state machine covers direction books and the unknown book
- [x] Gate: try 1 red (8 survivors, killed), try 2 green, try 3 green after killing E-13 (not equivalent, on `main` too)
- [x] GATE-LOG rows; pull request; report. Stopped.
- [x] CI on PR #16: green, 11.7 min (over the 10-min fast limit; accepted by Samy, 19 Dec 2026), then 9.75 min on `f21cf5a`
- [x] Round 2 (Samy, 19 Dec 2026): T08 picks up going home, so weekday return is 7-14; timetable identical; survey: none both ways, 8 with no direction; gate green on the 1st try (8.75 min)

## UTF-8 mode and narrower mutation rule checklist (18 Dec 2026)
- [x] UTF-8 mode: `PYTHONUTF8=1` on every run `gate/run` starts; `-X utf8` on the `-I` tool runs; child output and the gate's own source and report files read as UTF-8
- [x] Fast gate: changed gated files plus every gated file a changed test file reaches (`ImportMap`, shared with `own_tests_first`; read now and in the base, so a deleted test file counts); every gated file for unknown imports, `conftest.py`, a pytest config file or any non-test file under `tests/`; renames = delete + add. Full gate unchanged. The table says why each file was mutated
- [x] Proof 1, the same verdicts: PR #13's change, old rule 5 files / 1234 generated / 6.09 min; new rule 3 files / 660 / 3.45 min; per-file counts identical
- [x] Proof 2, sabotage: remove-an-assertion red on mutation (`stop_agent.py:424`); deleting a covered test file red (coverage; with coverage held, mutation, read from the base); `conftest.py` mutates every gated file
- [x] Proof 3, CI time with a test change: 7.86 / 8.82 min (PR #13) → 4.97 min (PR #14, the same diff, closed unmerged)
- [x] Proof 4, full gate on `main`: per-file counts identical before and after, locally and on CI (PR #15)
- [x] UTF-8 simulated with a Windows-1252 locale on Linux: old gate 17 incompetent in campus_graph.py, new gate 0. A control run on Samy's Windows laptop is still open
- [x] GATE-LOG rows; report. Stopped.

## Gate speed fix checklist (17 Dec 2026)
- [x] Cause checked on this machine (4 cores, Python 3.11.18), not taken on trust: on its own, `test_stop_agent.py` takes ~7.0 s and `test_timetable.py` ~0.6 s; in alphabetical order with `-x`, every `timetable.py` mutant ran `test_departure_contract`, `test_graph`, `test_layout` and `test_stop_agent` (~9.4 s) before its own tests
- [x] Own tests first: per mutated file, the test files that import it directly, then those that reach it through another gated module, then any whose imports can't be worked out; then every other test file in the plain run's order. The file list is pytest's own collection; before any mutant runs, the gate checks the ordered command collects exactly the plain run's test ids (else error). `-x`, `-p no:randomly`, `--hypothesis-seed=0` kept
- [x] A test-file change still mutates every gated file (unchanged)
- [x] Windows (a): `{python}` in `gate.toml`'s test command is the interpreter running the gate, written with `/` because cosmic-ray splits the command with POSIX rules
- [x] Windows (b): exclusion rows match module paths written with `\` or `/` (`tools/cr_triage.py`)
- [x] Windows (c): incompetent mutants (cosmic-ray could not apply the mutant or start the tests, or had no test to run) reported apart and left out of every total; formula line `killed + timed out + survived + type-hint + incompetent = generated` in the table, and the gate errors if it does not add up
- [x] Same verdicts: full gate on `main` before and after, per-file killed / survived / approved identical, locally (before and after) and on CI (after; the before run's per-file numbers are in its artifact, which this session's network can't download — its totals match)
- [x] Time: full gate local 13.25 → 6.25 min, CI 14.68 → 5.37 min (mutation 815.6 → 268.8 s); fast with a docstring-only test change 5.08 min on CI (PR #11, closed unmerged; PR #9's same case 14.44)
- [x] Sabotage: Stage 1's remove-an-assertion (`test_stop_agent.py:1428`) still turns mutation red, same survivor (`stop_agent.py:424`); local scratch branch, never pushed
- [x] Windows (b) and (c) simulated on Linux from a real `stop_agent.py` session (no Windows machine here): 16 of 16 approved rows match with `\` either side (old: 0); two incompetent mutants counted and left out, formula adds up. It found one bug in this change (denominators), fixed in `578ced4`. A control run on Samy's Windows machine is still open
- [x] GATE-LOG rows; report. Stopped.
- [x] Chatty reviewed PR #10 (reproduced the per-file counts on 2 cores). One change asked before the merge (Samy, 17 Dec 2026): **incompetent ratchet**. On CI (`GITHUB_ACTIONS=true`) more incompetent mutants than `gate/baseline.json` `mutation.incompetent` (0) turns mutation red; a local run shows them and does not fail; `to_fix` names each one (file, line, operator, why). Simulated end to end through `gate/run` with one real mutant made incompetent: red with `GITHUB_ACTIONS=true`, shown and passing without it
- [x] Samy merged PR #10 with his bypass (`122a2de` on `main`, fetch-confirmed 17 Dec 2026)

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
