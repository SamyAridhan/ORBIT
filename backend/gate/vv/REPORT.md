# Requirement coverage and block sign-off in the gate (23 Dec 2026)

Brief: `CHATTY_TASK_GATE_VV.md`. Rules: `docs_modules/16`. Code: `gate/requirement_rules.py`, called by `gate/run`.
Local numbers: Linux, 4 cores, Python 3.11.18.

## Breaks, one at a time

Each in a fresh clone, through `python gate/run full` with a cut-down `gate.toml` (no mutation, 1 random
order). Full output: `sabotage-runs.txt`. The unbroken control is green on all seven checks.

| Break | Rule | What the requirement check said |
|---|---|---|
| New test whose only ID is `"S1"` as a bus in its body | A | new test names no TC or requirement ID ... (S1 inside the test doesn't count) |
| New test `test_tc199_...` | A | names TC199, which is in neither `01` nor `14` |
| `R17` in `14`, no row in `16` | B | R17 is in `14` but has no row in `Requirements` |
| TC135 removed from `16`'s block table | B | TC135 in `01` but in no block of `Test cases by block` |
| Current block 4, Block 3 not signed | C | the current block is 4, but Block 3 has no sign-off (and lists Block 3's 13 unnamed test cases) |
| Block 3 signed off, TC146 not named | C | Block 3 is closed, but no test names TC146 |
| TC136's tests deleted | C | Block 2 is closed, but no test names TC136 |
| New test naming TC112 | C | names TC112, due in Block 9; the current block is 3 |
| `16` deleted | E | missing, or it can't be read: without it no requirement or block can be checked |

- TC146: 13 of Block 3's test cases are unnamed today, so the clone got stand-in tests for all but TC146.
- TC136 is named by three tests, not one. All three were deleted.
- The breaks that change `16` also turn integrity red: it is now protected.

## Before and after, full gate (`before-after.txt`)

| Check | `main` 38b384b | This change c09d3bf |
|---|---|---|
| integrity | pass | **red by design**, 4 gate files |
| lint | 0 | 0 |
| tests | 933 passed | 933 passed |
| flaky | 0 flips in 10 | 0 flips in 10 |
| coverage | 100% line and branch | same |
| mutation | 2485 killed, 0 new survivors, 14 approved, 748 type-hint, of 3247 | same, per file too |
| requirement | 350 of 463 name an ID, 5.3 s | 352 of 463, 0.3 s |

No time added. The check is faster because it no longer re-splits a file for every test in it. After c09d3bf
only one message's wording changed; the "current block 4" break was run again with it.

## Tests that name an ID: 350, 346, 352

Rule A alone gives 346: six tests lose their ID and two gain one the old pattern missed (`test_tc108_...`,
`test_tc151_...`). Moving the six into the comment above gives 352. The sixth is `OnePersonOneBook`: its alias
has no ID, and it only passed on a TC103 in its body. It now names TC150, TC157 and TC160, from its section comment.
`test_no_and_unknown_stay_distinguishable` now names D1 but not TC146: the asking half of TC146 isn't built,
and naming it would count TC146 as covered when Block 3 closes.

## The rules' own tests

`python -m pytest gate/tests`: 78 pass. They sit outside `tests/`, so the gate does not run them and its
numbers don't change. They found one hole, also in the old gate: an empty `# no requirement:` was accepted.
