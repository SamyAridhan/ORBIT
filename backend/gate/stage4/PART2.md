# Stage 4, part 2: the gate change (22 Dec 2026)

Samy approved all nine recommendations in `REPORT.md`. This is decisions 1 to 7. Decision 8 (the
four silent loader mistakes) is its own small task before Block 3. Decision 9 (unknown direction:
no arrival time) is for Blocks 5 and 6; nothing to build now.

## What changed

**Code and tests**
- `produces_expected` and `NO_EXPECTED_STOP_IDS` moved, unchanged, to `demand/expected_rule.py` (option A).
- New test: a negative `estimated_total` is refused by name. It replaces row E-14.
- New property test: R13 also holds for calls with a direction. It fails on the sabotage from `REPORT.md` 2.1.

**Gate**
- `tools/gate_pytest.py` (new, on the protected list): options D, E and H, and the CI fix.
- `gate/run`: options B2 and G; the random-order runs use the new CI-proof setting.
- `gate/exclusions.md`: rows E-13 and E-14 removed, with a note on why; the counts corrected (13 rows, 14 mutants; 443 left out with the type hints).
- `gate/baseline.json`: the approved numbers, plus the two new tests: 635 tests, 848 lines, 298 branches; `stop_agent.py` 433 killed, 14 approved.

No pass mark changed.

## Proof

**Same verdicts.** The old and the new gate, both `full`, on the same code. Every file has the same
counts: 1538 killed, 0 new survivors, 14 approved, 429 type-hint, 1981 generated
(`raw/part2-old-gate.txt`, `raw/part2-new-gate.txt`).

**Time** (this machine, 4 cores, one run each)

| | Before | After |
|---|---|---|
| Full gate | 12.25 min | 9.76 min |
| Its mutation step | 10.7 min | 7.8 min |
| Fast gate, only `test_stop_agent.py` changed | not measured | 6.0 min |

"Before" is this morning's run on `main`. The old gate on the new code took 16.5 min, but other work
was running beside it, so that number is not a fair comparison.

**It still goes red**

| Broken on purpose | Result |
|---|---|
| The new E-14 test deleted | Red on mutation, at exactly that line |
| A test that fails only in the mutation copies | Red: the unbroken control stops the run |
| With `CI=true`, a rare bug that Hypothesis's fixed CI examples miss | **Old gate: PASS. New gate: red** on flaky |

(`raw/part2-sabotage.txt`, `raw/part2-sabotage-ci.txt`, `raw/part2-ci-profile.txt`)

## Worth knowing

- In random-order and mutation runs, Hypothesis has no time limit per example, so a slow machine can't turn them red. That was already so on CI. It is new on a laptop.
- In mutation runs no failing example is remembered from one mutant to the next. Also already so on CI.
- CI may now go red on a rare bug that the change at hand didn't cause. That is a real bug, found late.

## Found on the way, fixed (Samy, 22 Dec 2026)

The flaky check should call a failing Hypothesis test "a found bug" and show its example. It looked
for the words "Falsifying example", but the installed Hypothesis writes "Failing test case", so it
went red without the example. It now accepts both wordings. Tried with a planted bug, before and
after (`raw/part2-example-fix.txt`).

## On CI

The first CI run ([PR #19](https://github.com/SamyAridhan/ORBIT/pull/19), `9f9c948`) was red on
integrity only, with the same counts for every file, but took 13.75 min: **no speed-up seen on CI
yet.** That machine looks about 1.6 times slower than the one PR #17 had: tests 23.2 s against 15.0,
random orders 98.2 s against 59.5, requirement check 4.0 s against 2.4. At equal speed the mutation
step (11.7 min) would be about 7.5 min, an estimate. (`raw/ci-pr19-run-51007568376.txt`)

## For Chatty: module 15 is now behind on

- Section 0B: the mutation run no longer simplifies failing examples, and runs the closest test file alone first.
- The protected list: `tools/gate_pytest.py`.
- The exclusion counts: 13 rows, 14 mutants.
