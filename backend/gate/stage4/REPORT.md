# Stage 4, part 1: measurements and proposals (22 Dec 2026)

Closing Block 2. This part only measures. **No gate file, no code and no test was changed.** The
baseline, the exclusions and `gate/run` change in part 2, after Samy's yes.

Everything here was run in this session on `main` at `a82beec` (cloud machine, Linux, 4 cores,
Python 3.11.18) unless a line says otherwise. Raw output is in `raw/`, the scripts in `scripts/`
(saved as `.txt` so nothing runs them by accident).

## What Samy has to decide

| # | Decision | Recommendation |
|---|---|---|
| 1 | New baseline (section 3) | Yes |
| 2 | E-13: remove the row (section 4) | Yes |
| 3 | E-14: its written reason is not exact (section 4) | Add one test that kills it, and remove the row |
| 4 | E-01 to E-12, E-15 and E-HINT | Keep as they are |
| 5 | Gate time (section 5) | Take A, B2, D, E, G and H. Don't take C |
| 6 | Hypothesis draws the same examples on every CI run (section 2.3) | Fix in part 2: one option in `gate/run` |
| 7 | The R13 test doesn't cover calls with a direction (section 2.1) | Extend it in part 2 |
| 8 | The file loaders miss some mistakes (section 2.4) | Fix the four silent ones first, as a small task before Block 3 |
| 9 | What a student with an unknown direction is told (section 2.5) | Decide now for Blocks 5 and 6: no arrival time |

## 1. The full gate on `main`

`gate/run full`: **PASS, 12.25 min.** (`raw/full-gate-main.txt`)

| Check | Result |
|---|---|
| Lint | 0 warnings |
| Tests | 633 passed, 0 skipped |
| Flaky | 10 random orders, 0 flips |
| Coverage | 846 of 846 lines, 298 of 298 branches |
| Mutation | 1537 killed, 0 new survivors, 15 approved, 0 timed out, 429 type-hint, 0 incompetent = 1981 generated |
| Requirement link | 219 of 332 tests name an ID, 3 say "no requirement" |

| File | Killed | Approved | Type-hint | Generated |
|---|---|---|---|---|
| `agents/stop_agent.py` | 432 | 15 | 253 | 700 |
| `contracts/departure.py` | 21 | 0 | 0 | 21 |
| `demand/schedule_model.py` | 248 | 0 | 22 | 270 |
| `route_map/campus_graph.py` | 297 | 0 | 110 | 407 |
| `route_map/fleet.py` | 181 | 0 | 0 | 181 |
| `route_map/timetable.py` | 358 | 0 | 44 | 402 |

CI gave the same counts for every file on [PR #17](https://github.com/SamyAridhan/ORBIT/pull/17)
(`038d141`, full, 13.09 min, red on integrity only, as designed; `raw/ci-pr17-run-50945342092.txt`).
The weekly run on `main` (20 Dec, `3f98d2b`, before `demand/`) passed in 13.4 min
(`raw/ci-weekly-run-50684308100.txt`).

## 2. Testing Session

### 2.1 `test_r13_eta_never_depends_on_any_queue`

What it says is still true, but **only for calls without a direction**. I changed `get_eta` in a
scratch copy so it used the queue-adjusted time whenever a direction was given. All 633 tests still
passed. The TC159 test does pass a direction, but never puts queues on the map.

The shipped code is correct; the net under it has a hole. The same test with a direction added
passes on the shipped code and fails on the sabotage (`raw/sabotage-eta-direction.txt`).

### 2.2 Test cases

Every one has a test. Two notes: TC136 has the gap above, and TC141 checks less than `01` says.

| Test case | Checked by | Less than `01`? |
|---|---|---|
| TC136 | `test_tc136_a_growing_queue_never_shortens_the_arrival_time`, and the R13 property | Not with a direction (2.1) |
| TC137 | `test_tc137_an_e2_bus_calls_at_jalan_amal_not_n24`, `..._returns_via_jalan_amal`, `..._bus_path_wins_over_a_shorter_path`, `test_tc137_which_bus_runs_which_path`, and a property | No |
| TC141 | `test_tc141_a_new_scheduled_bus_appears`, `..._a_new_spare_appears` | **Yes:** only that the fleet file loads it. The Bus Agent half waits for Block 3 |
| TC157 | `test_tc157_one_stop_two_directions_two_books` and others | No |
| TC158 | `test_tc158_a_full_bus_going_home_leaves_ben_behind_not_aina` and others | No |
| TC159 | `test_tc159_an_e2_going_home_has_no_eta_for_klg_outbound`, a property, and others | No |
| TC160 | `test_tc160_direction_unknown...`, `..._never_confirms_an_overflow`, `test_tc160_unknown_direction_gives_none` | Stop Agent half only; the Coordinator is Block 4 |
| TC108 | `test_tc108_expected_is_none_at_cp_and_jalan_amal_even_if_supplied`, and the TC108 tests in `test_demand.py` | Both halves are tested, separately; they are joined in Block 5 |

### 2.3 On CI, the random examples are never random

Hypothesis notices it is on a CI machine and switches to a fixed set of examples. With `CI=true`,
three different seeds drew identical examples; without it, all differed (`raw/ci-profile.txt`).
So on CI the flaky check changes the order of the tests but not the examples, although `15`
Section 0B says random-order runs vary both. Local runs do vary them.

**Proposed fix:** `gate/run` passes `--hypothesis-profile=default` in the random-order runs. Tried
with `CI=true`: the examples vary again. The mutation runs keep a fixed seed, as `15` wants. The
cost: a CI run may now find a real rare bug on a change that didn't cause it. That is the purpose of
the check. (Hypothesis's 200 ms limit per example also comes back with that profile, so part 2 must
check that a slow CI machine doesn't trip it.)

### 2.4 The loaders

I tried 12 kinds of wrong value (missing, misspelt, a number for text, and so on) in every kind of place in each file. "Crash" means it stops, but with a
Python error that doesn't say which entry is wrong. Many "loaded" ones are fine, because the value
was allowed.

| File | Listed clearly | Crash | Loaded |
|---|---|---|---|
| Timetable | 77 | 172 | 30 |
| Fleet | 129 | 118 | 28 |
| Class schedule | 193 | 105 | 18 |
| Routes | 43 | 130 | 39 |

**The four that matter most load silently and change behaviour** (`raw/probes.txt`):

1. **Timetable, a misspelt section name** (`no_servce`). The Friday no-service rule disappears and a 12:45 Friday departure is accepted. Spelt correctly, it is refused.
2. **Routes, `calls_at` misspelt.** An E5 now gets an arrival time of 3 min at KLG, where it never stops.
3. **Routes, a travel time of −3.** Loads with no warning; the arrival time is −3 min.
4. **Timetable, the same bus listed twice.** The last entry wins; E1 can end up with no departures.

Smaller ones:

- **Timetable:** a run with no times loads. `effective_from` is never checked. A badly written time stops at once without naming the bus and hides the other mistakes, though the loader promises to list them all.
- **Routes:** a segment listed twice, the last wins. A misspelt stop in a path is caught only when the timetable loads.
- **Fleet:** a bus with an empty or missing name loads. `seats_default` of −5 loads if every bus gives its own seats. A peak on no days loads. A spare with no waiting spot gives no warning.
- **Class schedule:** a 23:30 lecture's going-home window falls after midnight and never matches. No such lecture exists today.

The shipped files have none of these mistakes.

### 2.5 `direction_of` and `get_eta`

- **"Unknown" turns into "any direction".** For a student whose direction is unknown, the direction is `None`. Passed to `get_eta`, `None` means "any direction", so a student at KLG gets 9 min from an E2 going home. Nothing does this yet, but Blocks 5 and 6 will join the two. I recommend no arrival time when the direction is unknown.
- **Weekend stretches with a weekday path** (or the reverse) give a wrong answer or an `IndexError`. Nothing checks that they belong together. Worth a guard when Block 3 calls it.
- `direction_of("CP", ...)` in capitals is "unknown", while `produces_expected` accepts capitals.

## 3. Proposed baseline

The full file is `baseline-proposed.json`.

| | Now | Proposed |
|---|---|---|
| Tests | 217 | 633 |
| Lines | 247, 100% | 846, 100% |
| Branches | 72, 100% | 298, 100% |
| Files under mutation | 3 | 6 (adds `demand/schedule_model.py`, `fleet.py`, `timetable.py`) |
| Score after exclusions, every file | 100% | 100% |
| Tests naming a requirement | 138 | 219 |

`demand/` and `config/` are in the coverage scope, `demand/` in the mutation scope. `config/` has no
code to mutate.

**Two raw scores go down:** `stop_agent.py` 67.3 → 61.7 and `campus_graph.py` 100 → 73.0. The raw
score counts type-hint mutants as misses, and there are now more type hints (165 → 253, 0 → 110). No
real check got weaker: without hints they are 95.9 → 96.6 and 100 → 100. The gate doesn't compare
raw scores, so nothing it enforces goes down.

If E-14 goes too, `stop_agent.py` becomes 433 killed, 14 approved.

## 4. Exclusions

I matched every row to the surviving mutants of today's run: 15 survivors, each matched by exactly
one row. Only E-13 matches nothing.

| Row | Matches | Reason still holds? | Proposal |
|---|---|---|---|
| E-01 to E-07 | yes | Yes. Plain enums, one object per value | keep |
| E-08, E-10, E-12 | yes | Yes. Same book or an equal copy, and nothing checks which | keep; re-check in Block 5 |
| E-09, E-11 | yes | Yes. The kept list is never longer | keep |
| **E-13** | **no** | **No.** In 768 of 15,360 tries the mutant accepted `waiting_app = -1` | **remove** |
| **E-14** | yes | **Not exactly**, see below | **kill it with a test, then remove** |
| E-15 | yes | Yes. Both state machines check the rule it relies on | keep |
| E-HINT | 429 mutants | Yes, in all six files | keep; re-check in Block 6 |

**E-14.** I tried to break it with 15,360 calls (`raw/e14.txt`). It never lets a bad number through.
But the row says "raises the same ValueError", and in 3,456 calls the message differs: "queue_count
must be non-negative" instead of "estimated_total must be non-negative". So a test can tell them
apart. One short test kills it (`raw/e14-kill.txt`). The other choice is to keep the row and correct
its reason.

**E-HINT.** I replaced every type hint in all six files, dataclass fields included, with `1 / 0`.
All 633 tests still passed, so nothing evaluates them. As a control, the same edit without the
`from __future__` line fails at once (`raw/hints-all.txt`). Dataclass fields produce no mutants, so
the row covers function signatures only.

**The text under the table** would read:

- E-13 removed: 14 rows, 15 mutants; with today's 429 type-hint mutants, 444 left out.
- E-13 and E-14 removed: 13 rows, 14 mutants; 443 left out.

The "181 Samy approved" was the Block 1 number (165 + 16) and should be labelled that way.

## 5. Gate time

Measured on PR #17's change (`e43a098` → `a82beec`), mutation step only. The other checks add
about 1.2 min. **In every run, every mutant's verdict was the same as today's.**

| Run | Mutation step | With the other checks (estimate) |
|---|---|---|
| Today | 11.8 min | ~13 min |
| B2 | 11.6 min | ~12.8 min |
| A | 12.4 min (no gain here, only noise) | ~13.6 min |
| **B2 + D + E + G + H** | **7.2 min** | **~8.4 min** |
| the same + A + C | 6.0 min | ~7.2 min |

Each run was done once, so differences of about 5% are noise. D and H were also timed on
`stop_agent.py` alone: 1090 → 845 core-seconds with D, then 773 with H.
(`raw/gate-time-options.txt`)

| Option | What it does | What it could miss | Pick? |
|---|---|---|---|
| **A** | Moves the small rule out of `schedule_model.py`, so a Stop Agent change stops pulling in `demand/` and the timetable | Nothing found. It is a code move, so it needs its own green gate run | **Yes.** No gain on PR #17, but a change to `test_stop_agent.py` alone would mutate 3 files with mutants, not 5: about a third less work (estimate) |
| **B** | Runs a file's own-named test file first | Nothing: same tests, new order. As written it helps little, because three of the files have no test file of that exact name | **Yes, as B2:** pick by shared words in the name (`campus_graph` → `test_graph`) |
| **C** | Only *changed* test files count; new ones don't | **A real hole**, see below | **No** |
| **D** | Runs the two slow state machines last | Nothing, if the gate still checks that the same tests are collected. It needs a small plugin | **Yes**, the largest gain on `stop_agent.py` |
| **E** (mine) | Runs the closest test file alone first; if it passes, runs today's full command | Nothing: a survivor always faces the full command | **Yes** |
| **G** (mine) | Runs the unbroken controls side by side | Nothing | **Yes** |
| **H** (mine) | In mutation runs only, Hypothesis stops at the first failure instead of searching for the simplest one | Nothing: same examples, and the verdict is already "killed" | **Yes** |

**Why not C.** The reasoning is "a new test file can't weaken an old test". It can. Pytest loads all
the test files in one process, so code at the top of a new file can change the tools the old tests
use. I wrote one that makes `pytest.raises` accept "nothing was raised". All 634 tests passed
(`raw/option-c-sabotage.txt`):

- **Today's rule:** red, 3 new survivors in `departure.py`.
- **Option C:** green, nothing mutated.

C with A saves about 1.2 min on PR #17. That isn't worth it.

**Today's rule has a smaller form of the same hole.** If that new file imports none of our code, the
fast gate mutates nothing and passes. The full gate mutates every file whatever changed, so the
weekly run would catch it, up to a week later. I propose no change now; it is worth knowing.

## 6. Log summary

`LOG-SUMMARY.md`, one page.

## What I did not do

- The picks **A + B2 + D + E + G + H** were not timed as one set. On PR #17, A mutates the same files, so I expect the 7.2 min above.
- None of the options was timed on CI or on Windows. CI's mutation step for this change took 11.8 min, close to this machine.
- The options were tried in a scratch copy of `gate/run`, not in a form ready to merge.
- The loader tables count wrong values one at a time. Two mistakes together were tried only in the named examples.
