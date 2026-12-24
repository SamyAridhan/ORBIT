# Module 01 — ORBIT Agent Design Specification
> Rewritten 13 Nov 2026 to the design Samy locked on 11 Nov 2026
> (`ORBIT_DESIGN_REVIEW_OPEN_DECISIONS.md`, section 3).
> **Replaced:** the six-step Bus Agent checklist, Hold-or-Early-Departure as a queue response, the
> 12-minute protected window, the 85% capacity lock, the utility score, adoption-rate scaling,
> "interchange stops never signal", and test cases TC01–TC17.
> **Still banned:** arrival compression (`05_GROUNDING_CHECKLIST.md` Trap 11).
> Words: "route" in this file is `corridor_id` in the code. A "spare" is a bus from the shared pool.
> Requirement IDs (S1, R6, N1 …) refer to `14_SYSTEM_REQUIREMENTS.md`.
> The rules below are locked. The smaller rules Chatty filled in while writing this file (one tap =
> one person; spare's driver accepts first; no answer = "Can't") were confirmed by Samy on 13 Nov 2026.
> **Amended later on 13 Nov 2026** after Coddy's sync report and Samy's rulings (tracker 3.16):
> three ways to confirm people were left behind; the driver is asked one question, not expected to
> remember a button; a late "still waiting" tap always counts; left-behind is recorded per
> departure; `expected` comes from ORBIT's own schedule model, not the simulator; no hold without
> GPS on both buses. The names of topics, events and endpoints are proposals Coddy may adjust;
> numbers marked placeholder are set at build time.
> **Further rulings, 13 Nov 2026 (after Coddy's Task 4 report):** any tap from a person ORBIT has
> lost track of puts them back as one person; a left-behind is recorded against the last bus that
> left **full** after the student started waiting, but sends no spare once a later bus with room
> has passed; one 30-minute setting for both the record's life and the one-signal-per-token window;
> the departure-facts contract between the three agents is written down.

---

## The idea in five lines

1. Stops count who is waiting for each route and report it all the time.
2. Buses report where they are and how full they are.
3. A Coordinator adds up each route and notices when a bus really leaves people behind.
4. If a spare bus can get there in time, it runs an extra trip. No scheduled bus loses its departure.
5. The fleet manager approves, the driver can refuse, and everything is logged for the planning reports.

**Principle: ORBIT never takes away a departure students are counting on. A spare bus adds capacity.**

---

## Agent overview

| Agent | How many | Job |
|---|---|---|
| Stop Agent | One per stop-and-route pair (e.g. KDOJ for Bus E) | Keeps the count of who's waiting. Reports all the time. |
| Bus Agent | One per bus, spares included | Owns its position, load and hold. Runs the driver screen. Carries out instructions. |
| Coordinator | One | Watches each route's total against the coming bus. Owns the spare pool. Decides which overflow gets the spare. |
| Schedule model | One (`backend/demand/`) | ORBIT's own estimate of the normal crowd per stop, route and time — the `expected` number. Part of the real system. Not an agent. |
| Crowd generator | One (simulation only) | Plays the real crowd in the simulator. Agents never read it or import it. |

**Why agents and not one program:** each stop and bus owns its own state and rules; a new bus is a new record, not new code; and if the Coordinator or the broker goes down, every bus simply runs its timetable.

**Simulation scope:** Bus B, E and F. Bus E is built first.

---

## Stop Agent

### Job
Keep the count of who is waiting at its stop for its route, and publish that state on every report tick — busy or quiet. (R1)

### What it counts

| Number | Where it comes from | Used for |
|---|---|---|
| `waiting_app` | Students who picked this route in the app at this stop and haven't boarded | Dashboard, route totals, planning |
| `left_behind` | Students who tapped "still waiting" after a bus left — recorded per departure, so ORBIT knows which bus left them | One of the three ways an overflow is confirmed |
| `expected` | ORBIT's own schedule model (`backend/demand/`): the class timetable pattern at first, ORBIT's own history totals once they exist | Dashboard ("expected about 20"), the strange-count check. **Never a trigger.** |
| `estimated_total` | `waiting_app` scaled by the app share learned for this stop | Display and reports, once the share has been learned. Later, predicting ahead. |

**One phone is one person.** The anonymous token rule (`08_STUDENT_APP_DESIGN.md`):
- An `initial` signal ("I'm waiting") is accepted once per token, per stop, per route, per 30 minutes. A repeat is ignored silently.
- `still_waiting` and `transfer` are **updates about a person ORBIT already knows**. They are always accepted, and they never add a second person.
- **Any tap from a person ORBIT has lost track of puts them back, as one person.** A `still_waiting` from a token whose record has expired (or was never received) creates the record. An `initial` from a token ORBIT had assumed boarded restores it, exactly like a "still waiting" — including being recorded as left behind when a full bus left after they started waiting (Samy: yes, 13 Nov 2026. The accepted rare wrong case: a student who boarded, came back to the same stop within 30 minutes and taps "I'm waiting"). Expiry is bookkeeping, not evidence that nobody is there. Every such tap still has to pass the at-the-stop location check.
- One 30-minute setting (placeholder): it is both how long a record lives and the one-signal-per-token window. While the record exists a repeat `initial` changes nothing; after it has expired, a new `initial` is a fresh person.
- Invariant: one token is never counted more than once at a stop and route.
- **One person, one book at a time** (Samy, 15 Nov 2026; built in Task 8 as `apply_signal_anywhere`). A token is in at most one stop-and-route book at any moment. A signal for a different stop or route moves the person: out of the old book, into the new one, in one step. This covers a change of bus (reaching CP) and a change of mind (picking another destination at the same stop). Simplification, accepted for now: a student whose destination is served by two routes from the same stop is counted for the one the trip plan chose.
- **Open — delayed signals** (raised by Coddy, 15 Nov 2026; ruling needed before Block 5). Ali has moved to CP. A "still waiting" he sent earlier from K9/10 arrives late and moves him back there. He is still one person, but at the wrong stop until his next tap. Today the latest signal processed wins. Candidate guard: ignore a signal for a different stop or route if it is older than the last time ORBIT heard from that phone — using the time the server received it, not the phone's clock.

Built shape (Coddy, Task 4): one record per token in a book per stop and route, with a status (`WAITING` / `ASSUMED_BOARDED` / `LEFT_BEHIND`). The invariant is then a property of the data structure. The record keeps **two times**: `started_waiting_at` (never refreshed — it decides which buses could have left them behind) and `last_heard_at` (refreshed by a "still waiting" or "changed bus" tap — it drives expiry). All taps go through one entry point, `apply_signal`.

`waiting_app` counts everyone who hasn't boarded: `WAITING` and `LEFT_BEHIND`. Only `ASSUMED_BOARDED` is left out.

Accepted limit: if a record has expired, a later tap starts a fresh one, so that person can only be attached to buses that leave after the tap. ORBIT does not claim a left-behind it can't support.

### When a signal stops counting
- The student's bus leaves and they don't say "still waiting" → assumed boarded, removed. (No answer = boarded. Locked.)
- **Unless the door counter says otherwise:** if that bus left full and fewer people boarded at the stop than app users were waiting, the difference stays in the count — no more people are removed as "boarded" than the door counter saw board (Way 1 in "The trigger").
- They tap "still waiting" — even late, even after ORBIT had assumed they boarded → they are put back, as one person.
- The signal gets too old (30 minutes is the starting value; placeholder).

### Who was left behind — the Stop Agent's part
**The record (for the planning report):**
- A "still waiting" tap is recorded against **the most recent departure of that route from that stop that left full after the student started waiting** (`left_behind_by_departure`).
- A bus can only have left behind someone who was already waiting when it left. A student who arrived at 7:35 was not left by the 7:30.
- If no bus has left full since the student started waiting, the tap confirms nothing. They simply missed a bus that had room: they stay in the waiting count.

**The trigger (for a spare, decided by the Coordinator):**
- A left-behind crowd asks for a spare only **until a later bus of that route has left that stop with room**. After that the crowd could have boarded, so no spare is sent.
- *Example:* the 7:30 leaves full and leaves Ali. The 7:40 comes with empty seats; Ali misses it. At 7:42 he taps "Still waiting". The record says "left behind by the 7:30" — true, and useful for the timetable report. No spare is sent — a bus with room has just been.

*The next two paragraphs are build details proposed by Chatty and built by Coddy in Task 6 (13 Nov 2026) as written. They are not Samy's rulings.*

**When a bus leaves — who is assumed to have boarded.** Only people who were already waiting when it left. With no door counter, all of them (no answer = boarded). With a door counter, only as many as it saw board — the longest-waiting first; the rest stay in the count. A later tap puts anyone back.

**The live state and the history are two things.** The live map (`left_behind_by_departure`) groups the people currently left behind by the last full bus that left them, so its sum is a number of people and nobody is counted twice. If the next bus leaves them too and they tap again, they move to that bus. The history — how many tapped against each departure — is kept in the per-departure snapshot, which only grows; that is what the Coordinator and the planning reports read.

**A snapshot per departure.** When a bus leaves, the Stop Agent keeps, for that departure: how many app users were waiting at that moment, whether that count was flagged as strange, and the "still waiting" taps that arrive later. The live count changes straight after (people removed as boarded, new arrivals), so the Coordinator needs this fixed number to compare with door-counter boardings (Way 1).

The Stop Agent only records. The Coordinator puts this together with the other two ways of knowing people were left behind — see "The trigger". For one departure the number is the **largest** of the sources, never their sum.

### Demand level — a colour, nothing more

| Level | Count | Meaning |
|---|---|---|
| LOW | under 5 | green |
| MEDIUM | 5–15 | yellow |
| HIGH | 16–30 | orange |
| CRITICAL | over 30 | red |

Levels are shown on the dashboard and in the app. **They trigger nothing.** The level uses the best count available: `estimated_total` once the app share is known, otherwise `waiting_app`. Cut-offs are placeholders.

### CP and Jalan Amal
- A student at CP or Jalan Amal who picks a bus in the app counts exactly like a student anywhere else. They show on the dashboard and in that route's total. (S6)
- The schedule-based `expected` number is **not** produced for these two stops. Seven routes pass through CP; with nobody using the app there, ORBIT can't tell who wants which bus, so it doesn't guess.
- Jalan Amal is two stops on Bus E (`jalan_amal_1`, `jalan_amal_2`; `02`). Both follow this rule.
- **Naming:** "interchange node" means a stop shared by more than one route in the route map (cp, jalan_amal, n24, ktc). That is a routing fact. It has nothing to do with the old "never signal" rule, which is gone.

### Transfers
The app handles a change of bus (`08`). The Stop Agent only sees the result: the student is counted for Bus C at K9/10, and when they reach CP they are counted for Bus E at CP and removed from Bus C's count. One person is never counted at two stops at the same time.

### Strange counts
A count that looks implausible is **flagged, kept, and shown** on the dashboard. It does not trigger anything on its own. If a driver or a door counter agrees (the bus really did fill), ORBIT believes it. (R10)

- First layer (rule, built in Task 7): flag when the count is more than three times `expected` **and** at least 10 people (so "expected 1, counted 4" is not flagged). Both numbers are placeholders. Where there is no `expected` (CP, Jalan Amal, or no model yet), the rule flags nothing — a known gap at those two stops, accepted because a count never acts alone. `expected = 0` is a real number: ten people where nobody was expected is flagged. The snapshot's flag uses the count at the moment the bus left.
- Second layer (AI, built later): an Isolation Forest per stop, route, hour and weekday. It flags; it never deletes and never decides.

```python
class DemandAnomalyDetector:
    """Flags a count as strange. Never drops it, never changes it."""
    def is_strange(self, stop_id, corridor_id, count, sim_time) -> bool:
        key = (stop_id, corridor_id, sim_time.hour, sim_time.weekday())
        if key not in self.models:
            return False            # no model yet -> the rule layer is the only check
        return self.models[key].predict([[count]])[0] == -1
```

**Scope boundary:** this detects odd input. It does not predict demand, does not choose a response, and is the only AI in the decision path. Reason for flag-not-drop: a filter built on a model goes blind on real unusual days (exams, events, rain).

### Learning the app share
During the observation months, ORBIT compares, per stop and route, how many app users boarded with how many people the door counter saw board. The ratio is the app share for that stop. It is stored as data and used only for `estimated_total` — and later for predicting ahead, if that is ever switched on. (R12)

Caution: "app users who boarded" is partly inferred from "no answer = boarded", so a student who closed the app and walked away counts as boarded. The learned share is therefore an upper bound. Fine for a display estimate; it must be corrected before anyone uses it to predict.

### State
```python
stop_id: str
corridor_id: str
waiting_app: int
left_behind_by_departure: Mapping[str, int]   # departure id -> "still waiting" taps (read-only)
left_behind: int              # derived: the sum of the map above
expected: int | None          # None at CP and Jalan Amal (enforced where the state is built)
estimated_total: int | None   # None until the app share is learned
app_share: float | None
level: DemandLevel            # display only
flagged: bool
last_bus_visit_time: datetime | None   # None until a bus has visited
```

### Rules
1. Publish state on every report tick, whatever the level.
2. Count app signals at every stop, CP and Jalan Amal included.
3. Don't produce `expected` for CP or Jalan Amal.
4. Flag a strange count; never drop it.
5. After a bus leaves, record "still waiting" students against that departure; drop the rest as boarded. A later "still waiting" tap puts a dropped student back.
6. Never decide anything about buses. The Stop Agent only reports.

---

## Bus Agent

### Job
Own its own state, show the driver what to do, and carry out instructions. It does not decide extra trips — the Coordinator does. It does decide its own short hold. Spare buses are Bus Agents with `role = spare`.

### Where is the bus — best source first (R3)
1. PAJ GPS feed
2. GPS from the driver's device
3. Timetable estimate — shown everywhere as "approximate"

**A timetable estimate never counts as "the bus left"** (Samy, 23 Dec 2026; tracker 3.20). With no live position no departure is recorded, so nobody is removed from the count as boarded. The app says live tracking is off and shows the timetable time.

### How full is the bus — best source first (R2)
1. Door counter (APC), where the bus has one
2. Driver tap: about empty / half / full
3. Riders tapping how full it is in the app

The source is carried with the number (`load_source`) so the dashboard and reports can show how sure ORBIT is.

**Door counters are required for the full system, optional to start** (Samy, 23 Dec 2026). The fallback below is for the early stage and for a broken counter.

**The fallback without a counter (Samy, 23 Dec 2026; tracker 3.19):**
1. **One card, one tap** (tracker 3.21). The driver screen shows the stop and time with three buttons: **Has room / Full / Full, left people behind**. On these buses it replaces the separate "turned people away?" question below. "Full" = left full, and unknown whether anyone was left. "Full, left people behind" = left full and "yes".
   - The card is tied to its stop, time and trip when it is created, so a late tap counts for that stop.
   - Shown only while stopped at a bus stop, never while moving or at traffic lights. It never covers an instruction.
   - Missed: it comes back once at the next stop, with a notification sound. Then "don't know": not treated as full, and not recorded as having had room.
   - Asked only with a reason: peak time at a busy stop, the bus was just full, the app shows a crowd there, or a student says the bus was full.
   - A wrong tap can be undone for a few seconds (placeholder).
   - A late answer updates the departure already recorded. It can still lead to a spare unless a later bus with room has passed.
2. A student who taps "still waiting" is asked **"Was the bus full?"**. If the driver gave no answer, a student's "yes" alerts the manager. It never confirms an overflow or sends a spare by itself.
3. A door counter that goes silent or gives impossible numbers is treated as broken: ORBIT switches to asking the driver and tells the manager.
4. "Don't know" is kept and reported as its own answer, per stop, route and time slot, never per driver.

### "Left full" and "turned people away"
When a bus leaves a stop, the Bus Agent reports whether it left full:
- the door counter shows the load at the bus's **capacity: seats plus standing room** (Samy, 23 Dec 2026: students stand until nobody else can get through the door; tracker 3.23), or
- the driver tapped "full".

Where the bus has a door counter it also reports how many boarded at that stop.

**The driver's question.** When the bus is full at a stop — the door counter says so, or the driver has just tapped "full" — the driver screen asks one question by itself: **"Did you have to turn people away at the door?" Yes / No / Not sure.**
- The driver never has to remember to start it.
- It asks only what a driver knows for certain. He can't tell who at a stop is waiting for which bus; he does know when he closed the doors on people trying to board.
- "Yes" confirms both halves of the trigger. That is what lets ORBIT work with zero app users.
- "Not sure" or no answer is "unknown".
- The driver answers about the bus; students answer about themselves. Neither is covering for the other.

### Holding — to keep buses spaced (R9)
A bus that has caught up too close to the bus ahead on the same route waits a minute or two.

- Only at a control point (a terminus or a major stop, listed per route in config), and only one **with room to stand without blocking other buses** (24 Dec 2026; tracker 3.30. Singapore holds only where nothing is obstructed; its drivers reported held buses blocking the bay).
- Only at peak frequency.
- Based on the gap to the bus ahead — not on being ahead of the timetable.
- **Only when both buses' positions come from GPS** (PAJ or the driver's device). If either is a timetable estimate, the "gap" is just what the timetable says, so there is nothing real to act on.
- `hold = min(wanted_gap − actual_gap, longest_hold)`. Both numbers are placeholders.
- The driver screen shows "Hold 2 min". The app shows "holding 2 min" to people on board and people waiting. The arrival time adds the hold that is left.
- The manager can release a hold.

For the record: the review's view was that holding has small value on this network; Samy chose to include it. It has nothing to do with queues.

### Instructions
The Bus Agent receives instructions and shows them on the driver screen:

| Instruction | From | Driver sees |
|---|---|---|
| Extra trip (spare) | Coordinator | "Extra trip — Bus E from KDOJ. Go now." |
| Leave early (pull-forward) | Coordinator | "Leave at 7:35 (5 min early). A spare covers 7:40." |
| Hold | The bus's own rule | "Hold 2 min." |
| Release, cancel, return to schedule | Fleet manager | "Carry on as scheduled." |

Rules for every instruction (D2–D4, N6):
- Delivered only while the bus is stopped. If it is moving, the instruction waits.
- Never sent to a driver on a break. A break starts when he taps "On break" and ends when he taps "Back" or the bus drives off. Still parked after 30 minutes (a setting), the tablet shows "Still on break?" with no sound; no answer = still on break. The manager sees since when (Samy, 23 Dec 2026; tracker 3.25).
- The driver answers **"OK, going"** or **"Can't"**. No answer within **1 minute** counts as "Can't" (Samy, 23 Dec 2026; a setting, tracker 3.24). The sound plays at once and again after 30 seconds. The clock starts when the message is on his screen, so never while the bus is moving. A driver who misses one stays free for the next.
- "Can't" is final for that instruction. The Coordinator tries another spare or tells the manager.

### States
```
Scheduled bus:  IDLE (at terminus) → COMMUTING → BOARDING → COMMUTING → … → IDLE
                                         ↘ HOLDING (at a control point) ↗
Spare bus:      STANDBY (at its waiting spot) → on an extra trip (same states as above) → STANDBY
Any bus:        ON_BREAK
                ("offline" is not a status: it is worked out from last_heard_at)
```

### State
```python
bus_id: str
role: Literal["scheduled", "spare"]
corridor_id: str | None       # None for a spare on standby
path_variant: str | None      # e.g. Bus E "via_n24" or "via_jalan_amal"
position: str | None          # last stop passed; None = don't know
position_source: Literal["paj_gps", "driver_device", "timetable"] | None
next_stop: str | None
direction: Literal["outbound", "return"] | None
path_index: int | None        # its place on its path: most stops are passed twice per cycle
at_stop: bool | None          # still at `position`, or has left it. Not in the message
segment_left: float | None    # between two stops: share of the way still ahead, 0 to 1. Not in the message
last_heard_at: datetime | None    # when ORBIT last heard from the bus, see below
load: int | None
load_source: Literal["door_counter", "driver_tap", "rider_taps"] | None
left_full: bool | None        # set when the bus leaves a stop; None = "don't know" (tracker 3.19)
turned_people_away: Literal["yes", "no", "not_sure"] | None   # the driver's answer; None = not asked or no answer
seats: int                    # 28 placeholder, from fleet data
capacity: int                 # seats plus standing room; 45 placeholder, from fleet data. "Full" means this
status: BusStatus | None      # what it was last known to be doing; None = never heard from
hold_remaining_s: int
on_break_since: datetime | None   # set only while ON_BREAK (tracker 3.25)
scheduled_departure: datetime | None
current_job_id: str | None    # spare only
```

**What the bus is doing, and whether ORBIT can hear it, are two facts** (found by Coddy, 23 Dec 2026). With `OFFLINE` as a status, a tablet that goes quiet during a break would wipe out "on a break". Built in Block 3 task 2 (PR #22): `status` keeps what the bus was last known to be doing, and `last_heard_at` says how old that is; "offline" is worked out from it. A bus never heard from has neither, and a bus ORBIT can't hear is never offered a job.

### Departure facts — the contract between the three agents
Every time a bus leaves a stop, these facts exist. Tests on any one agent fake the others' parts with this shape, so all three are built to it.

| Fact | Owner | Notes |
|---|---|---|
| `departure_id` | Bus Agent | Built in `backend/contracts/departure.py` (`DepartureFacts`, `TurnedAway`, `DepartureSnapshot`). Identifies one trip of one bus. Must also work for a spare's extra trip, which has no timetable slot. Format (Block 3 task 1, `make_departure_id`): `E1-20261223-0730-return`, and `S1-20261223-0732-outbound-extra` for a spare's extra trip. Built from the **scheduled** time on the campus clock, never the actual one; the same at every stop of the trip. An extra trip uses its instruction's `depart_at`, which must be a whole minute. Opaque to everyone else. |
| `bus_id`, `corridor_id`, `stop_id`, `departed_at` | Bus Agent | |
| `direction` | Bus Agent | `outbound` or `return`, from the leg the bus is on (the timetable's words). Added with direction of travel (`02`, 19 Dec 2026): a departure is recorded only in the count for its own direction |
| `left_full` | Bus Agent | Door counter at the bus's capacity (seats plus standing room), or the driver tapped "full" |
| `boarded` | Bus Agent | From the door counter; `None` when the bus has none |
| `turned_people_away` | Bus Agent | `"yes"` / `"no"` / `"not_sure"` / `None`. `"no"` and unknown (`"not_sure"`, `None`) must stay distinguishable |
| `waiting_at_departure`, `flagged_at_departure` | Stop Agent | The snapshot taken as the bus leaves |
| `still_waiting_taps` | Stop Agent | Taps recorded against this departure. Kept as the set of tokens inside the Stop Agent, so one person tapping twice counts once; only the count is published |

### If the broker or the Coordinator is down
The bus runs its timetable. No instruction is left hanging. (N8)

---

## Coordinator

### Job
Watch each route's total against the coming bus, own the spare pool, and decide which overflow gets the spare. One Coordinator serves all routes because the pool is shared.

### The spare pool (stated assumption)
- UTM re-designates some of its existing supplementary buses as a shared pool. No new buses.
- A spare belongs to no route and can serve any route.
- At peak it waits where trouble is most likely (for example KDOJ in the morning, the Cluster in the late afternoon), chosen from the planning data. Like an ambulance: it waits where it is most likely needed and goes wherever it is called.
- Pool size, waiting spots and the drive time from each waiting spot to each route start are data in a fleet file. Drive times to the other stops are needed too, since 24 Dec 2026 (where the extra bus joins); they can be worked out from the route map.

### Counting the whole route (R4)
One stop looking fine doesn't mean the route is fine.

> 28 seats. 15 waiting at KDOJ, 10 at KLG, 10 at KDSE.
> KDOJ: 15 board, 13 seats left. KLG: 10 board, 3 seats left. KDSE: 3 board, **7 left behind.**

```python
def route_overflow(seats_left: int, waiting_in_stop_order: list[tuple[str, int]]):
    """Walk the route in stop order. Return who gets left, and where."""
    left = {}
    for stop_id, waiting in waiting_in_stop_order:
        boarding = min(waiting, seats_left)
        seats_left -= boarding
        if waiting > boarding:
            left[stop_id] = waiting - boarding
    return left
```
The room left is measured against the bus's capacity (seats plus standing room; tracker 3.23). The 28 in this example, and in the test cases that say 28 seats or 28/28, stands for "the bus's capacity".

First version: nobody is assumed to get off before the last pickup stop. Refine with destination data later.

This number is shown on the dashboard and written to the log. **It does not send a bus by itself** — see the trigger.

### The trigger — confirmed first (R5, N5)

ORBIT acts on a **confirmed overflow**:

> a bus has really left full **and** people are really still waiting.

**The bus left full:** the door counter is at the bus's capacity (seats plus standing room), or the driver tapped "full".

**People are still waiting — three ways to know, none of which depends on anyone's memory:**

| Way | How | Needs |
|---|---|---|
| **1. Automatic** | The app says 10 people were waiting for Bus E at KDSE. The door counter says 3 got on and the bus is now full. So **at least 7** were left. Nobody taps anything. | A door counter on the bus, and app users at that stop. Never uses a count flagged as strange. |
| **2. Students** | "Still waiting" taps, recorded against the bus that left. A late tap counts. | App users |
| **3. Driver** | The driver answers **Yes** to "Did you have to turn people away at the door?" — a question the screen asks by itself when the bus is full. | A driver screen |

Why the driver is asked instead of given a button to remember: where reporting depends on drivers remembering, it gets under-used (Calgary Transit). Evidence for all three ways: `ORBIT_REAL_WORLD_PRECEDENTS.md` section 6.

Any one of the three confirms it. "At least" in Way 1 is deliberate: the counter also counts riders who don't use the app, so the true number left behind can only be higher.

**When nobody can confirm it** — no door counter and app users to compare, no "still waiting" taps, and the driver answers "Not sure" or nothing — ORBIT sends nothing. It logs "left full, unconfirmed" for the planning report and the buses run the timetable. With zero app users ORBIT still works whenever the driver answers Yes; it does not pretend to know when he can't tell.

**Predicting ahead comes later.** Sending the spare *before* a bus fills, from app numbers alone, is switched on only after the observation months show the predictions are right. It is a config switch, off by default.

**How big is the crowd:** the largest number any of the three ways gives. A driver's "Yes" has no number; it always counts as enough to act on.

```python
left_behind = max(way1_app_minus_boarded,        # 0 when there is no door counter or the count was flagged
                  way2_still_waiting_taps,
                  threshold if driver_said_yes else 0)
```
A driver's "No" does not cancel students' taps — they say they are there. A disagreement between sources is logged for the observation cross-check.

**An overflow closes** once a later bus of that route has left that stop with room: the people could have boarded. Late evidence for a closed overflow is still recorded for the planning report; it sends no spare.

**Smallest crowd worth an extra trip:** starts at **1** (placeholder). The manager's approval is the real filter; the number can be raised once the observation data shows what is sensible.

**Every source is checked against the others during the observation months** — driver answers against student taps against door counts — so ORBIT learns how far each can be trusted, the same way it learns the app share. No single source is trusted alone; door counters make errors too.

### What happens — three cases (R6)

1. **A spare is nearby.** It leaves **any time between the full bus and the next scheduled bus — the earlier the better.** No other bus changes its time.
   *The 7:30 leaves KDOJ full. The spare leaves about 7:32.*
2. **The spare is further away, and the next scheduled bus is already at the terminus.** The next bus leaves a few minutes early and the spare covers the original time.
   *The 7:40 leaves at 7:35. The spare arrives and leaves at 7:40.*
   Order matters: the spare's driver accepts **first**, and only then is the next bus told to leave early. A scheduled time is never left uncovered.
3. **Neither is possible.** Nothing moves. The manager gets an alert and the event is logged for the planning report (`NO_SPARE_AVAILABLE`).

An extra trip drives the route's normal path. It is not a reroute. (N2)

**Where the extra bus joins (24 Dec 2026; tracker 3.30).** It joins at the **first stop, in route order, where people were left behind**, and drives the normal path from there. It doesn't go to the route's start first unless that is where they were left. Singapore's operators and NUS add buses mid-route the same way. *Example:* people are left at KDSE and the spare is at the bus park. Straight to KDSE is about 6 minutes; by way of KDOJ about 11. In Case 2 the spare still goes to the route's start, because it takes over a scheduled departure.

**Open detail in Case 2 — to settle with Samy before Block 9 is built.** Between the overflow and the pull-forward instruction, time passes: the manager's approval, the spare driver's answer. The next bus may already have left on time. So the Coordinator must check that there is still enough time before it proposes Case 2, and again before it tells the next bus to leave early. What happens when the window has closed (fall back to Case 1 at the spare's real arrival time, or to Case 3) is not decided. In ask-first mode the manager's answer time eats into this window. *Both endings can be watched on the 3D map: "Spare bus", scene 4 (`ORBIT_3D_MAP.md`).*
- **Chatty's suggestion (24 Dec 2026, not decided):** look at the bus that left on time. If it left with room, the overflow is closed and the spare turns back. If it left full too, the spare leaves as soon as it arrives (Case 1).

**Open: what "nearby" means (found by Chatty, 24 Dec 2026, writing the map's scenes; for Samy before Block 4).** Step 5 below picks Case 1 whenever the spare can reach the start before the next scheduled bus leaves. A spare that can cover the 7:40 can by definition be there by 7:40, so Case 2 would almost never be chosen, although the example above expects it.
- *Example:* the spare is 7 minutes away. By step 5 it arrives at 7:38 and leaves at once as an extra bus, two minutes before the 7:40. In Case 2 the 7:40 leaves at 7:35 with the people left behind, and the spare takes the 7:40.
- **Chatty's suggestion (not decided):** choose the one that gets the left-behind people moving sooner, and pull the next bus forward only if it saves at least a few minutes (a setting, say 3).

### Steps the Coordinator follows

```
Confirmed overflow on route R
  1. Already answered?                       → yes: stop. (Each overflow gets one response.)
  2. Count flagged as strange and nothing
     confirms it?                            → yes: stop, log.
  3. Rollout stage = observe?                → log SHADOW_WOULD_SEND, stop.
     Rollout stage = alert?                  → alert the manager, stop.
  4. Manager setting = Off?                  → log, stop.
  5. Pick a free spare (not on a job, driver not on a break, bus stopped).
       Can it reach the joining stop (the first stop where people were left)
       before the next scheduled bus gets there?                              → Case 1
       Else: is the next bus at the terminus, and can the spare be there by
       that bus's original time?                                              → Case 2
       Else                                                                   → Case 3
  6. Setting = Ask me first → send the proposal with its reason. Wait up to N minutes.
       Approve → continue.   Skip → log, stop.
       No answer → follow the "if I don't answer" setting (Send anyway / Skip).
     Setting = Automatic → continue, and tell the manager.
  7. Send the instruction to the spare's driver.
       "OK, going" → the spare is on the job.
       "Can't" or no answer → try the next free spare (step 5). None left → Case 3.
  8. Case 2 only: now tell the next scheduled bus to leave early.
       Its driver says "Can't" → nothing is pulled forward; release the spare; alert the manager.
  9. Announce in the app ("Extra Bus E at KDOJ, 7:32"). Show on the dashboard. Log.
 10. The trip ends → the spare goes back to its waiting spot → free again.
```

### Two routes need the spare at once (R7)
The bigger left-behind crowd goes first. The other route gets Case 3 unless another spare is free.

### The invariant (R8)
> **One spare gets at most one job at a time, and each overflow gets at most one response.**

This replaces the old "at most one bus claims a stop" claim-lock. It is the target of the property-based test agreed with Huiming (`11_TESTING_QA_JBAGENTIC.md`).

### When ORBIT does not act
- No spare can make it.
- Nobody could confirm that people were left behind (see the trigger).
- The count is flagged as strange and nothing confirms it.
- The manager's setting is Off, or they tap Skip.
- ORBIT is in the observation stage.
- It is outside service hours (for example the Friday 12:40–14:00 gap).

Each of these is logged. For planning, an overflow nobody could answer is as useful as one that was answered.

### The manager's setting (M3, M4)
One setting. No per-bus or per-stop toggles.

- **Extra trips:** Ask me first / Send automatically and tell me / Off
- **If I don't answer within N minutes:** Send anyway / Skip

All three levels are built. Recommended default for real use: Ask me first. A proposal reads like:

> 7 left behind at KDSE on Bus E. The spare is at KDOJ. Send it? **[Approve] [Skip]**

### Manager controls are timing-only (M5)
Hold a bus, release a hold, cancel an extra trip, return a bus to the timetable. A message that tries to change a route is rejected and logged (`OVERRIDE_REJECTED`). There is no `new_route_vector`.

### Rollout stages (R11)
A deployment setting, not a manager toggle.

| Stage | Config value | What ORBIT does |
|---|---|---|
| 0 Observation | `observe` | Collects data. Decides what it would have done, logs it, does not act (**shadow mode**). Weekly report: "would have sent a spare 9 times; on 8 the bus really did leave people behind." |
| 1 Planning reports | `observe` | Same, plus the reports are used. |
| 2 Live alerts | `alert` | Tells the manager about confirmed overflows. Sends nothing to drivers. |
| 3 Instructions with approval | `act` + Ask me first | Full flow, the manager approves each one. |
| 4 Automatic | `act` + Automatic | Full flow, the manager is told. |

UTM gets value even if it only ever adopts stages 0–2. For the FYP, the simulator plays the observation months.

### Rules for the watching stages (Samy, 24 Dec 2026; tracker 3.29)
1. **When ORBIT may move on from watching.** At least 4 weeks watched, and in at least 8 of every 10 "would have sent" cases people really were left behind. Both numbers are settings and starting values. ORBIT reports whether the marks are met; a person changes the stage, never ORBIT.
2. **What it records for each case.** How long the left-behind people really waited (until a bus with room left their stop), and for each waiting place (KDOJ, T02, the bus park) whether a spare from there would have arrived in time, answer times included.
3. **The pretend spare is busy too.** After a "would have sent", that spare counts as on a job for the whole trip and the drive back (about 45 minutes for Bus E). A second overflow in that time is logged as "would have sent, but no spare was free".
4. **Repeats go to the timetable.** An overflow at the same departure on most days is reported as "needs a permanent trip", separately from the surprises a spare is for. What "most days" means is a setting (Chatty's starting value: 3 of 5 weekdays, not confirmed).
5. **Would it have helped?** Being right is not enough: ORBIT only says "would have sent" after an overflow is confirmed, so rule 1's mark is easy to reach. A case **helped** if the spare would have picked the people up at least 3 minutes before the next bus with room left their stop. To move on from watching, at least 5 of every 10 real cases must have helped. The 3 minutes and the 5 of 10 are settings (Chatty's starting values, not confirmed).
6. **A fair contest, in the simulator.** The same recorded people, played three times: today's timetable; the timetable plus the same bus and driver **on fixed extra trips**, as many as fit in the same duty hours, at the worst times; and the same bus and driver, same duty hours, as a **spare**. The report shows people left behind, their wait and the driver's hours for all three, and names the best one, **even when it isn't the spare**.

*Example.* Four weeks, 10 times "would have sent", 9 of them real: the mark is met. But 7 of the 9 were the 7:40 from KDOJ, so the report says "add a trip around 7:40", and the spare is judged on the other 2.

### How good the service is: excess wait (24 Dec 2026; tracker 3.30)
The number London and Singapore use to judge frequent buses. **Excess wait = how long students really waited on average, minus what the timetable promises.** 0 is perfect; Singapore calls about 1 minute good and 2 satisfactory. It needs only the departures, so it works with zero app users.
- Average wait at a stop = the sum of each gap squared, divided by twice the sum of the gaps. *Example:* the timetable gives gaps of 10, 10, 10: a 5-minute wait. The real gaps were 5, 15, 10: 5.8 minutes. Excess wait: 0.8.
- **Shown twice:** counting every bus, and counting only buses that had room. The difference is what full buses cost students. (The second is ORBIT's own addition.) A departure where ORBIT doesn't know is counted as "don't know", never as "had room".
- When the timetable's gap is over 15 minutes, use the share on time instead: at most 2 minutes early and 5 late (Singapore's limits; settings).

### Why a spare pool beats fixed extra buses
1. Demand moves from day to day; a fixed extra can't follow it.
2. Fewer buses cover more (risk pooling). Four routes that each overflow one day in four need four fixed extras; a pool of two covers roughly 95% of days. The gain is smaller right before 8:00 lectures, when several routes peak together.
3. A spare moves only when needed; fixed extra trips run whether anyone is waiting or not.
4. No new buses to buy.
5. Timetable for the predictable, spares for the surprises. Spare use is logged; a pattern that repeats becomes a permanent trip next semester. The live system reduces its own workload.
6. Good for drivers: fewer pointless runs, less fatigue.

Real systems that work this way: `ORBIT_REAL_WORLD_PRECEDENTS.md`.

---

## Message topics (MQTT) — proposed names

Coddy may change names at build time; tell Chatty so this table stays true.

| Topic | Publisher | Subscriber | Main fields |
|---|---|---|---|
| `stops/{corridor_id}/{stop_id}/state` | Stop Agent | Coordinator, dashboard | stop_id, corridor_id, direction (outbound / return / null = unknown; one state per direction), waiting_app, left_behind, left_behind_by_departure, expected, estimated_total, app_share, level, flagged |
| `buses/{bus_id}/position` | GPS feed / driver device / injector | Bus Agent | lat, lng, timestamp, source |
| `buses/{bus_id}/load` | Door counter / driver tap / rider taps (via the API) | Bus Agent | load or level, source, boarded / alighted per stop, turned_people_away (yes / no / not_sure) |
| `buses/{bus_id}/state` | Bus Agent | Coordinator, dashboard, app backend, other Bus Agents on the route | bus_id, role, corridor_id, position, position_source, load, load_source, status, hold_remaining_s, left_full, turned_people_away |
| `coordinator/overflow` | Coordinator | Dashboard | overflow_id, corridor_id, full_bus_id, left_behind_by_stop, confirmed_by |
| `coordinator/proposal` | Coordinator | Dashboard (manager) | proposal_id, overflow_id, case, spare_id, reason, expires_at |
| `admin/approval` | Dashboard | Coordinator | proposal_id, decision (approve / skip) |
| `buses/{bus_id}/instruction` | Coordinator, manager, own hold rule | Bus Agent → driver screen | instruction_id, kind, text, depart_at |
| `buses/{bus_id}/ack` | Driver screen | Coordinator | instruction_id, answer (ok / cant) |
| `admin/override` | Dashboard | Bus Agent, Coordinator | bus_id, action (hold / release / cancel_extra_trip / return_to_schedule) |
| `demand/signal` | App backend | Stop Agents | stop_id, corridor_id, destination, token, signal_type (initial / still_waiting / transfer) |
| `system/log` | All agents | Dashboard, reports | agent_id, event, message, reason, timestamp |

The stop topic puts the route first so the Coordinator can listen to a whole route with one wildcard (`stops/E/+/state`). The instruction field is `kind`, the same word `03` uses.

**QoS 1** (must arrive): `demand/signal`, `coordinator/proposal`, `admin/approval`, `buses/+/instruction`, `buses/+/ack`, `admin/override`. Everything else QoS 0.

**Log events:** `OVERFLOW_CONFIRMED`, `OVERFLOW_PREDICTED` (display only), `EXTRA_TRIP_PROPOSED`, `EXTRA_TRIP_APPROVED`, `EXTRA_TRIP_SKIPPED`, `EXTRA_TRIP_SENT`, `PULL_FORWARD_SENT`, `NO_SPARE_AVAILABLE`, `DRIVER_DECLINED`, `SHADOW_WOULD_SEND`, `HOLD_STARTED`, `HOLD_RELEASED`, `COUNT_FLAGGED`, `LEFT_FULL_UNCONFIRMED`, `OVERRIDE_REJECTED`, `FALLBACK_TO_TIMETABLE`.

---

## Black box test cases (new set — TC101 onward)

Numbered from 101 so they can't be confused with TC01–TC17 or with the PSM1 thesis test cases
(numbering confirmed by Samy, 13 Nov 2026). Derived from the locked design; each points at a
requirement in module 14. Wording can be sharpened as each block is built.

### Stop Agent
| TC | Input | Expected | Req |
|---|---|---|---|
| TC101 | 3 people waiting | Level LOW, and the state is still published | R1 |
| TC102 | Counts 4, 5, 15, 16, 30, 31 | LOW, MEDIUM, MEDIUM, HIGH, HIGH, CRITICAL. Negative count raises an error | R1 |
| TC103 | Same token sends `initial` twice within 30 min | Counted once | S4 |
| TC104 | Signal sent from outside the stop's geofence | Not counted; the app is not told why | S9 |
| TC105 | 40 signals at KDOJ on a quiet Saturday, expected 5 | Count kept, `flagged = true`, shown on the dashboard, nothing triggered | R10, N4 |
| TC106 | Same as TC105, and the driver answers "Yes" to "turned people away?" | Believed; the overflow goes ahead | R10 |
| TC107 | Student at CP picks Bus E | Counted for Bus E at CP and in Bus E's route total | S6 |
| TC108 | CP with no app users | No `expected` number is published for CP or either Jalan Amal stop | R1 |
| TC109 | Trip K9/10 → KDOJ (Bus C to CP, then Bus E) | Counted for Bus C at K9/10; on reaching CP, counted for Bus E at CP and removed from Bus C; never in both at once | S1, S6 |
| TC110 | Bus passes; one student taps "still waiting", one doesn't answer | First stays and adds to `left_behind`; second is removed as boarded | S5 |

### Coordinator — overflow
| TC | Input | Expected | Req |
|---|---|---|---|
| TC111 | 28 seats; 15 at KDOJ, 10 at KLG, 10 at KDSE | Whole-route count shows 7 left at KDSE; logged; no bus sent | R4, N5 |
| TC112 | 7:30 leaves full (door counter); 7 "still waiting"; spare at KDOJ | Spare leaves between 7:30 and 7:40; no other bus's time changes | R5, R6 |
| TC113 | Bus leaves full; nobody confirms anyone waiting | No extra trip; "left full" logged for planning | R5 |
| TC114 | App shows 40 waiting; the bus hasn't left yet; predicting ahead is off | No extra trip | N5 |
| TC115 | Spare can't reach before 7:40; the 7:40 bus is at the terminus | Spare driver accepts first; then the 7:40 leaves at 7:35; spare leaves at 7:40 | R6, N1 |
| TC116 | No spare can make it; next bus not at the terminus | Nothing moves; manager alerted; `NO_SPARE_AVAILABLE` logged | R6 |
| TC117 | Bus E leaves 7 behind and Bus B leaves 12 behind; one spare | Bus B gets the spare; Bus E gets an alert and a log entry | R7 |
| TC118 | Same overflow confirmed by the driver's answer and by "still waiting" taps | Exactly one response | R8 |
| TC119 | A spare is already on a job; a second overflow arrives | That spare gets no second job | R8 |
| TC120 | Setting: Ask me first | Proposal with the reason shown; nothing moves until Approve | M3, M4 |
| TC121 | Ask me first; no answer for N minutes | "Send anyway" → sent. "Skip" → not sent, logged | M4 |
| TC122 | Setting: Automatic | Sent at once; the manager is told | M4 |
| TC123 | Setting: Off | Never sent; the overflow is still logged | M4 |
| TC124 | Rollout stage: observe | `SHADOW_WOULD_SEND` logged; no instruction leaves the Coordinator | R11 |
| TC125 | Any sequence of overflows and responses | No scheduled departure is removed or made later by an overflow response | N1 |
| TC126 | Confirmed overflow during the Friday 12:40–14:00 gap | No alert, no instruction | R15 |

### Bus Agent and driver
| TC | Input | Expected | Req |
|---|---|---|---|
| TC127 | Spare's driver taps "Can't" | Coordinator tries another spare; none → manager alert | D4 |
| TC128 | Instruction issued while the bus is moving | Delivered only once the bus has stopped | D3, N6 |
| TC129 | Driver is on a break | No instruction is sent to that bus | D3, N6 |
| TC130 | Bus with a door counter; bus without; bus with only rider taps | Load taken from the best source present; `load_source` says which | R2 |
| TC131 | Peak; bus reaches a control point too close behind the bus ahead | Holds, never longer than the longest hold; arrival times include the hold; app shows "holding" | R9, R13 |
| TC132 | Same bus off-peak, or not at a control point, or the gap is fine | No hold | R9 |
| TC133 | Manager releases a hold; manager sends a route change | Hold ends; the route change is rejected and logged | M5, N2 |
| TC134 | PAJ GPS present; only driver device; neither | Position from the best source; the timetable estimate is labelled "approximate" | R3 |
| TC135 | Broker disconnects | Every bus is back on the timetable within 10 s; nothing left pending | N8 |
| TC136 | Queue at a stop grows from 5 to 40 | The arrival time for that stop does not get shorter | R13 |
| TC137 | Bus E2 (via Jalan Amal) | Stop list and arrival times show Jalan Amal, not N24 | R13 |

### Planning and data
| TC | Input | Expected | Req |
|---|---|---|---|
| TC138 | 170 riders in an hour on a route, 28 seats | Report shows the working and suggests about 6 trips an hour (rounding is a setting) | M8 |
| TC139 | Raw signals older than 2 hours | Deleted; anonymous totals per stop, route and time slot remain, with no tokens | R14 |
| TC140 | A week in observation mode | Report shows how many times ORBIT would have sent a spare, and how many of those were real | R11 |
| TC141 | A new bus added to the fleet file | It appears as a Bus Agent with no code change | R15 |

### Added 13 Nov 2026 — how ORBIT knows people were left behind
| TC | Input | Expected | Req |
|---|---|---|---|
| TC142 | Student signals; the bus leaves full; no answer, so removed as boarded; 5 minutes later taps "still waiting" | Back in the count as one person, recorded against that departure | S5 |
| TC143 | "Still waiting" tap when no bus has left full since the student started waiting | Stays in the waiting count; confirms no overflow; no extra trip | R5 |
| TC144 | 10 app users waiting at KDSE; door counter: 3 boarded, bus now 28/28; nobody taps anything | Overflow confirmed automatically: at least 7 left behind. If 5 of them also tap "still waiting", it is still 7 — the largest, not the sum | R5 |
| TC145 | Same as TC144, but the count is flagged as strange | Not used for the automatic check | N4 |
| TC146 | Bus is full at a stop | The driver screen asks "turned people away?" by itself; "Not sure" or no answer is recorded as unknown, never as "nobody left" | D1 |
| TC147 | Zero app users, no door counter; the driver answers "Yes" | Overflow confirmed | N7 |
| TC148 | Zero app users, no door counter; the driver answers "Not sure" | No extra trip; `LEFT_FULL_UNCONFIRMED` logged | N7 |
| TC149 | A bus catches up at a control point at peak; one of the two positions is a timetable estimate | No hold | R9 |
| TC150 | Any sequence of `initial`, `still_waiting` and `transfer` taps from one token | That token is never counted more than once at a stop and route | S4 |
| TC151 | `still_waiting` from a token whose record expired (or was never received) | A record is created; counted as one person | S5 |
| TC152 | `initial` from a token ORBIT had assumed boarded | Restored like a "still waiting"; one person, never two | S5 |
| TC153 | The 7:30 leaves full; the 7:40 leaves with room; a student waiting since 7:25 taps "still waiting" at 7:42 | Recorded as left behind by the 7:30; no extra trip, because a bus with room has passed | R5 |
| TC154 | The 7:30 leaves full; a student who started waiting at 7:35 taps "still waiting" | Not recorded against the 7:30 | R5 |
| TC155 | Driver answers "No"; 5 students tap "still waiting" after a full departure | Confirmed with 5; the disagreement is logged | R5 |
| TC156 | A student waiting for Bus B at a stop picks a new destination served by Bus E from the same stop | Moved: out of Bus B's count, one person in Bus E's; never in both | S4 |

### Added 19 Dec 2026 — direction of travel (`02` "Direction of travel")
| TC | Input | Expected | Req |
|---|---|---|---|
| TC157 | At CP, Aina picks Cluster T02 and Ben picks KDOJ, both on Bus E | Aina is counted going outbound, Ben going home; never in the same count | S4, R1 |
| TC158 | An E2 going home leaves CP full; Aina (outbound) and Ben (going home) both tap "still waiting" | Ben is recorded against that departure; Aina is not | R5 |
| TC159 | An E2 is on its way home; a student at KLG is going to the Cluster | That bus gives no arrival time for her (`None`): its next KLG visit is going home | R13 |
| TC160 | An "I'm waiting" signal with no destination, or with a destination that lies ahead on no path of that route from this stop | Counted at the stop as **direction unknown**; never recorded against a departure; never confirms an overflow; no `expected` number (Samy, 19 Dec 2026) | R1, R5 |

### Added 23 Dec 2026 — the fallback without a door counter
| TC | Input | Expected | Req |
|---|---|---|---|
| TC161 | No counter; the bus was full at KDOJ; it stops at KLG | The card for KLG appears. "Full" → left full at KLG. No answer → "don't know", never "had room" | R2, D1 |
| TC167 | The KLG card is not answered; the driver taps "Full, left people behind" for it at KDSE | Recorded for KLG, not KDSE; the departure already recorded is updated | D1, R5 |
| TC168 | The bus is moving, or stopped away from a bus stop | No card is shown | D3 |
| TC169 | The card is ignored at its stop and at the next one | "Don't know"; the card does not come back again | D1 |
| TC170 | Off-peak, the bus was not full, no crowd in the app | No card is shown | D1 |
| TC171 | A driver on a break forgets to tap "Back" | The bus drives off → the break ends. Still parked after 30 minutes → a silent "Still on break?"; no answer → still on break | D3 |
| TC162 | No counter, the driver doesn't answer; a student taps "still waiting" and says the bus was full | Manager alerted; no overflow confirmed; no spare sent | R5, M2 |
| TC163 | A door counter goes silent, or reports an impossible number | ORBIT switches to the driver's answers; the manager is told | R2 |
| TC164 | Simulator: no counters, drivers ignore the screen | The report states how many full buses ORBIT missed | R11 |
| TC165 | 20 departures, 6 of them "don't know" | The report shows the 6 as "don't know", not as "not full" | M8 |
| TC166 | No GPS from any source; the timetable's 7:30 passes; 5 students waiting | No departure recorded; still 5 waiting; the app says there is no live tracking and gives the timetable time | R3, S2 |

### Added 23 Dec 2026 — where the bus is, from GPS (Block 3 task 2; written by Chatty)
| TC | Input | Expected | Req |
|---|---|---|---|
| TC172 | The PAJ position is 2 minutes old, the driver's device 10 seconds old; then both are 2 minutes old | The driver's device is used; then no live position | R3 |
| TC173 | A bus is halfway from KTC A to Cluster T02 (4 min) | Cluster T02 is 2 min away; KTC A is no longer "0 min away" | R13 |
| TC174 | A bus at KDSE going to the Cluster; GPS noise makes one reading land at KLG | Still going to the Cluster; one odd reading never turns a bus round | R3 |
| TC175 | ORBIT restarts and first hears a bus at KTC A; its next stop is KTC B | At KTC A: the stop is known, the direction is not, and no arrival times are given. At KTC B: going home | R3, R13 |
| TC176 | A driver is on a break and his tablet goes quiet | Still on a break, and shown as not heard from | D3 |
| TC177 | A bus reaches T08; later it reaches KDOJ at the end of its cycle | At T08 its direction is `return`; at KDOJ it is `outbound` again | S2, R13 |

### Added 24 Dec 2026 — Bus E's real road, and the wait (written by Chatty)
| TC | Input | Expected | Req |
|---|---|---|---|
| TC190 | E1 is parked at KDOJ at 10:00 and its next trip leaves at 11:00; later it is 11:02 and it is still parked | At 10:00 KLG's arrival time is the 60 min wait plus the drive; at 11:02 it is the drive only | R13 |
| TC191 | A bus fills up at KDSE and drives past PKU without stopping; 6 app users are waiting at PKU | A departure from PKU is recorded: left full, nobody boarded. The 6 stay in the count, and a driver who has to be asked is asked about PKU at the next stop where the bus stands | R5, D1 |
| TC192 | A student at Cluster T06 picks KDOJ; a bus on its way out is at P19 | Counted as going home; the arrival time is for that bus's coming visit to T06 | S4, R13 |
| TC193 | An E2 is on its way home at KTC A; a student at N24 picks KDOJ | The bus's next stops are KTC B, C, D, Electrical, then CP, and it gives no arrival time for N24 or Jalan Amal. The student at N24 is direction unknown: no Bus E passes N24 going home | R13 |

### Added 24 Dec 2026 — the watching stages (rules by Samy, wording by Chatty)
| TC | Input | Expected | Req |
|---|---|---|---|
| TC194 | Stage observe, one spare; overflows at 7:30 and 7:40, one trip takes 45 minutes | The 7:30 is logged as "would have sent"; the 7:40 as "would have sent, but no spare was free"; no instruction leaves the Coordinator | R11, R8 |
| TC195 | A "would have sent" case at KDOJ at 7:30; the next bus with room leaves at 7:50; spares could wait at KDOJ, T02 or the bus park | The record says they waited 20 minutes, and for each waiting place whether a spare would have been in time, answer times included | R11, M8 |
| TC196 | 4 weeks watched, 10 cases, 9 real, 6 of them helped; then the same after 3 weeks; then 4 weeks with 7 of 10 real; then 4 weeks with 9 real but only 3 helped | Marks met; not met (too short); not met (too few real); not met (too few helped). The stage never changes by itself | R11 |
| TC197 | The 7:40 from KDOJ overflows on 4 of 5 weekdays, the 9:00 once in 4 weeks | The 7:40 is reported as needing a permanent trip; the 9:00 is not | M8 |
| TC198 | The 7:30 from KDOJ leaves people behind; the next bus with room leaves at 7:40. A spare would have picked them up at 7:32; another time only at 7:39 | The first is recorded as "helped" (8 minutes sooner); the second as real, but not helped (1 minute) | R11 |
| TC199 | The same recorded people played three times: today's timetable, fixed extra trips, a spare; the two extras get the same bus and the same duty hours. In this recording the 7:40 overflows every day and nothing else does | All three runs have exactly the same people arriving; the report shows left behind, wait and driver hours for each, and names the fixed trips as best | R16 |

### Added 24 Dec 2026 — taken from Singapore's bus operators (written by Chatty)
| TC | Input | Expected | Req |
|---|---|---|---|
| TC200 | The 7:30 leaves people at KDSE only; the spare is at the bus park (KDSE 6 minutes, KDOJ 8); the next bus reaches KDSE in 13 minutes | The spare is sent straight to KDSE, then drives the normal path to the Cluster; it doesn't go to KDOJ | R6, N2 |
| TC201 | The same bus leaves people at KLG and at KDSE | The spare joins at KLG, the first of the two in route order | R6 |
| TC202 | Timetable gaps of 10, 10, 10 minutes at a stop; the real gaps were 5, 15, 10 | The report shows an excess wait of 0.8 minutes, with the working | M8 |
| TC203 | A bus catches up at a control point marked as having no room to stand | No hold there | R9 |

### Added 24 Dec 2026 — the wait and the timetable estimate (Block 3 task 3; written by Chatty)
| TC | Input | Expected | Req |
|---|---|---|---|
| TC204 | Monday 18:30: E1 is parked at KDOJ and its last trip of the day is done | It gives no arrival time for any stop, never "KLG 1 min" | R13 |
| TC205 | E1 waits at KDOJ at 10:00 for its 11:00 trip, parked 60 m from the stop's pin, with 25 m of GPS error | KLG's arrival time keeps the wait the whole time; it never drops to the drive only | R13 |
| TC206 | With no GPS the timetable puts E1 at one place; then GPS comes back and shows it at another | The live position is used, and the estimate has no influence on where ORBIT places the bus | R3 |

### Added 23 Dec 2026 — one for each requirement that had none (written by Chatty)
| TC | Input | Expected | Req |
|---|---|---|---|
| TC178 | Arrival information for a bus with a known load, then for one with none | The first carries how full the bus is and the source; the second says "don't know", never "empty" | S3 |
| TC179 | An extra trip is sent; a bus starts a 2-minute hold | People waiting on that route are told "Extra Bus E at KDOJ, 7:32"; people waiting for the held bus are told "holding 2 min" | S7 |
| TC180 | A rider taps how full the bus is; the bus has no counter and no driver tap, then it gets a driver tap | The rider's tap is used first, with `load_source` = `rider_taps`; the driver's tap then replaces it | S8 |
| TC181 | An instruction reaches a stopped bus | The driver screen shows one big message with a sound and two buttons, "OK, going" and "Can't" | D2 |
| TC182 | Every planning report, over a week with "don't know" and "Can't" answers | No report has a number per driver, and none names a driver | D5 |
| TC183 | The dashboard connects while 5 buses run and one is not heard from | Every stop and every bus is shown; the quiet bus is shown as not heard from, not left out | M1 |
| TC184 | A flagged count of 40 on a quiet Saturday | The dashboard shows the 40 with its flag | M6 |
| TC185 | One of each decision: sent, skipped, no spare, "Can't", would have sent | Each has one log entry with its reason, and the dashboard shows it | M7 |
| TC186 | At one stop the door counter sees 40 board and 10 app users board; another stop has no counter data | The learned share is 0.25 at the first; no share is given for the second | R12 |
| TC187 | The same recorded demand is replayed against today's timetable and a proposed one | Both runs use exactly the same people arriving; each gives its own result | R16 |
| TC188 | Search the student app, dashboard, backend, log text and app messages for arrival compression and its symptom ("14 min → 7 min") | Nothing found | N3 |
| TC189 | The strange-count detector says "strange" for every count | Only the flag changes; no decision depends on it except as a flag, and no other machine learning is used in the decision path | N9 |

### What happened to TC01–TC17

| Old | Now |
|---|---|
| TC01, TC11 (early departure accepted / rejected by gap) | Retired. Replaced by TC112, TC115, TC116 |
| TC02 (85% capacity lock), TC03 (12-min window), TC12 (route filter in the bus) | Retired with the six-step checklist |
| TC04 (hold vs manifest) | Retired. Holding is now TC131–TC132 |
| TC05 (only first bus claims) | Replaced by TC118, TC119 |
| TC06 (broker down) | Kept as TC135 |
| TC07 (queue 3 → no broadcast) | Changed: TC101 (level LOW, still reported) |
| TC08 (override sets route vector) | Replaced by TC133 (timing-only) |
| TC09 (RECALCULATING timeout) | Retired. A driver not answering is "Can't" (TC127) |
| TC10 (every stop visited ≤ 20 min) | Covered by TC125: ORBIT never makes the timetable worse |
| TC13, TC14 (adoption fallback, 12 ÷ 0.3 = 40) | Retired |
| TC15 (token rate limit) | Kept as TC103 |
| TC16 (plausibility rejects) | Changed: TC105, TC106 (flag, don't reject) |
| TC17 (`NO_INTERVENTION_AVAILABLE`) | Replaced by TC116 (`NO_SPARE_AVAILABLE`) |

---

## Common pitfalls

- **Bringing back an old rule.** Early departure for a queue, the 12-minute window, the 85% lock, `app_count / adoption`, "CP never signals", the utility score. All gone. See `05` Trap 12.
- **Sending a bus on a prediction.** The whole-route count is for display and logging until predicting ahead is switched on.
- **Moving a scheduled bus before the spare has accepted.** Never.
- **Letting a level trigger something.** Levels are colours.
- **Dropping a strange count.** Flag it and keep it.
- **Adding the left-behind sources together.** Take the largest.
- **Reading the driver's silence as "nobody was left".** "Not sure" and no answer mean unknown.
- **Dropping a late "still waiting" tap** because the token "already signalled". Only `initial` is rate-limited.
- **Importing from `simulation/` inside `agents/`.** The real system must not know the simulator exists.
- **Giving a spare two jobs, or answering one overflow twice.**
- **Putting a route field in a manager override.**
- **Reusing the routing "interchange nodes" list for anything about demand.**
- **Reintroducing arrival compression** in code, log text, dashboard copy or app messages ("bus sped up for you"). It is not a real lever.
