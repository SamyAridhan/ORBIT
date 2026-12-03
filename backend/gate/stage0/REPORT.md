# Gate Stage 0 report — ORBIT (3 Dec 2026)

**Stage 0 (Measure) is finished.** Nothing the product does was changed. Branch
`claude/funny-knuth-w6dibj` (module 13's one-working-branch rule wins over Stage 0's "work on a
new branch" — prompt rule 8). Product code measured: `f46e9e7`. Machine: Linux, Python 3.11.18,
4 cores. Every number below is **reported** (measured in this session; no CI exists yet to
confirm it). Raw command output: the numbered files beside this one.

## Baseline table

| # | Check | Result | Command | Time |
|---|---|---|---|---|
| 3 | Tests | 217 passed, 0 failed | `venv/bin/python -m pytest -q -p no:randomly` (`03`) | 6.5 s |
| 4 | Flaky | 0 flips in 10 random-order runs (seeds 101–110), every test in every run | pytest-randomly + JUnit compare (`04`) | 69.4 s |
| 5 | Line coverage | 242/242 = 100% (each of the 3 files 100%) | `coverage run --branch --source=agents,contracts,route_map -m pytest` (`05`) | 16.5 s |
| 5 | Branch coverage | 72/72 = 100% (each file 100%) | same | — |
| 6 | Mutation, raw | 464/645 = **71.9%** (type-hint mutants counted as not killed) | cosmic-ray 8.9.0 + `tools/cr_triage.py` (`06`) | 4.0 min wall (4 batches side by side); 13.1 min of batch time |
| 6 | Mutation, no type hints | 464/480 = **96.7%** | same | — |
| 6 | Mutation, no approved exclusions | 464/464 = **100%** (16 survivors, all matched to Samy's approved rows E-01…E-15; 0 new) | same | — |
| 6 | Timed out / incompetent | 0 / 0 | same | — |
| 7 | Lint | **2 warnings** in gated files (`I001`, `UP035`, both in `stop_agent.py`, both auto-fixable) with ruff 0.17.6's default rules | `ruff check agents contracts route_map` (`07`) | 0.2 s |
| 8 | Requirement link | 19 of 138 test units name a TC or requirement ID; 9 of 47 requirements have a test | `req_links.py` (`08`) | 1.3 s |

Score formula (prompt Section 5, ORBIT's three numbers from Section 0B): killed (plus timed out,
none here) divided by: every mutant / every mutant minus type-hint mutants / that minus approved
exclusions. Computed from cosmic-ray's raw results, never from `cr-report`.

## Mutation by file (the "five weakest" — there are only three gated files)

| File | Generated | Killed | Type hints | Approved survivors | New survivors | No hints | No excluded |
|---|---|---|---|---|---|---|---|
| `agents/stop_agent.py` | 554 | 373 | 165 | 16 | 0 | 95.9% | 100% |
| `contracts/departure.py` | 20 | 20 | 0 | 0 | 0 | 100% | 100% |
| `route_map/campus_graph.py` | 71 | 71 | 0 | 0 | 0 | 100% | 100% |

`route_map/` had never been mutation-tested; all 71 mutants were killed.

## Flaky tests
None. 217 tests, 10 orders, no flips. The mutation numbers can be trusted.

## What I could not measure, and why
- **CI:** none exists (`.github/workflows` absent). Every number is "reported" until CI reproduces it (Stage 2).
- **Samy's machine** (Windows, Python 3.12.10): every number here is from the Linux container on 3.11.18.
- **Coverage on changed lines:** needs a change to measure against; the tooling comes in Stage 1. Today every gated line is covered, so any change starts from 100%.
- **Types:** no type checker was measured. mypy or pyright could be added later; not proposed here.

## Things found while measuring (no product change made)
1. **cosmic-ray counts a skipped mutant as "killed"** in its own report (`WorkResult.is_killed` is "anything but survived"). The gate must take its numbers from the raw results, as `tools/cr_triage.py` now does.
2. **ruff 0.17.6's default rule set is wide** (UP, B, SIM, RUF, pylint, isort…) and there is no ruff config in the repo, so the count would move with the ruff version. Stage 1 should pin the rule selection in a config file.
3. **The gate's own folder:** Section 0 says the gate covers "everything under `backend/` except `simulation/`, `tests/`, `tools/`, `venv/`". `backend/gate/` now exists and should be on that list too.
4. **`ruff format --check`:** 2 of the 3 gated files would be reformatted. Information only.
5. **Requirement links:** every Block 1 test case (TC101–TC110, TC142, TC143, TC150–TC156 that belong to Block 1) is named by at least one test. The 13 Block 0 graph tests name none; the 38 requirements with no test belong to blocks not built yet.

## Two sets of pass marks (Samy chooses)

**Set A — "hold the line"** (nothing may get worse than today):

| Check | Pass mark | In one line |
|---|---|---|
| Tests | all pass | Every test must pass. |
| Flaky | 0 flips in 3 runs (fast) / 10 runs (full) | Run the tests in 3 random orders (10 in the full gate); every test must give the same answer each time. |
| Coverage on changed lines | 100% | Every line a change adds or edits must be run by at least one test. (Today every line is.) |
| Branch coverage on gated files | 100%, never lower | Every if/else in the gated code must have both sides tested. (Today all 72 are.) |
| Mutation on changed files | 100% after approved exclusions | When the tool breaks the changed code on purpose, a test must notice — unless Samy has approved that break as harmless. (Today: 464 of 464.) |
| Lint | no new warnings (today: 2) | A change may not add a lint warning; the 2 that exist today may stay. |
| Requirement link | counted and reported, not enforced | The gate shows how many new tests name a requirement, but doesn't fail on it. |
| Tries before stopping | 5 | After 5 red gate runs on one task, the agent stops and reports. |

**Set B — "one step up"** (Set A, plus):

| Check | Pass mark | In one line |
|---|---|---|
| Flaky | 0 flips in 5 runs (fast) / 10 (full) | Five random orders in every fast gate instead of three (about 15 s more). |
| Lint | 0 warnings, rule set pinned in a config file | Fix the 2 existing warnings (both automatic, imports only) and allow none after that. |
| Requirement link | every new test names a TC or requirement ID | A test added from now on must say which test case or requirement it checks. |

Coverage and mutation can't go higher than today's 100%, so Set B raises the other three.

## What fits in the fast gate (10 minutes)
- Lint 0.2 s, tests 6.5 s, 3 random orders ~21 s (5 orders ~35 s), coverage 16.5 s, requirement-link scan 1.3 s: **under 1 minute together.**
- Mutation on the **changed lines only** (cosmic-ray's `cr-filter-git` against the base branch): a few mutants per small change, so seconds to a couple of minutes.
- Worst case, a change touching all of `stop_agent.py`: 389 mutants, about 4 minutes with 3–4 batches side by side.
- So the fast gate fits inside 10 minutes. The full gate (10 random orders, every gated file mutated) took about 6 minutes of wall time here.

## Suggested next stage
Stage 1 (build the gate on this machine), once Samy has chosen Set A or Set B. Not started.
