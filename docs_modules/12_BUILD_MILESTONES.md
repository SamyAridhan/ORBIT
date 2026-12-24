# Module 12 — ORBIT Build Milestones (Task-Based)
> Replanned 13 Nov 2026 around the design locked on 11 Nov 2026 (`01_AGENT_DESIGN.md`).
> Tracks the build task by task — never by date. Samy works weekends, irregularly; this file is
> what lets any session pick up exactly where the last one stopped.
> Ordinary unit tests are written with every task. A dedicated **Testing Session** (coverage,
> Hypothesis property tests, mutation run — `11_TESTING_QA_JBAGENTIC.md`) happens at the END of
> each block, not after each task.
> Load this at the start of every build session. Update it at the end (complete file, not a diff).
> **"Done" is defined by `13_GIT_PERSISTENCE_PROTOCOL.md`:** a task is complete only when its
> commit is pushed to `origin` and a fresh session can fetch it — not when a hash appears in a report.
> The block order (core first) was confirmed by Samy on 13 Nov 2026. Samy and Coddy can reorder
> tasks inside a block freely.

---

## How to use this file

- Tick a box (`[ ]` → `[x]`) only when the commit is **confirmed on `origin`**: a session has run `git fetch` and `git cat-file -t <hash>` and seen it on the working branch. A hash in a Coddy report is "reported", not "confirmed". Keep the branch name next to the hash.
- A block is not complete until its Testing Session is ticked too.
- If a session stops mid-block, leave a one-line **Status** note under that block.
- Test case numbers (TC101 …) are in `01_AGENT_DESIGN.md`. Requirement IDs (R1, S5 …) are in `14_SYSTEM_REQUIREMENTS.md`.

---

## Branches (read before touching git)

- **`main` is the truth** (`github.com/SamyAridhan/ORBIT`). It is at **`f02b013`**, Samy's merge of PR #23 (the V&V gate change, docs v30) with his bypass, confirmed by Chatty's fetch on 24 Dec 2026. Before that it was at `38b384b` (PR #22, Block 3 task 2, docs v28). Before that it was at `6002f9e` (PR #21, Block 3 task 1, docs v27). Before that it was at `9df1261` (PR #20, the loader task, docs v26). Before that it was at `95272af`, Samy's merge of PR #2 (docs v25), after PR #18 (`c539e57`) and PR #19 (`553d1dd`, Stage 4), confirmed by Chatty's fetch on 22 Dec 2026. Before that it was at `a82beec` (PR #17, Block 2 task 7, `demand/`); before it `3f98d2b` (PR #16, direction of travel). Before that it was at `94accfc`, Samy's merge of PR #15 (the gate change: UTF-8 mode and the narrower mutation rule), confirmed by Chatty's fetch on 19 Dec 2026. Before that it was at `8d0521e` (PR #13, Block 2 task 6, the fleet file), and before that `1c60ffb` (PR #12, the timetable from the official sheets). Earlier it was at **`192da07`** — Samy's merge of PR #5 (the Stage 2 report, `claude/funny-knuth-w6dibj`, now gone), confirmed by Chatty's fetch on 17 Dec 2026; before it `122a2de` (PR #10, the gate speed fix) and `9a53e68` (PR #9, Block 2 task 5); before that `92cb22c` (PR #8, task 4) and `b4a5e8e` (PR #7, task 3). Before that, `fe961c8` — his merge of PR #6 (Block 2 task 2) on 15 Dec 2026. Before that, `816ecc6` — his merge of PR #1 on 8 Dec 2026, parents `3a59c73` (Block 1) and `abc496c` (the gate, Stages 0–2, and Block 2 task 1). Both confirmed on origin by Chatty's fetch.
- **Since 8 Dec 2026, one branch per task** (module 13 §2): a new branch from `origin/main`, the gate's `fast` check green, a pull request, **Samy merges** (merge commits only). A task's box is ticked when its merge commit is on `origin/main`.
- `main` is protected by a ruleset (`15` Section 0): no direct pushes, the `fast` check required and up to date, no force pushes or deletion; Samy can bypass on a pull request.
- **GitHub deletes a task branch automatically when its pull request is merged** (Samy turned on "Automatically delete head branches", 15 Dec 2026). Nothing is lost: the merge commit keeps every commit on `main`, and the PR page can restore the branch. Never push to a branch after its pull request is merged — start the next task from `origin/main`.
- `claude/funny-knuth-w6dibj` was the single working branch from Block 0 to gate Stage 2 (now at `68a5be7`, the Stage 2 report, in PR #5). New work doesn't start there. When PR #5 is merged the branch is deleted with it; its history lives on in `main`.
- Always `git fetch origin` before trusting a local `git log`.

---

## Build resumed — 13 Nov 2026

- [x] **Coddy catch-up done.** Fetched; `709e7c9`, `2ae4c93`, `47262d8` confirmed on origin; `docs_modules/` replaced with the 13 Nov set (`132a9c9`); both `CLAUDE.md` files and `AGENTS_BACKEND.md` rewritten to the new design; catch-up brief saved in `docs_modules/` (`61f92ab`). All reported as pushed.
- Old module versions were deleted, not moved to `_retired/` — git holds them at `47262d8`, and keeping July rule text greppable is the leak Trap 12 warns about.
- **Python:** no pin in the repo. The suite has passed on 3.11.18 (Coddy's container) and 3.12.10 (Samy's local venv).
- **Module refinements of 13 Nov (afternoon)** are in `01`: three ways to know people were left behind, late "still waiting" taps, left-behind per departure, hold needs GPS, `expected` from ORBIT's own schedule model.

---

## Progress overview

| Block | Status |
|---|---|
| 0 — Environment and Bus E route map | Complete (on `main`, `8b005cc`) |
| ★ Whole-system design review | **Done** (17 Oct – 11 Nov 2026). Design locked; modules updated 13 Nov |
| 1 — Stop Agent | **Closed.** Merged to `main` at `3a59c73` (confirmed). Testing Session confirmed |
| ★ Quality gate (Stages 0–2) | **Done** (3–8 Dec 2026). The gate runs in CI on every pull request and `main` is protected. From now on every task goes through it (Stage 3) |
| 2 — Route data: both Bus E paths, timetable file, fleet file, ETA rule | **All build tasks on `main`** (`a82beec`, 22 Dec). **Closed** (23 Dec, `9df1261`): Testing Session, gate Stage 4 and the loader task all merged |
| 3 — Bus Agent: state, sources, driver answers | **In progress.** Samy's decisions are made (23 Dec); tasks 1 and 2 are on `main` (PR #21, `6002f9e`; PR #22, `38b384b`); the V&V gate change is on `main` too (PR #23, `f02b013`); Bus E's real stops are built (PR #24, waits for Samy's merge); task 3 is next |
| 4 — Coordinator I: route totals, confirmed overflow, observation mode | Not started — needs Samy's confirmation first |
| 5 — MQTT integration and fallback to the timetable | Not started |
| 6 — API and WebSocket | Not started |
| 7 — Simulator, injector and scenario library | Not started |
| 8 — Planning reports | Not started |
| 9 — Coordinator II: the spare bus | Not started |
| 10 — Holding | Not started |
| 11 — Isolation Forest flag | Not started |
| 12 — Student app and driver mode on the new flow | Not started |
| 13 — Dashboard rework | Not started |

Blocks 1–8 are the core (demand picture → live view → reports). A complete, smaller system exists at the end of Block 8 even if nothing after it is built.

---

## Block 0 — Environment and Bus E route map — COMPLETE

Infra only; no Testing Session.

- [x] FastAPI skeleton running (`backend/api/main.py`) — `3cfcf57`
- [ ] Mosquitto broker running locally — **unchecked on purpose**; a real, re-runnable broker belongs to Block 5. `paho-mqtt==2.1.0` is in `requirements.txt` (`832dea6`).
- [x] Bus E route map in NetworkX — superset `139cd3b`
- [x] `get_eta()` returns sane values for KDOJ → Cluster — `139cd3b`
- [x] Repo folder structure scaffolded

**Verified state on `main` (`8b005cc`):**
- Bus E graph: 8 nodes, 7 directed edges, no PKU, `kdse→cp = 6` placeholder, T02→T08 direct. Only the N24 path exists; the Jalan Amal path and the return leg are Block 2.
- `get_eta`: `kdoj→cluster_t08 = 26`, `kdoj→cluster_t02 = 23`, reverse = `inf`. Returns `inf` for an unknown node.
- `update_edge_weights()` exists (queue-adjusted weights). **Must not feed arrival times** — see Block 2.
- 13 graph tests passing, run from `backend/` with flat imports (`from simulation.campus_graph …`; no `__init__.py`).
- `requirements.txt`: `paho-mqtt==2.1.0`, `uvloop==0.22.1; sys_platform != "win32"`, `networkx==3.6.1`, pytest.
- venv (not committed): no repo pin; 3.11.18 and 3.12.10 both pass.

**History:** `832dea6` → `b0b691d` → `fa3c144` → `bb8adc7` → `139cd3b` → `344db19` → `31507a9` → `8b005cc`. On 3 Oct 2026 a session that started from a stale checkout rebuilt the graph thinking it was missing; the two lineages were reconciled with nothing lost. That incident produced module 13.

---

## ★ Whole-system design review — DONE

The "Architecture and Real-World Plausibility Review" gate that used to sit after Block 1 was pulled forward and ran 17 Oct – 11 Nov 2026. Outcome: the design in `01` was replaced (spare bus, Coordinator, confirmed trigger, stops report all the time, app signals count at CP/Jalan Amal). Record: `ORBIT_DESIGN_REVIEW_OPEN_DECISIONS.md`.

Effect on built code:
- Task 1 (levels) stays — levels are now display only.
- Task 2 (broadcast decision) changes — stops report on every tick.
- Task 3 (interchange gate) changes — app signals at CP / Jalan Amal count.
- The earlier note "keepalive fires through the claim" is void. There is no claim and no keepalive.

---

## Block 1 — Stop Agent (start with Bus E: KDOJ, KLG, KDSE, CP)

- [x] **Task 1 — Demand levels** (LOW / MEDIUM / HIGH / CRITICAL; negative raises `ValueError`) — TC102. *`709e7c9` — confirmed on origin by Coddy's 13 Nov session. Unchanged; test comments relabelled TC101/TC102.*
- [x] **Task 2R + Task 9 — The state, built on every tick.** `decide_broadcast`, `BroadcastDecision`, `KEEPALIVE_INTERVAL` deleted. `StopState` (frozen dataclass) + `build_stop_state(...)`, produced at every level; `level = classify_demand(best count)`; `left_behind` is the sum of `left_behind_by_departure`; `to_dict()` gives the message shape. — TC101. *`81b6e75` — confirmed on origin by Coddy's later 13 Nov session.*
- [x] **Task 3R — CP and Jalan Amal.** `evaluate_broadcast` deleted. `NO_EXPECTED_STOP_IDS` / `produces_expected()`; `expected` is forced to `None` at CP and Jalan Amal where the state is built (coerce, not raise — accepted); n24 / ktc explicitly not in the set; a count at CP counts at every level. — TC108, Stop-Agent half of TC107. *`81b6e75` — confirmed on origin.*
- [x] **Task 4 — Waiting count from app signals.** One record per token (`SignalRecord`, status `WAITING` / `ASSUMED_BOARDED` / `LEFT_BEHIND`) in a `SignalBook` per stop and route; `expire_signals`, `waiting_count`, `waiting_app_from_book`; placeholder `SIGNAL_EXPIRY = 30 min` in `backend/config/thresholds.py`. — R1. *`419bff0` — confirmed on origin. Corrected in Task 5: `waiting_count` excludes only `ASSUMED_BOARDED` (a left-behind person is still waiting).*
- [x] **Task 5 — Signal types and the lost-track rule.** `SignalType` (`initial` / `still_waiting` / `transfer`) through one entry point `apply_signal(...)`. Unknown or expired token, any type → one `WAITING` record. `ASSUMED_BOARDED`, any type → restored as one person, start time kept. Known person + `initial` → nothing changes. Two times on the record: `started_waiting_at` and `last_heard_at`. One constant, `SIGNAL_EXPIRY`. TC150 as a Hypothesis `RuleBasedStateMachine`. — TC103, TC150, TC151, TC152. *`1d67a2e` — confirmed on origin.*
- [x] **Task 6 — After the bus leaves.** Shared contract `backend/contracts/departure.py` (`DepartureFacts`, `TurnedAway`, `DepartureSnapshot`). `record_departure(book, facts, flagged=False)`: snapshot first, then mark who is assumed boarded — only people already waiting; all of them without a door counter, the `boarded` longest-waiting with one. A repeated departure message changes nothing. Attach rule in `apply_signal`: most recent departure that left **full** at or after `started_waiting_at`; none → stays `WAITING`. Live map (`left_behind_by_departure(book)`) moves a person to the last full bus that left them; each snapshot keeps the set of tokens that tapped against it (only grows; only the count is published). `state_from_book` feeds `StopState`. `prune_departures` forgets departures 30 minutes old. — TC110, TC142, TC143, TC153 (record half), TC154. *`03c0846` — confirmed on origin. An "I'm waiting" tap that restores an assumed-boarded person is also recorded as left behind (Samy: yes).*
- [x] **Task 7 — Strange-count flag (rule layer).** `is_strange_count(count, expected)`: more than 3× `expected` **and** at least 10 people (`STRANGE_COUNT_MULTIPLIER`, `STRANGE_COUNT_MINIMUM`, placeholders in `config/thresholds.py`). `expected is None` → never flagged; `expected = 0` is a real number (ten people where nobody was expected is flagged); a negative `expected` raises. Feeds `StopState.flagged` and `flagged_at_departure` (the count at the moment the bus left). The caller's own flag is OR-ed with the rule, leaving room for Block 11. The count is never changed. — TC105. *`176983d` — confirmed on origin.*
- [x] **Task 8 — One person, one book at a time.** `apply_signal_anywhere(books, stop_id, corridor_id, token, type, now, destination)` over books keyed by `(stop_id, corridor_id)`: removes the token from every other book, then applies the signal to the target (a moved person gets one fresh `WAITING` record, so no earlier bus at the new stop can be blamed). `remove_token`, `books_holding`, `book_key`. The old book's departure history is untouched. A missing target book is created; a token found in two books ends in the target only; a book filed under the wrong key raises. Linear scan for now (an index is Block 5's call). — TC109, TC156. *`d3ae24d` — confirmed on origin.*

**Testing Session (GATE):** run by Coddy after 15 Nov 2026 in commits `c057de8`, `2d25771`, `854e5e0` — confirmed on origin by his 3 Dec session. The last two boxes wait only on `3a59c73` being fetch-confirmed.
- [x] Coverage check — *reported:* `contracts/departure.py` 100% lines and branches; `agents/stop_agent.py` 100% lines, 63 of 64 branches, and the missing branch (a late-arriving older departure message) is now covered
- [x] First Hypothesis property test — "the level never goes down when the count goes up" — *reported (`c057de8`), plus a companion "one more person moves the level up by at most one band", with the 4 / 15 / 30 boundaries pinned because the sampled version missed a mutant*
- [x] Second property — "one person is never counted at two stops at once" — *three-book `RuleBasedStateMachine`, `d3ae24d` (confirmed)*
- [x] Third property — "one token is never counted more than once at a stop and route" — *`RuleBasedStateMachine`, `1d67a2e`, extended in Task 6 (confirmed)*
- [x] Mutation tool — *reported:* **cosmic-ray 8.9.0**. MutPy 0.6.1 installs but does not run on Python 3.11 (8 of 9 mutants crash with an `AttributeError`; its one "survivor" fails 6 of 7 tests when applied by hand). Config `backend/cosmic-ray.toml` (fixed test order, fixed Hypothesis seed); triage script `backend/tools/cr_triage.py`
- [x] Flaky-test check — *reported:* 12 random orders of the full suite, 5 extra seeds of the state machines, 5 more orders after the new tests; all passed
- [x] **Mutation run and triage** — *reported:* 574 mutants (554 Stop Agent, 20 contract), unmutated control first. **First baseline: 385 killed (67.1% raw; 94.1% leaving out type-hint mutants; 100% of the mutants not proposed as equivalent).** 22 real gaps found and killed with new tests. **Acceptances approved by Samy on 3 Dec 2026:** 181 accepted (list in Status below); the other 8 (enum ordering) are to be killed by dropping the `str` mixin. The box is ticked when that change and the merge are reported and fetch-confirmed — *Update 3 Dec: the `str` mixin was dropped from `SignalStatus` and `SignalType` (`3a59c73`, reported); all 32 ordering mutants on those lines killed, the 8 former survivors included. **181 accepted.** `3a59c73` confirmed on origin by the 3 Dec Stage 0 session and by Chatty's fetch. The gate's Stage 0 re-ran the whole thing: the 16 non-type-hint survivors are exactly the approved ones.*
- [x] Compare with the 14 hand-made mutants — *reported:* on every line the hand-made ones touched, cosmic-ray's mutants were all killed except one (L756, now killed). cosmic-ray cannot express statement deletion or multi-part edits. It found 22 gaps the hand-made ones missed, all at the edges: zero values, scan order and ties, value vs identity, immutability, signature shape
- [x] **Merge to `main`** once every box above is ticked (module 13) — *done 3 Dec 2026: `main` fast-forwarded `8b005cc` → `3a59c73` (confirmed on origin)*

> No numeric pass mark was set for this session. From 3 Dec 2026 the pass marks are Samy's, chosen from the quality gate's Stage 0 report (`15`).
> The first baseline is recorded above; the type-hint noise is why a raw kill rate alone is misleading.

**Status: CLOSED, 3 Dec 2026.** Testing Session commits `7f83f06`, `c057de8`, `2d25771`, `854e5e0` confirmed on origin. Closing commits confirmed on origin: docs sync `abcca8c`, the `str` mixin change `3a59c73`, the merge of `main` to `3a59c73`. 213 tests at the close. `requirements.txt` is runtime only; test tools are in `requirements-dev.txt`. One harness incident during the mutation run, handled (the scratch copy was restored and the control re-run before resuming).

**Accepted (equivalent) mutants — approved by Samy, 3 Dec 2026:**
1. **165 type-hint mutants.** Hints are stored as text (`from __future__ import annotations`) and never evaluated. *Re-check in Block 6:* if FastAPI or pydantic ever evaluates these classes' hints, they become live.
2. **8 × `is` → `==` / `!=` on enum members.** Always agree for enums.
3. **8 × ordering mutants on enums** (`is X` → `<=`, …) — **not accepted.** Equivalent only because of how the values happen to sort, so they are removed instead: drop the `str` mixin from `SignalStatus` and `SignalType`, so ordering raises and these become kills (sent to Coddy, 3 Dec).
4. **5 × "nothing changed" checks** in `expire_signals` / `prune_departures` (`==` → `>=`, `>`, `is`). *Re-check in Block 5:* if anything uses "the same object came back" to skip a publish, the `is` variants become real.
5. **2 × redundant negative-count guards** (L265, L267). A later step raises the same error; the guards stay as documentation and protection.
6. **1 × `and` → `or`** in `left_behind_by_departure`, equivalent under the invariant the state machines check after every step.

Still open with Samy, not needed until Block 5: delayed signals (Block 5 list).

---

## ★ Quality gate — adopted 3 Dec 2026 (`15_GATE_MASTER_PROMPT.md`)

Samy adopted his Gate Master Prompt — the latest version of the JB Agentic framework, already used on another of his projects — as ORBIT's testing method from here on. One command checks every change and says pass or fail; no change counts as done until it passes. The per-block Testing Session becomes the gate's **full** run at the end of each block.

**When:** after Block 1 is merged to `main` and Block 2 task 1 (moving the route map — a file move, no behaviour change) is done. Block 2 then pauses for Stages 0–2, one session each. Coddy stops after every stage.

- [x] **Stage 0 — Measure.** Baseline table; lint and requirement links measured for the first time; two sets of pass marks offered to Samy. *`6fd62b2`, `09c9714`, `1a8d877` — confirmed on origin. 217 tests, 0 flips in 10 orders, 100% lines and branches, mutation 464 / 645 killed (71.9% raw, 96.7% without type hints, 100% without approved exclusions; the 16 survivors are exactly the approved ones; `route_map/` 71 / 71 on its first run), 2 lint warnings, 19 of 138 test units name an ID. Numbers reported, not yet reproduced in CI. Full table in `15` Section 0B.*
- [x] **Samy picks the pass marks** from the Stage 0 report. *3 Dec 2026: Set B ("one step up") with two changes — the lint rule set written into a config file, and `no requirement: <reason>` allowed for a test that checks no requirement. Also settled: `gate/` is outside the gate; `config/` gets lint and coverage, not mutation; `api/` joins at Block 6. Written into `15` Sections 0 and 0A.*
- [x] **Stage 1 — Build the gate.** `gate/run fast` and `gate/run full`; `gate/exclusions.md` starts with the 181 approved survivors; every deliberate break turns the right check red. *`ce48370` (v11 sync), `888ef7e` (`ruff.toml`), `d3c8785` (the 2 lint warnings fixed — imports only), `46955c1` (`gate.toml`, `baseline.json`, `gate/run`), `d3b11a2` (sabotage evidence, report) — confirmed on origin. All 8 sabotage cases turned the right check red. Clean fast gate 1.09 min, full gate 6.18 min (464 killed, 0 new survivors), worst-case fast 5.57 min — Coddy's 4-core container. **Chatty reproduced on a fresh checkout (Python 3.11.18, 2 cores, 7 Dec):** clean fast gate green in 0.88 min; an uncovered new function → changed-line coverage red; a test that runs it but checks nothing → mutation red (21 new survivors); that run took 8.5 min, close to the 10-minute limit. Baseline 247/247 lines, 72/72 branches (`config/` added).*
- [x] **Stage 2 — Enforce it in CI** (GitHub Actions). **Samy changes the GitHub settings** only he can change: the gate must pass before a merge; no direct pushes to `main`. *Part 1 (8 Dec 2026) — `a9cceb2` (v12 sync), `5d6c183` (`no requirement:` comments on the two layout-guard tests, comments only), `47efac1` + `e842fe4` (`.github/workflows/gate.yml`, `.github/CODEOWNERS`), `abc496c` (progress) — confirmed on origin. PR #1 open; in CI (GitHub runner, 4 cores) the full gate took 4.2–5.2 min with every check green except integrity (by design). **Part 2 (8 Dec 2026):** Samy merged PR #1 as `816ecc6` (merge commit, confirmed on `main`) and created the `main` ruleset. In CI (Coddy reports, 4 cores): clean `main` fast 0.92 min, full 7.05 min; PR #3 (a new function no test calls) red on changed-line coverage, 25% of 4 lines, merge blocked; PR #4 (a test-file change) green in 3.92 min; PR #2 (v13 docs) green. #3 and #4 closed, not merged. Report `68a5be7` on `claude/funny-knuth-w6dibj` (PR #5) — confirmed on origin. Coddy never merged, bypassed or changed settings.*
- [x] **Stage 3 — from then on, every task goes through the gate:** its own branch, `gate/run fast` until green, a pull request with the gate table. *Started 8 Dec 2026 with Samy's go-ahead; module 13 rewritten for branch-per-task the same day.*
- Stage 4 (raise the bar) at the end of each block, with Samy's approval.

Chatty's review of each report continues alongside the gate: the gate checks that the code is well tested; the review checks that it builds the right thing.

- [x] **Gate speed fix and Windows fixes — approved by Samy, 17 Dec 2026, before Block 2 task 6.** PR #9's fast gate took 14.44 min on CI (limit 10). Cause (Chatty, measured): the mutation run's test command is the whole `tests/` folder in alphabetical order with `-x`, so each mutant of `timetable.py` sits through `test_stop_agent.py` (~6 s) before its own tests can kill it. Fix: for each mutated file, run the test files that import it (directly or through another gated module) **first**, then every other test file — the same tests, so every verdict stays the same, only sooner. Keep the rule that a test-file change mutates every gated file. Plus Coddy's three Windows findings: the test command uses the running interpreter, not a bare `python`; exclusion rows match paths with either slash; "incompetent" mutants (ones that can't run at all) are reported apart and left out of the totals. A gate-file change: its own PR, red on integrity by design, **Samy bypasses**. Done when the full gate on `main` gives the same killed / survived counts per file before and after, and the CI time is measured on both. *Built: `1adaf13`, `43424f5`, `578ced4`, `5c12460` on `claude/upbeat-hypatia-y6r2a7` (the session's assigned branch name), **PR #10** — confirmed on origin by Chatty's fetch (17 Dec). **Chatty re-ran the full gate on it (2 cores): the same per-file counts as PR #9's CI run — `stop_agent.py` 373 killed / 16 approved / 165 hints, `departure.py` 20, `campus_graph.py` 81 / 22 hints, `timetable.py` 247; 0 new survivors, 0 incompetent; integrity red by design (3 gate files).** The own-tests list is worked out from the imports, and the gate refuses to run if the reordered command doesn't collect exactly the same test IDs as the plain run. Times (Coddy reports): CI full gate 14.68 → 5.37 min; CI fast run with a test change 14.44 → 5.08 min (PR #11, closed unmerged); local 13.25 → 6.25. Sabotage "remove an assertion, keep the test" still red (Stage 1's survivor, `stop_agent.py:424`). Windows (b) and (c) simulated on Linux (no Windows machine in that session); the simulation caught a scoring bug in the change itself, fixed in `578ced4`. Per-file lines now print in the gate table. **Samy, 17 Dec: incompetent mutants turn the gate red when their count goes above the baseline (0) — on CI only**; added to PR #10 before the merge (`4691717`, `20f39a7` — confirmed on origin; CI full gate 5.44 min, the same per-file counts, red-on-CI / shown-locally both demonstrated — Coddy reports). **Samy merged it with his bypass as `122a2de` (17 Dec) — confirmed on `origin/main` by Chatty's fetch; 308 tests pass on it.***
**Status:** Stages 0–2 done (8 Dec). Stage 3 is how every task now runs. Watch: the fast gate's time after a test change (3.92 min, but the runner's mutation time varies 199–333 s) — re-time on Block 2's first pull requests; propose the narrower mutation rule only if it passes 7 minutes.

---

## Block 2 — Route data: both Bus E paths, timetable file, fleet file, ETA rule

Data foundations. Small, and safe to do before anything else changes.

**Suggested order** (Chatty; Coddy may propose another): (1) move the route map out of `simulation/`, with the "interchange node is a routing word" note; (2) the ETA rule — `get_eta` on `base_time`, delete `update_edge_weights()` and its test in the same commit; (3) Bus E's second path; (4) the return leg; (5) the timetable file; (6) the fleet file; (7) `backend/demand/`, the expected-number model.

- [x] Bus E second path: CP → Jalan Amal → KTC for E2/E4/E6; E1/E3/E5 keep CP → N24 → KTC. Each bus carries a `path_variant`. **The ETA follows the bus's own stop list, not a shortest path across the shared graph** (`02` "Arrival times": CP → KTC is 7 min via N24 and 8 via Jalan Amal, so a shortest path would give an E2 bus the wrong stops and time). — TC137 *Task 3: `47ead68` + `a25c9d8` on `claude/b2-second-path`, **PR #7** — confirmed on origin by Chatty's fetch; on Chatty's fresh checkout (Python 3.11.18, 2 cores) 229 tests pass and the fast gate is **green** (8.03 min; mutation 475 killed, 0 new survivors; the same numbers Coddy reports). Built: CP → Jalan Amal → KTC at 4 + 4 min (placeholders; graph 9 stops, 9 edges, outbound); the two stop lists are data in `config/routes.json`, read by `load_paths("E")`; `get_eta(g, path, at, target)` sums `base_time` along the bus's own path from its position `at` (an index into the path) to the next visit of `target`; **no ETA is `None`** (JSON `null`), not `inf`; a position off the path raises `IndexError`, a hop the map lacks raises `ValueError`; a stop visited twice is timed to the visit ahead (ready for task 4). E2 bus: CP → KTC 8 min (shortest path says 7), KDOJ → T08 27 (shortest path 26). Pointing `get_eta` back at Dijkstra turns 8 tests red (Coddy reports). Gate green first try: local 5.36 min, CI 5.06 and 5.41 min (Coddy reports). `campus_graph.py` 82 of 82 non-hint mutants killed. **Merged by Samy as `b4a5e8e`, 16 Dec 2026 — confirmed on `origin/main` by Chatty's fetch.***
- [x] Bus E return leg (Cluster → … → KDOJ) so a simulated bus can run its 60-minute cycle. *Task 4: `0a1fa60` + `c89fd1b` on `claude/b2-return-leg`, **PR #8** (open) — confirmed on origin by Chatty's fetch; on Chatty's fresh checkout 236 tests pass and the fast gate is **green** (5.9 min, 2 cores; 457 killed, 0 new survivors — the numbers Coddy reports). Built as below: travel times are data (`config/routes.json` → `E.edges`, read by `load_edges("E")`; `CORRIDOR_E_EDGES` gone; the old Dr Sim / UTM Fleet wording gone); 9 stops, 18 segments; **one cycle list per variant, KDOJ to KDOJ** (15 stops; the return leaves from index 8, the second T02); `get_eta` unchanged. Cycle 52 min via N24, 54 via Jalan Amal (placeholders); an E2 bus is back at T02 at exactly :30. The stop the bus is at is 0 minutes away, KDOJ at the start of the cycle included (accepted: the end-of-cycle KDOJ is tested from KLG instead). Red checks: first-visit-only `get_eta` → 9 red; T08 → T02 set to 0 → 9 red (Coddy reports). CI fast 5.14 min (Coddy reports). `campus_graph.py` 64 of 64 non-hint mutants killed; the numbers now live in `config/`, pinned by the test's own `EXPECTED_EDGES`. **Merged by Samy as `92cb22c` — confirmed on `origin/main` by Chatty's fetch (17 Dec).*** Stop order is an assumption until Samy supplies it. **Assumption set by Samy (16 Dec 2026: "don't know, use the guess"):** the outbound path in reverse with the same times, except at the Cluster, where the loop is one-way (T02 → T08): the bus closes the loop T08 → T02 (time a placeholder, 3 min), leaves T02 for the return (the timetable's "leaves Cluster T02"), then KTC → its own variant (N24 or Jalan Amal) → CP → KDSE → KLG → KDOJ. So T02 is visited twice on one cycle — the case task 3 already handles. **Also in task 4 (Coddy's suggestion, agreed by Chatty):** the edge times move out of `CORRIDOR_E_EDGES` into `config/routes.json`, so every placeholder lives in `config/`; the `kdse → cp` note there loses its old "confirm with Dr Sim / UTM Fleet" wording — it is a placeholder Samy sets (`00`).
- [x] **ETA rule:** arrival times use plain base travel times plus any hold. `update_edge_weights()` must not feed them; remove it or leave it unused — Coddy's call, report which. — TC136. *Task 2: `f469013` + `6d8e53d` on `claude/b2-eta-rule`, **PR #6** — confirmed on origin; 218 tests pass on Chatty's fresh checkout. `get_eta` sums `base_time` only; removed, not left unused. Tests: TC136 (CP queue 5 → 40, KDOJ → CP stays 12 min) and a Hypothesis property "the ETA never depends on any queue"; pointing `get_eta` back at the old weight turns 4 tests red. Gate green first try: local 5.68 min, CI 4.63 and 3.72 min (Coddy reports). `campus_graph.py` 17 mutants, all killed. Hold is added by the caller (the Bus Agent, Block 3). **Merged by Samy as `fe961c8`, 15 Dec 2026 — confirmed on `origin/main`.***
- [x] Timetable as a config file per semester: weekday, Friday (no service 12:40–14:00) and weekend patterns; which bus runs which path. Loaded from the Oct 2026 facts in `07`. **E5 and E6 (assumption set by Samy, 16 Dec 2026: "don't know, use the guess"):** they are KDOJ-only (`07`) and drive the same road as the other Bus E buses, past KLG and KDSE **without stopping**. So they need their own path variants that list the stops the bus *calls at* separately from the road it drives — arrival times use the road; "which bus can I take" and the whole-route count use the stops it calls at (shape is Coddy's call). Build them in this task. *Task 5: `a5b4361` + `4998e8b` + `19cf4ab` on `claude/b2-timetable`, PR #9, **merged by Samy as `9a53e68` — confirmed on `origin/main` by Chatty's fetch (17 Dec); 308 tests pass and lint is clean on Chatty's checkout.** Built: `config/timetable.json` (one file per semester; runs of times sharing days, `path_variant` and a start index with its `start_stop`; Friday 12:40–14:00 no service) and `route_map/timetable.py` (`load_timetable` → `Timetable`; a bad file raises `TimetableError` listing every problem). The loader checks: variant exists; start is a real index the bus calls at; times in order; **a bus never leaves before its own earlier departure that day is back** (checked against every earlier one); no departure in a no-service window. `routes.json` gains E5/E6 variants (same 15-stop road + `calls_at` without KLG and KDSE, both ways), E1's weekend path to `kolej_9_10` (KTC ↔ K9/10 = 4 min, **placeholder Samy sets**), 10 stops, 20 segments; `get_eta(..., calls_at)` gives `None` for a stop the bus drives past. 46 departures (40 Mon–Thu, 35 Friday, 6 Sat, 6 Sun). Gate green on CI on the 3rd try (two red local Windows runs: one environment, one with 6 real survivors, all killed in `4998e8b`) — **14.44 min, over the 10-minute limit** (Coddy reports; see the gate fix below). **Gaps and guesses, all for Samy** (listed in the file's `notes`): E6's night trips — 07 gives KDOJ 19:45, 20:15 and CP 20:00, 22:00, 23:00, which a 54-minute cycle can't fit; loaded KDOJ 19:45 and CP 22:00 / 23:00 (going home), left out CP 20:00 and KDOJ 20:15 (it looks like a short KDOJ ↔ CP shuttle); no E1–E4 between 9:30 and 11:00; the evening is almost empty (only E6 15:00 and E5 15:15 are stated); a Friday bus that left before 12:40 finishes its trip; 07's "leaves Cluster T02 30 min later" is not modelled (see Block 3).*
- [x] **Timetable from the official sheets (Chatty, 17 Dec 2026; before the fleet file).** *Merged by Samy as `1c60ffb` (17 Dec, after "Update branch" brought PR #5 in) — confirmed on `origin/main` by Chatty's fetch.* Samy sent UTM Fleet's official post of 5 Oct 2026 (effective 12/10/2026); `07` now has every Bus E, B and F sheet, both columns. What changes: (1) **E6 doesn't run this semester** (Samy, 17 Dec) — out of the timetable; (2) **the "E6 night trips" were F2's** — they come out, and task 5's clash goes with them; (3) the evening, the 9:30–11:00 window and E2's weekend sheet are now known; (4) **each column entry is one leg, not a full cycle**: "leaves KDOJ" runs KDOJ → T08, "leaves Cluster T02" runs T02 → KDOJ. On a Friday one leg can run and the other not (E2: 12:15 from KDOJ runs, 12:45 from the Cluster doesn't), and in the evening E1–E4 start at the Cluster. A full-cycle departure can't say either. The bus-can't-overlap check becomes: a leg can't start before the bus's previous leg has ended plus the drive from where that leg ended (T08 → T02 is the 3-minute loop; KDOJ → T02 is an empty run along the path). The Cluster leave times this gives are the timing points Block 3 asked for. *Built as "task 5b": `9612220`, `d84d96e`, `332a250` on `claude/blissful-sagan-d9iiq0`, **PR #12** — confirmed on origin by Chatty's fetch (17 Dec). **Chatty checked every leg in `config/timetable.json` against its own reading of `07`'s tables (weekday both columns with the Friday marks, weekend E1 and E2): all match**; 329 tests pass; the fast gate is green on Chatty's 2-core checkout (763 killed, 0 new survivors; `timetable.py` 289 of 289). 114 legs (90 Mon–Thu, 80 Friday, 24 per weekend day); each run has `direction`, `start`/`end` and their stops. CI fast 9.29 and 6.70 min for the same code (runner variance; Coddy reports). Findings: no leg breaks the overlap check, but **every E2 / E4 pair has 0 minutes to spare** (27 min to T08 + the 3-minute loop = the sheets' 30) and every N24 pair 1 minute; the Friday window is about when a leg **starts** — a leg that starts before 12:40 runs even though it is still driving after (`07`'s `*` marks agree exactly). **Samy, 17 Dec:** (1) when the guessed travel times say a bus can't make a trip on the official timetable, **the timetable still loads and the loader warns, naming the travel time that doesn't fit** — the timetable is UTM's fact, the travel time is a guess; real file mistakes (out of order, unknown stop, a leg that starts before the bus's previous leg started) still refuse it; (2) **remove E6's unused path** (`via_jalan_amal_kdoj_only`). Both go onto PR #12 before the merge. **Round 2 (`d70d4cd`, `4d30913`, `084029b`) — confirmed on origin by Chatty's fetch:** the shortfall is now `Timetable.warnings` (one line per pair of legs: bus, both legs, minutes short, every segment the drive used, the days); still refused: legs out of order, unknown variant / stop / direction, a bad index, a no-service window, two legs of one bus starting at once, a path that never reaches the next leg's start (a route-data mistake). E6's path removed. 329 tests pass on Chatty's checkout; Chatty raised Jalan Amal → KTC by 1 minute in a copy of `routes.json`: 114 legs still load, 18 warnings, one per E2 / E4 pair. CI fast 6.2 min (Coddy reports). One more survivor found and killed (`-` → `%` in the shortfall, only visible near midnight).*
- [x] **Direction of travel — Samy chose (b), 17 Dec 2026: one stop ID per place; the direction comes from the destination the student picked.** Built after task 6 and before task 7 (`demand/`'s `expected` number is per direction too). Found by Coddy in task 4. With the full cycle, KLG, KDSE, CP, KTC and N24 / Jalan Amal are each visited twice — once going to the Cluster, once going home. Today a stop's count, the Stop Agent's book key `(stop_id, corridor_id)` and the ETA can't tell the two directions apart, so a bus going home that leaves CP full could be blamed for people waiting to go to the Cluster. Options: (a) separate stop IDs per direction (`cp_out` / `cp_in`); (b) one ID per place, with the direction worked out from the destination the student picked and added to the book key and the ETA. Samy chose (b) (`02` "Direction of travel"). Changes Block 1's book key, so it is its own task. Also settles `calls_at`: today a set of stop IDs (the skip is both ways); with direction it can say "calls here going home only" if that is ever needed. **Samy, 19 Dec 2026: a signal with no destination, or one ORBIT can't place on the route, is counted as "direction unknown"**: shown in the stop's total, never recorded against a departure, never confirms an overflow, no `expected` (`02`). Test cases TC157–TC160 (`01`). Brief sent: `CHATTY_TASK_B2_DIRECTION.md` (new Coddy session). *Built: `686e92e`, `51e3d60`, `d482106`, `c7b3476`, `f21cf5a` on `claude/vigilant-davinci-pzlic5`, **PR #16** — confirmed on origin by Chatty's fetch (19 Dec); 498 tests pass on Chatty's checkout. Shape: `"directions": {"outbound": [first, last], "return": [first, last]}` per path in `routes.json`; the timetable loader refuses a leg that crosses the turn; the book key is `(stop, route, direction)` with `None` = unknown; the lookup sits in `apply_signal_anywhere` (a signal with no destination keeps the destination already stored for that person); `DepartureFacts` and the stop state carry `direction` (`01`, `03` updated). No Bus E pair fits both directions. Gate (Coddy reports): green on the 3rd local try, 9.51 min; CI 11.7 min, same counts (498 tests, 1108 killed, 0 new survivors). Chatty's own gate run was cut off when its workspace restarted; it reruns on round 2. **Found by Coddy:** approved exclusion **E-13** (`waiting_app < 0` → `< -1`) was never equivalent, not on `main` either; a test now kills it, so the row matches nothing. Remove it at Stage 4 (end of Block 2). **Samy, 19 Dec:** (1) **T08 picks up going home**: weekday return stretches become 7–14, so T08 is in both, as K9/10 is on weekends (`02`); sent to Coddy as round 2; (2) **the 11.7-min CI time is accepted.** A task touching every gated file may be slow; revisit only if ordinary one- or two-file tasks pass 10 minutes. Open for Block 6 / 12: the destination for a leg before a change of bus (`02`).* *Round 2: `1143947` + `ec9106a` — confirmed on origin by Chatty's fetch (20 Dec). Weekday return stretches are now `[7, 14]`; the timetable loads unchanged (114 legs, 0 warnings). On Chatty's fresh checkout: 505 tests pass; the survey gives no pair that fits both directions and **8** with no direction (Coddy's list; Chatty's brief had miscounted it as 7 and wrongly put N24 → K9/10 on it); the fast gate is **green** (1108 killed, 0 new survivors, 15 approved; `stop_agent.py` 432, `departure.py` 21, `campus_graph.py` 297, `timetable.py` 358; 12.9 min on 2 cores). CI times reported by Coddy: 9.75 min (round 1, latest), **14.85 min** (round 2), with the same counts; the extra time comes from the runner, not more work. **Merged by Samy as `3f98d2b` (20 Dec) — confirmed on `origin/main` by Chatty's fetch.***
- [x] Fleet file: buses, seats, role (scheduled / spare), spare waiting spots, drive time from each waiting spot to each route start. — TC141. **Default (Samy, 17 Dec 2026):** the Bus E buses stay **scheduled**, as today's timetable runs them — **E1–E5** (no E6 this semester) — plus **one separate spare** (S1, a placeholder; pool size is a placeholder). Turning E5/E6 into spares — what `07` calls making the fixed extras smart — is a simulator scenario to compare later (Block 7), not the default file. *Task 6: `96111f4`, `29a332f`, `40074f8` on `claude/b2-fleet`, **PR #13** — confirmed on origin by Chatty's fetch (18 Dec). Built: `config/fleet.json` (E1–E5 scheduled on Bus E, S1 the one spare; 28 seats and no door counter on every bus; S1 waits at KDOJ in the morning peak and at Cluster T02 in the evening peak; peak periods, control points and drive times, every placeholder marked as Samy's) and `route_map/fleet.py` (`load_fleet` → `Fleet`, checked against `routes.json` and the timetable; real mistakes refuse with `FleetError` listing every problem, missing data warns). Accepted by Chatty: a "route start" is every stop where a route's legs start (Bus E: KDOJ, T02, K9/10); drive times are keyed by place; the loader lives in `route_map/` (no gate change); `demand/` will be a new folder (Samy's bypass). On Chatty's fresh checkout (Python 3.13.18, 2 cores): 387 tests pass; the fast gate is **green** (933 killed, 0 new survivors, 0 incompetent; `fleet.py` 127 of 127; 100% of 167 changed lines; 11.2 min); the shipped file loads with 0 warnings. **Round 2 sent (18 Dec):** a misspelt top-level key (`control_point`) loaded silently, so unknown top-level keys are now refused; bad fields in a peak period or a waiting spot (and a missing `buses`) crashed with `KeyError`, so they are now listed in `FleetError`; and **Samy, 18 Dec: `serves` is optional. Left out, the spare serves every route (`01`: "can serve any route"); filled in, it limits the spare; an empty list is refused.** S1's `serves` is removed.* *Round 2: `8c0efdc`, `37a91e8`, `aab1c1a` on `claude/b2-fleet` — confirmed on origin by Chatty's fetch (18 Dec). All four of Chatty's broken-file checks now give a listed `FleetError`; a bus with no `bus_id` does too (Coddy's own catch). `serves`: when left out, S1 serves `{"E"}` (every route today); `[]` is refused; an unknown route is refused. On Chatty's fresh checkout: 403 tests; the fast gate is **green** (987 killed, 0 new survivors, `fleet.py` 181 of 181, 100% of 185 changed lines; 13.65 min on 2 cores). CI fast (Coddy reports): round 1 **10.85 min**, round 2 7.86 and 8.82 min. **Merged by Samy as `8d0521e` (18 Dec) — confirmed on `origin/main` by Chatty's fetch.***
- [x] **Gate change: UTF-8 mode + the narrower mutation rule (Samy, 18 Dec 2026, one PR).** (1) On Windows, cosmic-ray turns 174 mutants "incompetent" without `PYTHONUTF8=1`. The cause is the `—` and `…` in the docstrings of `campus_graph.py` and `timetable.py`; CI on Linux is not affected. `gate/run` sets UTF-8 mode itself for the runs it starts. (2) PR #13's CI fast runs (10.85, 7.86, 8.82 min) passed `15`'s 7-minute trigger. In the fast gate, a test-file change now mutates only the gated files that test file reaches, using the import map the gate already builds, plus any changed code files. A deleted test file is read from the base version. A test file whose imports can't be worked out, or a change to `conftest.py`, still mutates everything. The full gate always mutates everything. Proof: the same verdicts per file as the old rule on PR #13's change; the Stage 1 sabotage is still red; CI times before and after. It's a gate-file change, so it's red on integrity by design and Samy bypasses. Sent after PR #13 is merged, as a new Coddy session (`CHATTY_TASK_GATE_UTF8_NARROW.md`). Then direction of travel. *Built: `aff7a64` + `326f9e8` on `claude/hopeful-shannon-8bs47a`, **PR #15** — confirmed on origin by Chatty's fetch (19 Dec). UTF-8: `PYTHONUTF8=1` for every run the gate starts, `-X utf8` for the two tools run with `-I` (which ignores `PYTHON*` variables), output read as UTF-8; under a simulated Windows-1252 locale on Linux, `campus_graph.py`'s incompetent mutants went 17 → 0 (Coddy reports; a run on Samy's laptop is still the real check). Narrower rule as approved, plus Coddy's additions: a pytest config file counts as shared setup; a changed `test_layout.py` mutates nothing (it imports no gated file); imports are followed through our own non-gated modules (`config/thresholds.py`). **Chatty replayed two proofs on 2 cores:** (1) PR #13's change under the new rule mutates only `campus_graph.py`, `fleet.py` and `timetable.py`, killing 81 / 181 / 332 with 0 new survivors, the same as the old rule's run; 6.0 min against 13.65; (2) removing the assertion at `test_stop_agent.py:1428` turns mutation red (`stop_agent.py:424`, `continue → break`), with only `stop_agent.py` and `departure.py` mutated. CI (Coddy reports): a fast run with a test change 7.86 / 8.82 → **4.97 min**; full gate on `main` gives the same per-file counts (7.94 min); integrity red by design. Timing demo PR #14 closed unmerged; Samy deleted its two branches. **Merged by Samy with his bypass as `94accfc` (19 Dec) — confirmed on `origin/main` by Chatty's fetch.***
- [ ] ~~Rename note~~ — done inside task 1.
- [x] Delete `update_edge_weights()` and its test in the same commit that switches `get_eta` to `base_time` — one number per edge (Coddy's call, agreed). *Done in `f469013` (PR #6, merged as `fe961c8`).*
- [x] **Task 1 — the route map moved out of `simulation/`:** `backend/route_map/campus_graph.py` (`git mv`, history kept), with the "interchange node is a routing word" note in its docstring. New guard test `tests/test_layout.py`: `agents/`, `contracts/` and `route_map/` never import from `simulation/`. 217 tests. *`f46e9e7` — confirmed on origin.*
- [x] `backend/demand/` — ORBIT's own schedule model for the `expected` number, separate from the simulator's crowd generator. *Brief sent 20 Dec (`CHATTY_TASK_B2_T7_DEMAND.md`, new Coddy session). Per `(stop, route, direction)`; `None` at CP / Jalan Amal, for direction unknown, and where nobody boards (T08 going outbound); class-schedule pattern and numbers in `config/` as Samy's placeholders; one function as the only way in, so ORBIT's history can replace the pattern later. `demand/` joins `gate.toml` (red on integrity by design; Samy bypasses). Questions Coddy brings back: what `expected` is during no-service times, and whether to wire it into the Stop Agent now or in Block 5 (Chatty leans Block 5). Last task of Block 2; then the Block 2 Testing Session and Stage 4 (incl. removing E-13).* *Built: `e43a098` (gate file), `a47c4af`, `d876832` on `claude/practical-cray-ofttpo`, **PR #17** — confirmed on origin by Chatty's fetch (22 Dec). `config/class_schedule.json` + `demand/schedule_model.py`; `ScheduleModel.expected(stop, route, direction, at)`; `produces_expected` moved here from the Stop Agent (one copy). On Chatty's checkout: 618 tests; the fast gate against the gate-change commit is **green** (1332 killed, 0 new survivors, 15 approved; `schedule_model.py` 224; 21.8 min on 2 cores). CI full gate 16.14 min, every check green except integrity, by design (Coddy reports). **Round 2 sent (`CHATTY_REPLY_B2_T7_R2.md`): Friday gets its own lecture slots.** Samy, 22 Dec: on Friday there is normally nothing between about 12:00 and 15:00 (Friday prayers), so Friday = 08–11 and 15–17, placeholders (sources in `02`). **Samy, 22 Dec: wire `expected` into the Stop Agent in Block 5.** Not ruled yet: `expected` in no-service times; it stays as Coddy built it (the pattern decides), which with Friday's own slots flags the same counts as 0 would. **For Stage 4:** a new test file now reaches five gated files through imports, so ordinary tasks may also run long; look at the gate time again.* *Round 2: `3515912` + `038d141` — confirmed on origin by Chatty's fetch (22 Dec). `lecture_slots` is a list of `{days, at}` entries; Friday 08–11 and 15–17; a lecture day with no list, an empty list, two lists, or a list for a non-lecture day is refused. On Chatty's checkout: 633 tests; the Friday numbers are right (13:45 at KDOJ 3, 14:45 18; nothing above 3 inside 12:40–14:00); the fast gate against the gate-change commit is **green** (1356 killed, 0 new survivors, 15 approved; `schedule_model.py` 248; 20.7 min on 2 cores). Coddy reports: local 12.92 min; CI full gate 13.09 min, red on integrity only, by design. **Merged by Samy with his bypass as `a82beec` (22 Dec) — confirmed on `origin/main` by Chatty's fetch.***
- [x] **Close Block 2: Testing Session + gate Stage 4.** Part 1 (brief sent 22 Dec, `CHATTY_TASK_B2_CLOSE.md`, new Coddy session): full gate on `main`; test cases against tests; proposed baseline; exclusions review (E-13 out, E-14 tested, E-HINT re-checked); gate-time options measured; log summary. Coddy stops, **Samy decides**, then part 2 (same session) is the gate PR. *Gate time, Chatty measured 22 Dec: `test_stop_agent.py` takes 5.5 s of the 6.6 s suite; and since PR #17 the Stop Agent imports `demand/`, so a change to its tests mutates every gated file except `fleet.py`.* *Part 1: **PR #18** (`3e99f3b`), report `gate/stage4/REPORT.md`. **Samy approved all nine recommendations (22 Dec).** Part 2: **PR #19** (`b410fd6`, `9fe1415`, `d53ea52`, `9f9c948`, `7c05b4b` on `claude/b2-close-gate`, built on PR #18): the `expected` rule on its own (`demand/expected_rule.py`), a test for E-14 and an R13 property with a direction, exclusions E-13 and E-14 removed, a new baseline, a faster mutation run, new random examples on CI (`15`). **Chatty ran the new full gate on a fresh 2-core checkout (22 Dec): 1538 killed, 0 new survivors, the same per file as Coddy; integrity red by design; 17.0 min.** CI full gate 13.75, then 10.13 min (Coddy reports). **Merged by Samy (22 Dec): PR #18 as `c539e57`, PR #19 with his bypass as `553d1dd`, and PR #2 (docs v25) as `95272af` — all confirmed on `origin/main` by Chatty's fetch; 635 tests pass there.***
- [x] **Loaders: no silent mistakes** (decision 8, before Block 3; `CHATTY_TASK_LOADERS.md`, new Coddy session). Refused, with every problem listed: a misspelt name in the timetable or `routes.json`; a travel time that isn't a whole number above 0; a name listed twice in any data file; a segment listed twice; a run with no times. *Left for later: wrong value types that already stop with a plain Python error (loud, so nothing wrong is used), and the small items in `gate/stage4/REPORT.md` 2.4.* *The Stage 4 session started this by itself: `42ada01` on `claude/busy-babbage-jz12k4` (PR #18's branch, already merged). Chatty tried it: sound, about half the brief. The new session cherry-picks it onto its own branch; Samy deletes the old branch once the pull request is merged.* *Built: `a2c6c87` (docs v26), `1ed9d0e`, `86ba8ae`, `f335fa5`, `55d3caf` on `claude/magical-bell-upmopt`, **PR #20** — confirmed on origin by Chatty's fetch (23 Dec). One checked reader for `routes.json` (`load_routes`), and shared checks in `route_map/data_file.py`. On Chatty's checkout: 719 tests; all 21 of Chatty's broken files are refused, each line naming the file and the place; everything the loaders return is identical to `main`; the fast gate is **green**, integrity included (1230 killed, 0 new survivors; 12.4 min on 2 cores). CI fast **6.99 min** (Coddy reports), the first ordinary pull request on the new gate. **Merged by Samy as `9df1261` (23 Dec) — confirmed on `origin/main` by Chatty's fetch. Block 2 is closed.** For the next pull request: PR #20's CI row in `GATE-LOG.md` (run `51106048876`, `55d3caf`, 6.99 min, green).*
- [ ] **An empty list of days in the timetable loads silently** (Coddy, 22 Dec; Samy: "leave for later"). In the no-service window it removes the Friday rule; in `service_days` it drops every trip that uses that set (Monday: 90 trips to 10). Refuse it the next time a task touches `timetable.py`; at the latest before anyone but Samy edits these files. *In Block 3 task 3's brief (24 Dec)*

**Testing Session:** the gate's full run at block end (from 3 Dec 2026); plus the property test "ETA to a stop never depends on that stop's queue".

**Status (17 Dec 2026):** tasks 4 and 5 merged (`92cb22c`, `9a53e68`). v19 docs are on PR #2 (`2221fc7`). **The gate speed fix is built (PR #10), checked by Chatty, and gets one more change (the incompetent-mutant ratchet) before Samy merges it with his bypass.** Then **the timetable from the official sheets** (legs, E1–E5, Samy's 5 Oct post), then **task 6, the fleet file** (default decided by Samy), then direction of travel (Samy chose (b)), then task 7 (`demand/`). Housekeeping done (17 Dec): PR #10 merged (`122a2de`), PR #5 merged after Coddy resolved its conflict (`192da07`), `claude/gate-timing-check` deleted by Samy. PR #12 (the timetable from the official sheets) merged as `1c60ffb`. **Next: task 6, the fleet file** (reply sent with v24). Timetable gaps: answered by UTM Fleet's 5 Oct 2026 post (Samy's screenshots, 17 Dec) — now in `07`; built by the timetable-legs task. Samy set both open route questions as assumptions on 16 Dec 2026 ("don't know, use the guess"): the return-leg order above, and E5/E6 driving past KLG and KDSE without stopping (task 5). Notes: `gate/baseline.json` counts are stale both ways now (the code has 257 lines and 78 branches; the baseline says 247 / 72); the gate compares percentages (100% each), so nothing breaks — refresh at Stage 4 at the end of Block 2 (Samy approves). **Fast-gate time is creeping:** task 2's CI runs 3.7–4.6 min, task 3's 5.06–5.41 (mutation 265–285 s). Still under the 7-minute trigger for the narrower mutation rule (`15` Section 0B); re-time on task 4 and on `demand/`. `kdse → cp = 6` is still a placeholder. **v20 of the modules goes on PR #2 with the gate-fix go-ahead.** Task 5's CI run hit 14.44 min — the gate fix above answers it. PRs #2 (docs) and #5 (Stage 2 report) are open and mergeable (Coddy reports). Coddy's session can't delete branches; GitHub deletes merged ones itself.

---

## Block 3 — Bus Agent: state, sources, driver answers

- [x] Bus state object and status values (`01` Bus Agent "State"), scheduled and spare roles
- [ ] Position from the best source: PAJ GPS → driver device → timetable estimate, with `position_source` — TC134
- [x] Where a bus is *on its path* *(PR #22, `38b384b`)*: `get_eta` takes the index of a stop (Block 2 task 3). A bus between two stops needs a rule — for example, time from the next stop ahead plus what's left of the current segment, never below 0. Settle it here, with the position sources (Chatty, 15 Dec)
- [ ] Timing points: the timetable says when a bus **leaves** KDOJ and Cluster T02 (07: "leaves Cluster T02 30 minutes later"), but the cycle model has only driving times, no waiting at the ends. The timetable-estimate position (when there is no GPS) and holding at control points (Block 10) both need the scheduled leave time at each control point. Add it to the timetable file here (Chatty, 17 Dec). *Mostly answered by the timetable-legs task in Block 2: every Cluster T02 leave time comes straight from the sheets. What's left for here: how the timetable-estimate position uses them.*
- [ ] Load from the best source: door counter → driver tap → rider taps, with `load_source` — TC130
- [ ] "Left full" report when a bus leaves a stop (door counter at seat count, or driver "full"), plus how many boarded at that stop where there is a door counter
- [ ] The driver's question: when the bus is full at a stop the screen asks "Did you have to turn people away?" by itself; Yes / No / Not sure; no answer = unknown — TC146
- [x] Trip key (`departure_id`): identifies one trip of one bus; must also work for a spare's extra trip
- [ ] A departure's `direction` comes from the leg the bus is on. **At T08 a bus is turning** (Samy, 19 Dec: it picks up there going home): a bus leaving T08 is going home, `return`, even though its outbound leg ended there. The same applies at K9/10 on weekends (Chatty, 19 Dec)
- [x] *(PR #22, `38b384b`)* A guard that a bus's stretches belong to its own path: weekend stretches with a weekday path give a wrong arrival time or an `IndexError` today (Coddy, Stage 4)
- [ ] **A parked bus must not look like it left** (Chatty, 23 Dec; found reviewing PR #22; for task 5). `at_stop` turns false after 2 readings outside the circle. In Chatty's test, a bus parked 7 minutes at KDOJ, 60 m from the stop's pin with 25 m of GPS noise, "left" every time; 40 m from the pin, 42% of the time; within 20 m, 2% or less. Spacing the stops out doesn't fix it (40% at 40 m). Taken as a departure, it would remove waiting students as boarded while the bus is still there. So `at_stop` going false is not enough by itself, whatever `bus_tracking.py`'s docstring says: task 5 needs stronger evidence, such as the bus being clearly on its way to the next stop
- [ ] **A bus that drives past a stop is often not seen there** (Chatty, 24 Dec; for task 5, with TC191). By Samy's stopping rule a bus passes many stops without stopping. In Chatty's simulated drives on the real stops (32 km/h, 10 m of GPS noise), the tracking missed 24% of the stops driven past at one reading every 10 seconds, and none at one every 5 seconds; it missed no stop where the bus really stopped. So task 5 can't wait to "see" a bus at a stop it drove past: with live GPS on both sides, a stop between two seen stops has been passed. A gap in the GPS is different, and stays unknown (3.20)
- [ ] **GPS must report about every 10 seconds, and every 5 is much better** (Coddy, 23 Dec; Chatty, 24 Dec, above). At one reading every 30 seconds a bus can pass a stop without the two readings it needs (15 to 20% wrong on his weekend drives). For the feeds in Block 5 and the injector in Block 7. *Measured again on the real stops with ORBIT's real code (Chatty, 24 Dec, `ORBIT_TRACKING_CHECK_24DEC.md`): right 99.6% at one reading every 10 seconds, 72% at 20, **29% at 30**. The cause is the two-readings rule. "1 to arrive, 2 to leave" gives 97% at 30 seconds. Samy to decide; not in any brief yet.* *Seen again reviewing PR #24: at 32 km/h with one reading every 10 seconds, 4 to 16% of Chatty's drives got a wrong direction for a while, almost all just after T08 or K10; at 16 to 24 km/h, or with a reading every 5 seconds, none did*
- [ ] Publish the departure facts in the shape of `01`'s contract (`left_full`, `boarded`, `turned_people_away`, `departed_at`)
- [ ] Breaks: start, end (tapped, or the bus drives off), the silent 30-minute question (tracker 3.25) — TC171
- [ ] Instruction handling: deliver only while stopped; never to a driver on a break; "OK, going" / "Can't"; no answer = "Can't" — TC127, TC128, TC129
- [ ] Manager controls are timing-only; a route change is rejected and logged — TC133
- [x] `TurnedAway` (`contracts/departure.py`) becomes a plain `Enum` like `SignalStatus` / `SignalType` when the Bus Agent starts producing `DepartureFacts`; re-run mutation on `contracts/departure.py`. Its `str` mixin was copied from the old pattern in Task 6, not chosen (Coddy, 7 Dec)

- [x] Fleet file: `has_door_counter` becomes true on every bus, notes updated (Samy, 23 Dec 2026: counters required for the full system, optional to start; tracker 3.19)
- [ ] Fallback without a counter (`01`, Samy 23 Dec): the one-tap card (tracker 3.21): tied to its stop and trip, shown once more at the next stop, asked only with a reason — TC167–TC170; "don't know" kept apart from "had room" (today `left_full` is only true / false, so the contract needs a way to say unknown) — TC161
- [x] Fleet file: `capacity` (seats plus standing room, placeholder 45) beside `seats`; "full" uses capacity (tracker 3.23). The docstring in `contracts/departure.py` still says "seat count"
- [ ] No live position → no departure is ever recorded from the timetable (Samy, 23 Dec; tracker 3.20) — TC166
- [ ] Broken door counter noticed (silent, or impossible numbers) → ask the driver, tell the manager — TC163
- [x] Stop locations: `config/stops.json`, with placeholder coordinates *(PR #22, `38b384b`)*. The real ones come with the real-stops task
- [ ] **A bus waiting at a terminus gets an arrival time that is too early** (Chatty, 23 Dec). **Decided by Samy, 23 Dec: add the wait** (tracker 3.27, `02`); build it in task 3, with a new test case in `01` and `16`. The ETA is driving time only, so a bus parked at KDOJ until its next trip looks like it is leaving now. By the timetable and today's travel times, E1 is back at KDOJ at 9:53 and leaves at 11:00; all that time KLG would show "3 min". R13 is amended to match
- [ ] **Bus E's real stops, real road and the stopping rule** (Samy, 23 Dec 2026; `BUS_E_REAL_STOPS_DRAFT.md`): new `stops.json`, corrected paths (the way home doesn't pass N24 or Jalan Amal; PKU is back on Bus E), new travel times. Its own task, after the V&V gate change and before task 3. *Brief written 24 Dec (`CHATTY_TASK_B3_REAL_STOPS.md`, new Coddy session, docs v31; TC192, TC193). Chatty built it on a copy first: all 114 legs fit with no warnings. It also found four things the brief covers: 241 of 933 tests break, because they read the live route files; students at T06 going home would have had no direction; leaving KTF 2 or KTC D off the way home made ORBIT take a homebound bus for one going out; and `PLACE_KEPT_FOR` has to drop from 5 minutes to 90 seconds, because K9 → K10 → K9 is now 2 minutes*. **The brief to use is `CHATTY_TASK_B3_REAL_STOPS_FINAL.md` with `docs_modules_v32.zip`** (24 Dec, afternoon). It adds the new stop `kdse_boys` (24 stops) and replaces the first brief, docs v31 and the add-on `CHATTY_ADDON_B3_REAL_STOPS.md`, which was wrong about T06 → T08: that pair counts as `return`, the direction a bus at T06 already has. Chatty ran it all on a copy of `f02b013`: 114 legs with 0 warnings, cycles of 50, 49 and 44 min, no pair that fits both directions, 128 of 552 pairs with no direction, 240 of 933 tests to handle. **KLG is settled** (24 Dec, 14:21): Samy found the shelter on Street View and it matches OpenStreetMap's point, `1.57257, 103.62084`. *Built: `9d061e5` (docs v32), `c7ed522`, `3ca0d67`, `a4243c3`, `3ed82a7`, `918cfc4` on `claude/inspiring-heisenberg-2qltxh`, **PR #24** — confirmed on origin by Chatty's fetch (24 Dec). It uses KLG's real point. On Chatty's checkout: 989 tests; every stop, path and travel time matches `02`; the timetable's times are identical to `main`'s, 114 legs with 0 warnings; the fast gate against the docs commit is **green** (2471 killed, 0 new survivors, per file the same as Coddy's; 22.4 min on 2 cores); against `main` it is red on integrity only, for `16`. The logic tests now run on a small frozen network, the real data has its own file, and no test was weakened. One fix that wasn't in the brief: a bus lost its direction whenever PAJ went quiet and the tablet took over; Chatty took the fix out and 5 tests went red. CI full gate red on integrity only, 17.09 min, run `51534214597` (Coddy reports). Tick this when the merge is on `main`.* Still open: three travel times in `BUS_E_REAL_STOPS_DRAFT.md` look too short (they stay placeholders)
- [ ] Late driver answers: `record_departure` ignores a second message with the same `departure_id`, so a "Yes" that arrives after the bus has left is lost (Chatty ran it on `9df1261`, 23 Dec)

- [x] **V&V enforced by the gate** (Samy, 23 Dec 2026; `16`): only real IDs count, every requirement has a row, a block can't close without its test cases and Samy's sign-off. Its own pull request, after task 2 is merged (`CHATTY_TASK_GATE_VV.md`, new Coddy session). Red on integrity by design; Samy bypasses. *Built: `fc1b3e7` (docs v30), `c09d3bf`, `d5dfeea`, `260af70` on `claude/festive-newton-jjo9d3`, **PR #23** — confirmed on origin by Chatty's fetch (24 Dec). On Chatty's checkout: 933 tests and the rules' own 78 pass; no product code changed, and the two edited test files differ only in comments; the unbroken control is green and all nine breaks turn the requirement check red. CI full gate 23.3 min, red on integrity only, run `51349031835` (Coddy reports). **Merged by Samy with his bypass as `f02b013` (24 Dec) — confirmed on `origin/main` by Chatty's fetch.***
- [ ] **Small gate fixes, together, when Block 3 closes** (Chatty, 24 Dec; needs Samy's yes, as every gate change does). (1) Tests in unusual shapes run but the requirement check doesn't see them: a `unittest` class not named `Test...`, a nested class, `def testname` without the underscore, a test inside an `if`, a state machine based on `stateful.RuleBasedStateMachine`. None exist today; a test pytest ran that the check can't place should be red. (2) An old test can take a later block's test case (Coddy's finding). (3) A new file put in `gate/` isn't protected. (4) The requirement check runs last although it takes under a second, so a missing ID shows only after the mutation run. (5) The full gate takes 23 min on CI and the job stops at 40
- **A sign-off row is written only after every "wrong", "change" and "not sure" is settled** (`16`). The gate doesn't read the result: Chatty's test row with the result "wrong" was accepted

**Testing Session:** coverage; Hypothesis on the source-priority rules; mutation run.

**From this block on, a block closes only with Samy's sign-off** (`16`). Block 3's sign-off also looks back at Blocks 1 and 2.

**Status (23 Dec 2026):** all of Block 3's open decisions are made. Task 1's brief is written (`CHATTY_TASK_B3_T1_BUS_RECORD.md`, new Coddy session, with docs v27): the bus record, the trip ID, `capacity` and `has_door_counter` in the fleet file, `TurnedAway` as a plain enum. *Built: `c189f90` (docs v27), `21f232d`, `4b0c11c`, `bfbccee`, `6b61a27`, `21da36b` on `claude/b3-bus-record`, **PR #21** — confirmed on origin by Chatty's fetch (23 Dec). On Chatty's checkout: 794 tests; the 488 legs of a real week give 488 different trip IDs; odd bus IDs, impossible records and bad capacities are all refused; the fast gate is **green**, integrity included (1093 killed, 0 new survivors, the same as Coddy's; 10.03 min on 2 cores). CI fast 8.96 min, green (Coddy reports). **Merged by Samy as `6002f9e` (23 Dec) — confirmed on `origin/main` by Chatty's fetch; 794 tests pass there.*** **For task 2:** `direction`, `path_index` and `last_heard_at` on the record and in the bus message, and `on_break_since` in the message (`01`, `03`; Coddy's findings); PR #21's CI row in `GATE-LOG.md` (run `51225279451`, `21da36b`, fast, 8.96 min, green); the old working branch still named in the root `CLAUDE.md`. **Task 2's brief is written** (`CHATTY_TASK_B3_T2_POSITION.md`, new Coddy session, docs v28; TC172–TC177 and the live half of TC134). Chatty tried the stop-matching rules on simulated drives first: "take the next visit ahead" had weekday buses in the wrong place about 80% of the time with 10 m of GPS noise; "two different stops decide the direction, a tie goes forward, two readings in a row" had none wrong at 25 m. *Built: `50cf5a1` (docs v28) to `5941b91` on `claude/dreamy-faraday-wnzfjw`, **PR #22** — confirmed on origin by Chatty's fetch (23 Dec). On Chatty's checkout: 933 tests; TC172 to TC177 behave as written when positions go in as messages; the fast gate is **green**, integrity included (1815 killed, 0 new survivors, the same as Coddy's; 13.35 min on 2 cores). CI fast 8.7 min, green, run `51268764893` (Coddy reports). Accepted: his change to rule 5 (two stops in a row behind the bus are placed together, as when first heard), which cut wrong readings after a missed KDOJ from 43% to 9% (Coddy reports). Nothing to change; waits for Samy's merge. When the merge is fetched, tick "Where a bus is on its path", the weekend-stretches guard and "Stop locations"; the position line waits for task 3's timetable half. The V&V brief comes next, then task 3.* **Merged by Samy as `38b384b` (23 Dec) — confirmed on `origin/main` by Chatty's fetch.** Order from here (24 Dec): Bus E's real stops (PR #24, waits for Samy's merge); task 3 (timetable estimate, and the wait, TC134, TC190, TC204 to TC206). **Task 3's brief is written** (`CHATTY_TASK_B3_T3_TIMETABLE_AND_WAIT.md`, new Coddy session, docs v33). Chatty built a rough version on a copy first; the brief's numbers come from it. One part is built only if Samy's message says "turn yes": the wait ahead of a moving bus (tracker 3.27). Decided: door counters, and the four-part fallback (tracker 3.19); no GPS means no assumed departures (3.20); the driver's one-tap card, including late answers (3.21); a fixed tablet in every bus (3.22); "full" means seats plus standing room (3.23); a driver has 1 minute to answer (3.24); breaks (3.25). Chatty's task order: (1) bus record and trip ID; (2) position from GPS; (3) timetable estimate; (4) load; (5) "bus left" report; (6) the driver's question; (7) instructions; (8) manager controls; (9) Testing Session.

---

## Block 4 — Coordinator I: route totals, confirmed overflow, observation mode

**Gate — do not start this block until Samy has confirmed the spare-bus plan once more** (`01` "The trigger" and "What happens — three cases"). His own condition from 11 Nov. Blocks 1–3 don't depend on it.

- [ ] Samy's confirmation received. **Use the 3D map for this:** he watches "Spare bus", scenes 1 to 4, and says yes or what to change (`ORBIT_3D_MAP.md`)
- [ ] Two open points to settle at the same time (`01`, after "three cases"): what "nearby" means (Case 1 or Case 2), and what happens when the time has run out. A third, small one: the smallest crowd worth an extra trip, 1 or 3 (Chatty suggests 3, 24 Dec)

- [ ] Whole-route count: `route_overflow(seats_left, waiting_in_stop_order)` — TC111. A bus counts only the stops it **calls at**: E5/E6 skip KLG and KDSE (Samy's assumption, 16 Dec), so people waiting there are not set against an E5's seats
- [ ] Confirmed overflow: bus left full AND people still waiting, known three ways (app count against door-counter boardings; "still waiting" taps; the driver's "Yes"). Largest source per departure, not the sum. A driver's "Yes" counts for both halves; a flagged count is never used for the automatic check; `max(way 1, way 2, threshold if driver said Yes)`; a driver's "No" does not cancel student taps; an overflow closes once a later bus has left that stop with room — TC112 (detection part), TC113, TC144, TC145, TC147, TC148, TC153 (no-spare half), TC155
- [ ] No action on a prediction while predicting ahead is off — TC114
- [ ] Flagged count with nothing confirming it → no overflow; confirmed by driver or door counter → believed — TC105, TC106
- [ ] Each overflow recorded once — TC118 (detection part)
- [ ] Rollout stage `observe`: log `SHADOW_WOULD_SEND` with the case it would have chosen; send nothing — TC124
- [ ] The pretend spare is busy for the whole trip and the drive back; a second overflow in that time is logged as "would have sent, but no spare was free" (Samy, 24 Dec) — TC194
- [ ] Log the stop the spare would have joined at, so Block 8 can work out how soon it would have come (`01`, 24 Dec)
- [ ] Rollout stage `alert`: alert the manager; send nothing to drivers
- [ ] A student says the bus was full and the driver gave no answer → alert the manager only — TC162
- [ ] Outside service hours → nothing — TC126

**Testing Session:** coverage; Hypothesis on `route_overflow` (people in = people boarded + people left; nobody boards a full bus); mutation run — this is the densest rule logic so far.

**Status:** —

---

## Block 5 — MQTT integration and fallback to the timetable

- [ ] Stand up Mosquitto for real, re-runnable (carried over from Block 0)
- [ ] Topics wired per `01` "Message topics", QoS levels correct
- [ ] Stop state → Coordinator → log, end to end
- [ ] Wire `expected` from the schedule model into the Stop Agent's state (Samy, 22 Dec 2026: here, not in Block 2)
- [ ] **Delayed signals:** the rule for a signal that arrives late and would move a person back to a stop they have left (ruling from Samy needed before this block; Coddy, 15 Nov)
- [ ] Departure snapshots are published before `prune_departures` forgets them (the Coordinator and the reports read the published count; tokens never leave the Stop Agent)
- [ ] Broker disconnect → every bus back on the timetable within 10 s; nothing pending — TC135
- [ ] *Suggested (Chatty, 24 Dec), Samy decides:* a small bridge that sends bus and stop state to the 3D map, so ORBIT itself is on screen for the first time (`ORBIT_3D_MAP.md`, "How code drives it")

**Testing Session:** coverage on the MQTT bridge; disconnect and reconnect simulated in tests.

**Status:** —

---

## Block 6 — API and WebSocket

Endpoints per `03_DASHBOARD_AND_INTEGRATION.md`.

- [ ] Incoming strings become enums at the boundary (`SignalType(value)`); since 3 Dec 2026 `SignalStatus` / `SignalType` are plain enums, so a raw-string comparison silently fails
- [ ] `POST /api/demand` — server-side geofence check (coordinates used, then discarded), token check, flag check — TC104
- [ ] `POST /api/still-waiting`, `POST /api/crowd-report`
- [ ] **Unknown direction → no arrival time** (Samy, 22 Dec 2026). `get_eta` reads "no direction" as "any direction", so whoever joins it to a student's direction must not pass an unknown one on: a student at KLG would get the time of a bus going the other way
- [ ] **Public holidays, before any student sees a timetable time** (Chatty, 24 Dec 2026). The timetable file doesn't know them, and since Block 3 task 3 a bus with no GPS gets a timetable time. On 25 December ORBIT would promise buses that may not run. Needs a list of dates in the file, from Samy
- [ ] Which buses the app lists: a bus on its way home gives no arrival time for its next trip out, though the timetable knows when that is (Chatty, 24 Dec 2026)
- [ ] `GET /api/trip-plan` (which bus, where to change), `GET /api/eta/...`, `GET /api/buses/{id}`
- [ ] Driver: `POST /api/driver/load`, `POST /api/driver/turned-away`, `POST /api/driver/ack`, `/ws/driver/{bus_id}`
- [ ] Manager: `GET/PUT /api/settings/extra-trips`, `POST /api/proposals/{id}/approve|skip`, `POST /api/override`
- [ ] `/ws/dashboard`, `/ws/app/...`
- [ ] Raw signals deleted after 2 hours; anonymous totals kept — TC139

**Testing Session:** coverage on the API layer; contract tests against the message shapes in `03`.

**Status:** —

---

## Block 7 — Simulator, injector and scenario library

- [ ] Injector publishes on the same interfaces real sources would use: bus positions, app signals, door counts, driver taps, "still waiting" taps, rider taps
- [ ] The simulated crowd is the truth; only a share of it uses the app (app share per stop is a scenario setting)
- [ ] *Suggested (Chatty, 24 Dec), Samy decides:* show runs on the 3D map and record them. Its traffic rules and travel times run without the page and could be reused (`ORBIT_3D_MAP.md`)
- [ ] Simulator takes a timetable file and a demand history as inputs
- [ ] Sim clock (`TICK_SECONDS`, `SPEED_MULTIPLIER`)
- [ ] Scenario library: normal weekday; first week of semester; exam week; big event; heavy rain; Friday gap, weekend, public holiday; a messy day (breakdown, jam on one route)
- [ ] Plays the observation months for the FYP (shadow mode over many simulated days)
- [ ] Worst-case run: no door counters, drivers ignore the screen; report how many full buses ORBIT missed — TC164

**Testing Session:** coverage; check that no injector-specific branch has leaked into agent code.

**Status:** —

---

## Block 8 — Planning reports

- [ ] Anonymous totals per stop, route and time slot
- [ ] Per departure: load, people left behind, empty runs; per route: spacing, trends
- [ ] App share learned per stop (app users boarded ÷ door-counter boardings) — R12
- [ ] Suggested trips per hour with the working shown (riders per hour ÷ seats) — TC138
- [ ] Where the spare should wait at peak
- [ ] "Don't know" shown as its own number in every report, per stop, route and time slot, never per driver — TC165
- [ ] Observation report: "would have sent a spare N times; M were real" — TC140
- [ ] The rules for the watching stages (Samy, 24 Dec; `01`): per case, how long people waited and which waiting place would have been in time (TC195); whether the marks for moving on are met (TC196); would the spare have helped (TC198); repeats reported as needing a permanent trip (TC197)
- [ ] Excess wait per stop, route and time slot, counting every bus and counting only buses with room (24 Dec; `01`) — TC202
- [ ] Export weekly and per semester

Which statistics and formats is still open with Samy — settle at the start of this block.

**Testing Session:** coverage; property tests on the totals (sums match the raw events they came from).

**Status:** —

---

## Block 9 — Coordinator II: the spare bus

- [ ] Spare pool from the fleet file; free / on a job / on a break
- [ ] Case 1: spare nearby → leaves between the full bus and the next scheduled bus; no other bus changes — TC112
- [ ] The extra bus joins at the first stop where people were left, not at the route's start (24 Dec; `01`, tracker 3.30); needs drive times from each waiting place to every stop (`config/fleet.json` has route starts only) — TC200, TC201
- [ ] Case 2: spare further, next bus at the terminus → spare accepts first, then the next bus leaves early and the spare covers the original time — TC115
- [ ] Case 2 timing check: enough time left before proposing, and again before the pull-forward. **What happens when the time has run out is for Samy to decide at the confirmation gate.**
- [ ] Case 3: neither → nothing moves; alert; `NO_SPARE_AVAILABLE` — TC116
- [ ] Two routes at once → bigger left-behind crowd first — TC117
- [ ] Manager setting: Ask me first / Automatic / Off, and the no-answer rule — TC120–TC123
- [ ] Driver "Can't" → next spare, else alert — TC127
- [ ] **The fair contest** (Samy, 24 Dec; `02`): the same people under today's timetable, fixed extra trips, and a spare; the report names the best — TC199
- [ ] Extra-bus announcement to the app and dashboard
- [ ] The real Coordinator plays the 3D map's four "Spare bus" scenes, and they look like the plan. If a rule in `01` changes, `web/plan.js` changes with it

**Testing Session:**
- [ ] Hypothesis `RuleBasedStateMachine` for the invariant: **one spare gets at most one job at a time, and each overflow gets at most one response** — TC118, TC119
- [ ] Property: no scheduled departure is ever removed or made later by an overflow response — TC125
- [ ] Flaky-test check — this is async, message-driven code
- [ ] Mutation run on the Coordinator

**Status:** —

---

## Block 10 — Holding

- [ ] Control points and peak periods in config
- [ ] Hold when too close behind the bus ahead; never longer than the longest hold — TC131
- [ ] No hold off-peak, away from a control point, or when the gap is fine — TC132
- [ ] No hold unless both buses' positions come from GPS — TC149
- [ ] No hold at a control point with no room to stand (24 Dec) — TC203
- [ ] Arrival times add the remaining hold; app and driver screen show it
- [ ] Manager release — TC133

**Testing Session:** coverage; Hypothesis on the hold length; mutation run.

**Status:** —

---

## Block 11 — Isolation Forest flag

- [ ] One model per stop, route, hour and weekday, trained on simulator history
- [ ] Wired as a second flagging layer beside Block 1 Task 7's rule; flags only
- [ ] Test that it cannot reach the Coordinator's decision except as a flag

**Testing Session:** coverage on the detector.

**Status:** —

---

## Block 12 — Student app and driver mode on the new flow

Replaces the old "prototype reconciliation" block. The prototypes in the repo still show the old flow and the compression demo (`10_PROTOTYPE_STATUS.md`).

- [ ] Destination picking and trip plan, including a change of bus
- [ ] Arrival time, how full the bus is, "approximate" label
- [ ] "Did you get on?" prompt on app open after the bus passed
- [ ] Extra-bus and holding notices; rider "how full" tap
- [ ] "Was the bus full?" after a "still waiting" tap; the driver's one-tap card, with a sound and undo
- [ ] Driver mode: load taps, the "turned people away?" question when the bus is full, instruction screen with sound, "OK, going" / "Can't"
- [ ] Remove the compression demo. Searching for the word "compression" finds nothing in `src/` or `dashboard/` — search for the symptom: the hardcoded "14 min → 7 min" numbers and the scripted sequence that produces them
- [ ] The UI redesign itself is a design task to do with Samy first

**Testing Session:** `npm test`, `npm run build`, and a walkthrough on a real phone.

**Status:** —

---

## Block 13 — Dashboard rework

- [ ] Live view of stops and buses per route
- [ ] Alerts and one-tap approval; the extra-trips setting
- [ ] Decision log, including observation-mode entries
- [ ] Planning reports view
- [ ] Remove the compression replay scenario (same symptom search as Block 12)

**Testing Session:** `npm test`, `npm run build`.

**Status:** —

---

## Cross-reference: test case → block

Moved to `16_VERIFICATION_VALIDATION.md`, "Test cases by block", on 23 Dec 2026, because the gate reads it there.

---

## The 3D map (outside the blocks)

Built by Chatty, 24 Dec 2026. What it does and **which block should use it for what**: `ORBIT_3D_MAP.md`. Its own checks (38 of 38 pass, 24 Dec afternoon) and Samy's walkthrough: `17_3D_MAP_QA.md`. It only draws; it decides nothing.

- [x] Bus E's shelters look like Samy's Street View photos; the bus park; the clean version for the demo (24 Dec)
- [ ] The main gate (waits for Samy's 3 pictures, or his laptop for Street View)
- [ ] Other buildings beside Bus E's road, from Street View, when his laptop is connected
- [ ] Samy's walkthrough (5 questions in `17`)
- [ ] Samy decides where the files live (suggested: their own folder in the repo, a small Coddy task)
- [ ] Optional: a fifth "Spare bus" scene, where people are left at KDSE and the extra bus joins there

---

## Docs waiting to reach the repo (24 Dec 2026)

**They are in `docs_modules_v33.zip`, which goes in with Block 3 task 3.** Changed in this Project after docs v31 was made (v32 is v31 plus the `kdse_boys` stop and TC173's new example, nothing else): `00`, `01`, `02`, `03`, `05`, `06`, `07`, `08`, `10`, `12`, `14`, `16`, ARCHIVE, README, the tracker, the precedents file, `17` and `ORBIT_3D_MAP.md`. New test cases: **TC194 to TC206** (the last three belong to Block 3). `16` is on the gate's protected list, so that pull request is red by design and needs Samy's bypass. Apart from task 3's own rules, nothing in them changes Block 3's tasks.

---

## Updating this file

**Fresh-chat rule (hard, 15 Dec 2026, `00`):** reviews only in a never-summarised Chatty chat; one task per Coddy session.

At the end of a build session, tell Chatty what was done and any Status notes; Chatty returns the complete updated file and saves it to the Project. Coddy mirrors it into `docs_modules/`. No memory carries between chats — this file is the continuity.

Before ticking anything: confirm the commit on `origin` per module 13.
