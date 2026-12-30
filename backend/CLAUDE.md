# ORBIT MAS Backend — Claude Code Instructions

For the complete brief (architecture, process, reporting protocol), read `AGENTS_BACKEND.md`
at the repo root. This file contains the essential rules that must be in context for every
backend session. **Design locked 11 Nov 2026; modules in `docs_modules/` dated 13 Nov 2026 win
over anything older; Samy's Block 3 decisions of 23 Dec 2026 (tracker 3.19 to 3.27) are in them.**
Full agent spec: `docs_modules/01_AGENT_DESIGN.md`. Requirement IDs
(S1…, D1…, M1…, R1…, N1…): `docs_modules/14_SYSTEM_REQUIREMENTS.md`.

## What you're building

Multi-Agent System backend in `backend/`: three agents over MQTT, a FastAPI API layer, a
NetworkX route map, data files for the timetable and fleet, and a software-in-the-loop simulator.

| Agent | Job |
|---|---|
| **Stop Agent** | One per stop-and-route pair. Keeps the count of who's waiting. Reports every tick, whatever the level. Never decides anything about buses. |
| **Bus Agent** | One per bus, spares included. Owns position, load and hold; runs the driver screen; carries out instructions. |
| **Coordinator** | One. Watches each route's total against the coming bus, owns the spare pool, decides which confirmed overflow gets the spare. |

Simulation scope: Bus B, E, F. Bus E is built first (reference implementation).

## Non-negotiable rules

| Rule | Detail |
|---|---|
| **Never take a departure away** (N1) | No scheduled departure is removed or made later by an overflow response. The only early move is a pull-forward, and only when a spare covers the original time and the spare's driver accepted first. |
| **No rerouting** (N2) | Buses never change routes or stops. A spare on an extra trip drives the route's normal path. |
| **Arrival compression is forbidden** (N3) | Removed design error. Do not implement, reference, or create anything named `*compression*` or `ARRIVAL_COMPRESSION*`. See `05_GROUNDING_CHECKLIST.md` Trap 11. |
| **Confirmed overflow only** (R5, N4, N5) | Act when a bus really left full AND people are really still waiting. "Still waiting" is known three ways, each recorded against the departure that left them: the app count against door-counter boardings; students' `still_waiting` taps (a late tap always counts, as one person — any tap from a person ORBIT has lost track of puts them back); the driver's "Yes" (or "Full, left people behind" on the card). A student's "yes, the bus was full" only alerts the manager; it never confirms. A tap attaches to the last **full** departure after the person started waiting (never to a bus that had room; never to a bus that left before they arrived). Per departure take the **largest** source, never the sum; a driver's "No" does not cancel student taps (logged). Nothing can confirm it → send nothing, log `LEFT_FULL_UNCONFIRMED`. No spare once a later bus with room has passed — the overflow is closed (Coordinator). Never on a prediction, never on a demand level, never on a flagged unconfirmed count. |
| **"Full" means capacity** (R2, 3.23) | Seats **plus standing room**: nobody else fits. Not 28 seats taken. Used for "left full", the room left on a coming bus and "will I fit". `seats` stays its own number. A load above capacity is kept as it came. **By the door counter a bus left full from capacity minus 3** (42 of 45, 58 of 61; `FULL_MARGIN`): counters miss a few people. Not the old 85% rule. |
| **When a bus has left a stop** (R3, R5, TC166, TC191) | Built in `agents/bus_departures.py`. `at_stop` going to `False` is **not** a departure: a parked bus drifts in and out of the circle. It has left when 2 readings in a row are 200 m nearer to the next stop on its road than this stop is (half the way if shorter), or when it is seen at another stop. `departed_at` is the last reading at the stop. Stops passed between two seen ones get their own report. No live position → no departure; after a gap over 90 s ORBIT starts again and reports nothing from before or inside it. Only stops the bus calls at, only on a trip; the trip is picked at its first stop and kept. Not sure → report nothing. |
| **`left_full` can be "don't know"** (R2, 3.19) | `None`, never "had room"; the Stop Agent never blames such a bus. In order: drove past with nobody at the doors → as at the stop before, if known; the driver's "full" tapped at that stop, or the counter → `True`; the counter shows less, or he tapped "half" or "empty" there → `False`; else `None`. Riders' taps never decide it. `boarded` is `None` when no working counter says, 0 when ORBIT saw the bus drive past. |
| **Load: best source first** (R2, 3.19) | Door counter, then driver tap, then rider taps; the source goes with the number. Counters are required on every bus for the full system, optional to start; the driver is the backup. A counter that goes silent or gives impossible numbers is broken: ask the driver, tell the manager (`counter_fault`, `counter_fault_since`). Built in `agents/bus_load.py`: the counter's sum starts at KDOJ (position 0) only: at 0 if ORBIT saw the bus arrive and heard the counter within 3 minutes of that, or before the bus's first trip of the day; the old sum goes on if the arrival was missed but the counter kept talking; otherwise "don't know" until the next KDOJ. No known start = no number, and a counter that never spoke is broken, never 0. A counter quiet for more than 90 s when a departure is found isn't used until it speaks again; a tap is gone when the bus turns. A rider's tap is never hearing from the bus. |
| **"Don't know" is a real answer** (3.19) | Kept and reported as its own answer, per stop, route and time slot, never per driver. Never dropped, never read as "no", "had room" or 0. |
| **The timetable never counts as "the bus left"** (R3, 3.20) | No live position → no departure recorded, nobody removed as boarded. The app says live tracking is off and gives the timetable time. An estimated place has `at_stop` `None`, always (the record refuses anything else), and never feeds the GPS tracking. |
| **Levels are colours** (R1) | LOW / MEDIUM / HIGH / CRITICAL are display only. They trigger nothing. Stops report on every tick at every level. |
| **CP and Jalan Amal count** (S6) | App signals at those stops count like anywhere else. The only special case: no schedule-based `expected` number is produced for them. "Interchange node" is a routing word in module 02 — never reuse that list for anything about demand. |
| **One person, one book at a time** (S4, S6) | A token is in at most one stop-and-route book at any moment. A signal for a different stop or route **moves** the person in one step (change of bus at CP; change of mind at the same stop): out of the old book (its departure history is kept), one `WAITING` record in the new one with both times = now. Enforced above a single book by `apply_signal_anywhere`. Open: delayed / out-of-order signals (Block 5). |
| **Flag, don't drop** (R10) | A strange count is flagged and kept, never deleted. Believed if the driver or door counter agrees. |
| **One job, one response** (R8) | One spare gets at most one job at a time; each overflow gets at most one response. (Replaces the old claim-lock.) |
| **Three cases, in order** (R6) | Spare nearby → leaves between the full bus and the next scheduled bus. Spare further and next bus at terminus → spare accepts first, then next bus leaves early and the spare covers its time. Neither → nothing moves; alert the manager; log `NO_SPARE_AVAILABLE`. |
| **Holding is for spacing only** (R9) | Hold 1–2 min at a control point, at peak, when too close behind the bus ahead — and only when both buses' positions come from GPS (never on a timetable estimate). Never for a queue. |
| **Driver is asked, never expected to remember** (D1–D4, N6) | **Working door counter:** when the bus is full the screen asks "Did you have to turn people away?" Yes / No / Not sure. **No working counter** (3.21): one card instead, Has room / Full / Full, left people behind; "Full" alone = full, unknown whether anyone was left. The card keeps its own stop, time and trip, so a late tap counts for that stop. Shown only while stopped at a bus stop and only with a reason; missed, it comes back once at the next stop, then "don't know". "Not sure" or no answer is unknown, never "nobody was left". |
| **Instructions** (D2–D4, N6, 3.24) | Only while stopped, never on a break. "OK, going" or "Can't"; no answer within 1 minute of it being on his screen = "Can't". "Can't" is final for that instruction; a driver who misses one stays free for the next. |
| **Breaks** (D3, 3.25) | Start when he taps "On break"; end when he taps "Back" or the bus drives off. Still parked after 30 minutes: a silent "Still on break?"; no answer = still on break. The manager sees since when. |
| **Manager controls are timing-only** (M5) | hold / release / cancel extra trip / return to schedule. A route change is rejected and logged `OVERRIDE_REJECTED`. |
| **ETA is plain travel time, plus the wait of a bus that is early for its next trip, plus any hold** (R13, 3.27) | `agents/bus_timetable.arrival` is what a student is told; `get_eta` is the driving part and uses `base_time`. The wait counts where the bus is parked and at a leg's start it still has to pass (T02, K10), for someone at that start too: the time is when the bus leaves (Samy, 24 Dec 2026). No trip left: no arrival time. No live position: the timetable's time, labelled approximate, with the time it is due. Queue-adjusted edge weights must never feed arrival times. A busy stop never gets a shorter time. |
| **Only one AI/ML component** (N9) | Isolation Forest to flag strange counts. It never deletes, never decides. No other ML/AI in the decision path. |
| **The app is never required** (N7) | Zero app users must still work: a driver's "Yes, I turned people away" is enough on its own. |
| **Fallback to the timetable** (N8) | Broker or Coordinator down → every bus runs its timetable, nothing left pending. |
| **Observation mode** (R11) | Rollout stage `observe`: decide, log `SHADOW_WOULD_SEND`, send nothing. |
| **Data, not code** (R15) | Timetable, buses, drivers, spare pool, control points, peak periods are config files. Adding a bus is adding a record. |

**Retired with the old design — do not use:** Hold/Early Departure for a queue, six-step Bus
Agent hierarchy, 85% capacity lock, 12-min protected window, 15-min headway gap, 8-min early cap,
5-min min headway, 0.6 utility score, 30% adoption threshold, `app_count / adoption`, 1.5×
missed-bus weight, `NO_INTERVENTION_AVAILABLE`, `new_route_vector`, claim-lock, keepalive
broadcasts, "CP and Jalan Amal never signal", test cases TC01–TC17 (now TC101 onward in `01`).

## Placeholder constants

Keep these in one location (e.g. `config/thresholds.py` or the config JSON files), marked as
placeholders, never presented as settled:

| Value | Placeholder | Status |
|---|---|---|
| Seats per bus | 28 | Not finalized |
| Capacity per bus (seats plus standing room) | 45 | Placeholder, not measured; `config/fleet.json` |
| Demand level cut-offs | 5 / 16 / 31 | Display colours only |
| Hold: "too close" gap and longest hold | 1–2 min idea | Not set |
| Manager answer timeout | N minutes | Not set |
| Driver's answer limit; when the sound repeats | 1 min; 30 s | Set by Samy (3.24); a setting |
| Break length before "Still on break?" | 30 min | Set by Samy (3.25); a setting |
| Undo for a wrong tap on the card | a few seconds | Not set |
| Left-behind people that justify an extra trip | 1 | Placeholder; a driver's "Yes" always meets it |
| Signal expiry; token rate window | 30 min | Starting value |
| Strange-count rule | > 3× `expected` **and** ≥ 10 people | Starting values; no `expected` → never flagged |
| How long a GPS position is live; how long a source may be silent | 90 s | Starting value (`POSITION_LIVE_FOR`) |
| Readings in a row before a stop counts, or is left | 2 | Starting value (`STOP_READINGS`) |
| How long a bus's place is kept with no position | 90 s | Starting value (`PLACE_KEPT_FOR`); must stay below the shortest drive between two visits to one stop (2 min: K9, K10, K9) |
| How far from the pin a waiting bus still counts as parked | 2 × the stop's radius | Starting value (`PARKED_WITHIN`); for arrival times, and whether ORBIT saw the bus come to KDOJ; never for departures |
| How long a timetable time that has just passed still counts, as 0 min | 5 min | Starting value (`DUE_KEPT_FOR`) |
| How far a moving bus may be from a leg's own time and still be on that leg | 30 min | Starting value (`ON_LEG_WITHIN`); half the hour between two legs |
| How long a door counter may be quiet before it is silent, if the bus has reached another stop too | 3 min | Starting value (`COUNTER_SILENT_FOR`) |
| Lowest and highest sum a working door counter can give | -5; 2 × capacity | Starting values (`COUNTER_LOWEST_SUM`, `COUNTER_MOST_CAPACITIES`) |
| How long a tap of how full the bus is counts, if the bus doesn't turn first | 10 min | Starting value (`TAP_KEPT_FOR`) |
| How much nearer to the next stop a bus must be to have left, for 2 readings in a row | 200 m, or half the way if shorter | Starting value (`ON_ITS_WAY_M`) |
| How early a bus may leave a trip's first stop and still be on that trip | 10 min | Starting value (`TRIP_EARLY`); earlier = driving empty |
| How far below capacity a door counter already says "full" | 3 people | Starting value (`FULL_MARGIN`) |
| When ORBIT "saw it drive past": readings no further apart than; at the stop for less than | 15 s; 25 s | Starting values (`DRIVE_PAST_READINGS`, `DRIVE_PAST_WITHIN`) |
| Faster than this no bus drives; ORBIT had it at the wrong stop | 25 m/s (90 km/h) | Starting value (`TOP_SPEED`) |
| Tap levels about empty / half / full, as shares of capacity | 0 / 0.5 / 1 | Starting values (`TAP_SHARES`) |
| Stop coordinates and radii (80 m; 100 m at CP, KTF 2, KTC A) | `config/stops.json` | Placed by Samy on a map (23 and 24 Dec 2026), 10 to 20 m of error; KTF 2 and Meranti overlap by 12 m |
| The box around the campus | lat 1.53–1.58, lng 103.61–103.66 | Starting value (`CAMPUS_LAT`, `CAMPUS_LNG`) |
| All travel times (`02`), spare pool size and waiting spots | — | Estimates / data files |

## Tests, requirements and closing a block

Rules and tables: `docs_modules/16_VERIFICATION_VALIDATION.md` (Samy, 23 Dec 2026). The gate's requirement
check enforces them; its rules are in `gate/requirement_rules.py`, their own tests in `gate/tests/`
(`python -m pytest gate/tests`, run by hand; the gate doesn't run them).

- **How a test names its ID:** at the start of the comment directly above it, before the first colon
  (`# TC141, R2: a new bus ...`), or right after `test_` in its name (`test_tc141_r2_...`). A state machine
  can carry it in its alias (`TestTC150... = ....TestCase`). An ID in the body doesn't count.
- **Only real IDs:** one that is in neither `01` nor `14` is red, even beside a real one. A bus or a stop
  that looks like an ID (S1, N24) goes behind the colon, or further into the name.
- A new test that checks no requirement says why: `# no requirement: <reason>`.
- **Name a test case only if the test checks it.** The gate sees the name, not the check. If a test covers
  half of TC146, say which half behind the colon, or name the requirement instead.
- **No work on a block's test cases before the block before it is signed off.** A new test that names a test
  case due after the current block in `16` is red.
- **Never write a sign-off or walkthrough row unless Chatty's message contains Samy's yes.** Never change
  `16`'s tables to get green; if a row looks wrong, report it.
- **At the end of each block,** the report lists every test case due in it (`16`, "Test cases by block") beside
  the test that covers it, with the input and the expected result that test uses. Chatty compares them with `01`.

## Code expectations

- Python 3.11+, type hints on signatures (tests pass on 3.11; a 3.12 venv is also fine)
- Small, single-responsibility functions — easy to property-test
- Tests alongside every task (pytest, in `backend/tests/`). Run from `backend/` with flat imports
  (`from agents.stop_agent …`, `from route_map.campus_graph …`; no `__init__.py`).
- Testing Session (coverage, Hypothesis, mutation run, flaky check) at the END of each block.
  Dev venv: `pip install -r requirements-dev.txt` (runtime deps stay in `requirements.txt`).
  Mutation tool: cosmic-ray (`backend/cosmic-ray.toml`; MutPy does not run on 3.11). Always run an
  unmutated control first, so "everything survived" cannot hide "nothing ran".
- Don't modify `src/` or `dashboard/` unless explicitly told to
- Check `docs_modules/12_BUILD_MILESTONES.md` for current progress before starting work
- Don't tick milestone boxes yourself — report completion for review. A box is ticked only
  when a later session has fetch-confirmed the commit on origin (module 13).
- Topic, event and endpoint names in `01`/`03` are proposals — if you change one, say so in the
  report so the module is updated.
- **Git (`13_GIT_PERSISTENCE_PROTOCOL.md`):** `git fetch origin --prune` first; push before the
  session ends; every report says "committed as `<hash>` on `<branch>`, pushed: yes/no".
  Every task gets its own branch from a fresh `origin/main`; Samy merges.
