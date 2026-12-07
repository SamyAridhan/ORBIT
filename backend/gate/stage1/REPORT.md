# Gate Stage 1 — report (7 Dec 2026)

Branch `claude/funny-knuth-w6dibj`. Built per `docs_modules/15_GATE_MASTER_PROMPT.md` Section 4 with
Samy's pass marks (Set B with two changes, v11 reply). All numbers below are from commands run this
session; raw output is in this folder.

## What was built

| File | What it is |
|---|---|
| `ruff.toml` (`888ef7e`) | The effective lint rule set written down: ruff 0.17.6's own defaults (all 407 codes listed). There was no ruff config anywhere (no `pyproject`, no user config, no env vars), so the Stage 0 count came from ruff's built-in defaults. The Stage 0 label "E4, E7, E9, F" was wrong. |
| lint fix (`d3c8785`) | The 2 warnings (UP035, I001) fixed, imports only. |
| `gate/gate.toml` | Samy's pass marks, the gated paths, the protected gate files, the mutation command. |
| `gate/baseline.json` | The numbers the gate never goes below (Stage 0 plus `config/`, re-measured here). |
| `gate/run fast` / `gate/run full` | One command; prints a table, writes `gate/out/gate-report.json` (not committed), exits 0 pass / 1 fail / 2 gate error. Fast stops at the first red check; full runs all seven. |

**The seven checks, in order:**
1. **integrity**: a protected gate file changed, or an added line carries a skip / xfail / no-cover / noqa / seed-pinning marker not quoted in `exclusions.md`.
2. **lint**: ruff with `ruff.toml`; at most 0 warnings.
3. **tests**: one fixed-order run under branch coverage; all must pass.
4. **flaky**: the suite run again in 5 (fast) or 10 (full) random orders, with fresh seeds that are recorded. A test whose result differs from another run is a flip, and so is a test missing from any run. A Hypothesis failure is reported with its falsifying example as a found bug. The seed is never pinned in the normal run.
5. **coverage**: changed executable lines are 100% covered; branch coverage is at least 100% and at least the baseline; line coverage is at least the baseline.
6. **mutation**: cosmic-ray, scored after the approved exclusions. It mutates the changed gated files, or **every gated file when a test file changed** (point (a)). Each file is mutated in its own copy, with an unmutated control first and a check after the run that the source was left unmutated. The run is split into parallel batches, and the report gives all three numbers.
7. **requirement**: every new test names a TC / requirement ID or says `no requirement: <why>`. Those tests are listed. Existing tests are counted, never failed.

## (c) Lint rules, fix, and stop_agent re-run

Nothing moved after the lint fix. I ran full cosmic-ray on `agents/stop_agent.py` in 3 batches, each with a control (exit 0) and clean source after (`c-stop-agent-mutation-after-lint-fix.txt`):
- 554 mutants were generated: 165 type-hint mutants were skipped, 373 were killed, and 16 survived.
- The 16 survivors are exactly E-01…E-15 (E-01 covers two mutants). There are 0 survivors to review.
- Scores: 67.3% raw, 95.9% with type hints left out, 100.0% after the approved exclusions.

## (d) config/

`config/thresholds.py`: 4 statements and 0 branches, 100% covered. Lint 0 (`d-config-lint-coverage.txt`). There is no mutation run on `config/`. I did not touch `api/`.

The baseline totals are 247/247 lines and 72/72 branches. Stage 0 had 242 lines; the 5 new statements are the 4 in `config/` and 1 from the lint fix, which split one import into two.

## Clean runs on the gate commit `46955c1`

| Speed | Result | Minutes | Detail |
|---|---|---|---|
| fast, nothing changed | PASS | 1.09 | 217 passed; 5 random orders, 0 flips; branch 100%; mutation not needed |
| full | PASS | 6.18 | 10 random orders, 0 flips; mutation on 3 files: 464 killed, 0 new survivors, 0 timed out. Scores: 100% after exclusions, 96.7% without type hints, 71.9% raw (`full-gate-clean.txt`) |
| fast, worst case (a test-file change, so every gated file is mutated) | PASS | 5.57 | within the 10-minute limit |

## Sabotage table

I ran these on the local branch `scratch/gate-sabotage`, made from `46955c1`. It was never pushed and was deleted afterwards. Each sabotage was its own working-tree change, run with `gate/run fast --base 46955c1` and then undone. Full output is in `sabotage-runs.txt`.

| # | What was broken | Check that went red | What the gate said | Exit |
|---|---|---|---|---|
| 1 | Make one test fail (expected id changed) | **tests** | 216 passed, 1 failed: `assert 'E3-0730' == 'E1-0720'` | 1 |
| 2 | Delete `test_empty_token_raises` | **coverage** | branch 98.6%: `agents/stop_agent.py:465` branch 465→466 never taken | 1 |
| 3 | Remove the assertion, keep the test (`test_a_bus_with_room_recorded_first_does_not_stop_the_search`) | **mutation** | 1 new survivor `stop_agent.py:424 ReplaceContinueWithBreak` and 99.8% after exclusions. A test-only change ran mutation on all 3 files, as point (a) requires. | 1 |
| 4 | Add a test that passes only in file order | **flaky** | `test_runs_first`: fixed order pass, 4 of 5 random seeds fail (seeds listed) | 1 |
| 5 | Add `@pytest.mark.skip` to a test | **integrity** | new marker at `tests/test_stop_agent.py:1431` | 1 |
| 6 | Lower `branch_coverage_min` to 90 in `gate.toml` | **integrity** | gate file changed: `gate/gate.toml` | 1 |
| 7 *(extra)* | Add an unused import | **lint** | `F401 os imported but unused` at `stop_agent.py:46` | 1 |
| 8 *(extra)* | Add a new test with no ID | **requirement** | `test_sabotage_names_nothing` names no TC or requirement ID | 1 |

Every check went red on its own sabotage. Gate fixes needed during sabotage: none. The only fixes to the gate before it ran were path handling (git now runs from the repo root, so paths are repo-relative) and 3 lint findings in `gate/run` itself.

## Notes and open points

- **The integrity base during bootstrap.** Against `origin/main`, the default base in `gate.toml`, every gate file shows as changed until this branch is merged, so integrity is red there. Locally I ran with `--base HEAD` or `--base 46955c1`. In Stage 2, CI should compare against the pull request's target branch, and the first PR that brings the gate in needs Samy's approval for that reason.
- **Fixed seed in mutation only.** The mutation command keeps `--hypothesis-seed=0` so every mutant faces the same examples. This is in `gate.toml`, not in the normal run (point (b)). Integrity does not scan `gate/`, because the gate files are protected as a whole.
- **Requirement links stand at 19 of 138 test units** naming an ID. These are counted, not failed.
- **Changed-line coverage was not exercised by a source-change sabotage.** None of the six required cases changes a covered source line; all of them show "n/a". The code path is in place.

## TurnedAway's `str` mixin (Section 4 question)

The `str` mixin on `TurnedAway` was not deliberate, and it was not added for MQTT:
- It came in with Block 1 Task 6 (`03c0846`, 13 Nov), copying the pattern `SignalStatus` and `SignalType` used then. MQTT publishing is Block 5 and did not exist yet.
- `DepartureSnapshot.to_dict` already publishes `turned_people_away.value`, and nothing compares a `TurnedAway` with a raw string. The tests use `is`.
- `3a59c73` deliberately left it in place: when `SignalStatus` and `SignalType` became plain Enums, that commit noted `TurnedAway` as out of scope.

**Recommendation:** make it a plain `Enum` in a later task, for example when the Bus Agent starts producing `DepartureFacts` (Block 3). That would be its own commit with a mutation re-run of `contracts/departure.py`. I did not change it in Stage 1.
