# Module 02 — ORBIT Route Map, Timetable Data & Simulation
> Rewritten 13 Nov 2026 to the design locked on 11 Nov 2026.
> **Changed:** arrival times no longer use queue-adjusted weights; Bus E has two paths; the
> timetable, the buses and the spare pool are data files; the injector also feeds door counts and
> driver taps; the four scenario presets grow into a scenario library; the simulator plays the
> observation months. The "verify with Dr Sim / UTM Fleet" notes are gone — unknowns are
> assumptions Samy sets (`00_MASTER_CONTEXT.md`).
> System name: ORBIT (On-Demand, Route-Based Intelligent Transit System).

---

## Route map (campus graph)

### What it is
A directed, weighted graph of UTM Skudai's shuttle roads. Directed because some campus roads are one-way. Each edge carries a base travel time in minutes.

The route map is real data, not simulation. It lives in `backend/route_map/campus_graph.py` (moved from `simulation/` in Block 2 task 1, 3 Dec 2026); a guard test stops agent code from importing the simulator.

The map is a set of route subgraphs, not one mesh. A Bus E bus only ever drives Bus E's path. **No rerouting.** A spare on an extra trip for Bus E drives Bus E's normal path.

```python
import networkx as nx
G = nx.DiGraph()  # DIRECTED — not Graph()
```

### Stops per route

```python
# Bus B: KP ↔ K9/10 ↔ Cluster
B_STOPS = ["kolej_perdana", "kolej_9_10", "cluster_t02", "cluster_t08"]

# Bus C: K9/10 ↔ KTC ↔ CP ↔ Jln Amal
C_STOPS = ["kolej_9_10", "ktc", "cp", "jalan_amal"]

# Bus E: KDOJ / KLG / KDSE → Cluster. TWO PATHS (Oct 2026 driver sheets):
#   E1, E3, E5:  … CP → N24 → KTC → Cluster
#   E2, E4, E6:  … CP → Jalan Amal (D05) → KTC → Cluster
# E5 and E6 are KDOJ-only supplementary buses.
E_STOPS_VIA_N24        = ["kdoj", "klg", "kdse", "cp", "n24", "ktc",
                          "cluster_t02", "cluster_t08"]
E_STOPS_VIA_JALAN_AMAL = ["kdoj", "klg", "kdse", "cp", "jalan_amal", "ktc",
                          "cluster_t02", "cluster_t08"]

# Bus F: KTR → KTHO → KTDI → Jln Amal → CP
F_STOPS = ["ktr", "ktho", "ktdi", "jalan_amal", "cp"]

# Bus G: KTR/KTHO/KTDI → N24 → FKT (N29) → P19 → CP
G_STOPS = ["ktr", "ktho", "ktdi", "n24", "fkt_n29", "p19", "cp"]

# Shared by more than one route. A ROUTING fact only.
INTERCHANGE_NODES = ["cp", "jalan_amal", "n24", "ktc"]
```

**E5 and E6 — assumption set by Samy (16 Dec 2026).** The Oct 2026 sheets show E5 and E6 as KDOJ-only (`07`). Samy's assumption: they drive the same road past KLG and KDSE **without stopping**. So a path needs two lists: the road the bus drives (for arrival times) and the stops it calls at (for "which bus can I take" and for setting waiting people against its seats in the whole-route count, Block 4). Built in Block 2 task 5 (PR #9): variants `via_n24_kdoj_only` and `via_jalan_amal_kdoj_only` drive the same 15-stop cycle and carry a `calls_at` set without KLG and KDSE (both ways); `get_eta(..., calls_at)` gives `None` for a stop the bus drives past, and the timetable loader refuses a start at a stop the bus doesn't call at.

**Weekend (task 5):** E1 runs KDOJ / KLG / KDSE → K9/10 via CP – N24 – KTC (`07`), path `weekend_k9_10_via_n24` (13 stops) with the new place `kolej_9_10`. KTC ↔ K9/10 = 4 min each way — a **placeholder Samy sets**. Cycle 46 min.

**Bus D is not modelled yet.** The older reference had D as KDOJ – KLG – KDSE – PKU – CP – Jln Amal. The Oct 2026 D1 sheet shows CP → N24 → FKT (N29) → P19 → CP. The other D sheets are missing. PKU is not a Bus E stop either way.

**"Interchange node" is a routing word.** It means a stop that sits on more than one route's path. It says nothing about demand. The old rule that CP and Jalan Amal "never signal" is gone (`01_AGENT_DESIGN.md`); do not reuse this list for anything about counting people.

### Base travel times (all estimates — placeholders)

**Bus E, outbound:**

| Segment | Minutes | Path |
|---|---|---|
| KDOJ → KLG | 3 | both |
| KLG → KDSE | 3 | both |
| KDSE → CP | 6 | both |
| CP → N24 | 4 | via N24 |
| N24 → KTC | 3 | via N24 |
| CP → Jalan Amal | 4 | via Jalan Amal |
| Jalan Amal → KTC | 4 | via Jalan Amal |
| KTC → Cluster T02 | 4 | both |
| Cluster T02 → T08 | 3 | both |

- Via N24: 3+3+6+4+3+4 = **23 min** to T02, **26 min** to T08. This is what Block 0 built.
- Via Jalan Amal: 3+3+6+4+4+4 = **24 min** to T02, **27 min** to T08. In the graph since Block 2 task 3 (PR #7): 9 stops, 9 edges, outbound.
- Timetable check: each Bus E leaves KDOJ and leaves Cluster T02 30 minutes later. 23–26 minutes of driving plus a few minutes' wait fits. The placeholders look right.
- **Return leg (Cluster → KDOJ) — built in Block 2 task 4 (PR #8):** each path in `config/routes.json` is one full cycle, KDOJ to KDOJ (15 stops; the return leaves from the second T02, index 8); 18 segments. Cycle: 52 min via N24, 54 via Jalan Amal. Each bus runs a 60-minute cycle, so the simulator needs it. **Assumption set by Samy (16 Dec 2026), until the real stop order is known:** the outbound path in reverse with the same times — **except at the Cluster**, where the loop is one-way (T02 → T08): the bus closes the loop T08 → T02 (placeholder, 3 min), leaves T02 for the return, then KTC → its own variant (N24 or Jalan Amal) → CP → KDSE → KLG → KDOJ. T02 is visited twice in one cycle.
- **Travel times are data** since task 4: `config/routes.json` → `E.edges` (`{"from", "to", "minutes"}`, optional `note`), read by `load_edges("E")`. Every placeholder now lives in `config/`.
- `cluster_t06` is left out (T02 → T08 direct).

**Bus B:**

| Segment | Minutes |
|---|---|
| KP → K9/10 | 5 |
| K9/10 → Cluster T02 | 7 |
| Cluster T08 → K9/10 | 7 |
| K9/10 → KP | 5 |

**Bus F:**

| Segment | Minutes |
|---|---|
| KTR → KTHO | 4 |
| KTHO → KTDI | 3 |
| KTDI → Jalan Amal | 5 |
| Jalan Amal → CP | 4 |

### Arrival times (ETA) — the rule

> **An arrival time is plain travel time, plus any hold that is left. Nothing else.**

1. Where PAJ's own ETA exists, use it.
2. Otherwise: sum the base travel times from the bus's position to the stop along its path, and add `hold_remaining`.
3. If the position is only a timetable estimate, label the result "approximate".

**"Along its path" means the bus's own stop list, never a shortest path across the shared graph.** A bus drives its route (no rerouting), so its arrival time follows the stops its `path_variant` lists. A shortest path can pick the other variant. *Example:* CP → KTC is 4 + 3 = 7 min via N24 and 4 + 4 = 8 min via Jalan Amal. A shortest-path ETA for an E2 bus (via Jalan Amal) would say 7 min and skip the stop it really calls at. On one path the two agree; from Block 2 task 3 (TC137) they don't.

**Built (Block 2 task 3, PR #7, 15 Dec 2026):**

- The stop lists are data, in `backend/config/routes.json`:
  ```json
  {"E": {"paths": {
      "via_n24":        ["kdoj", "klg", "kdse", "cp", "n24", "ktc", "cluster_t02", "cluster_t08"],
      "via_jalan_amal": ["kdoj", "klg", "kdse", "cp", "jalan_amal", "ktc", "cluster_t02", "cluster_t08"]}}}
  ```
  `load_paths("E")` reads them. A bus's `path_variant` (timetable file, task 5) names one.
- `get_eta(g, path, at, target)` — `path` is the bus's stop list, `at` its position on it (the index of the stop it is at). It sums `base_time` from there to the **next** visit of `target` and reads nothing else, so a path that visits a stop twice (the return leg) is timed to the visit still ahead.
- **No ETA is `None`** (sent as JSON `null` by the API) when `target` is not on this path or only behind the bus. A position off the path raises `IndexError`; two stops on the path that the map doesn't join raise `ValueError`.
- Any hold is added by the caller (the Bus Agent).
- **Open for Block 3:** `at` is a stop. A bus between two stops needs a rule (for example, the next stop ahead plus what's left of the current segment). Settled with the position sources (`12` Block 3).

The earlier sketch here used `inf` and a stop name for the position; Coddy chose `None` (valid JSON) and an index (handles repeat visits). Chatty agreed in the review.

### Direction of travel — Samy chose (b), 17 Dec 2026

**Decision:** one stop ID per place; the direction comes from the destination the student picked. Built as its own task after Block 2 task 6 (`12`). The background and both options, kept for the record:

On a full cycle a bus passes most stops twice: KLG, KDSE, CP, KTC and N24 / Jalan Amal once going to the Cluster and once going home. Found by Coddy in task 4.

*Example:* Aina is at CP going to the Cluster; Ben is at CP going home to KDOJ. Today both are in the same count (`cp`, Bus E). An E2 going **home** leaves CP full — ORBIT would think Aina was left behind by a bus that wasn't even going her way. The arrival time has the same problem: for an E2 on its way home, "next visit to KLG" is the homebound visit, but a student at KLG going to the Cluster wants the next outbound one.

- **(a) Two stop IDs per place** (`cp_out`, `cp_in`). Simple keys, nothing else changes. But the phone's GPS can't reliably tell which side of the road someone is on (it is often off by 10–20 m), so the stop check can't separate the two; and at CP, shared by seven routes, "out" means something different on each.
- **(b) One ID per place; direction from the destination** — *chosen.* The student already picks a destination. On the route's stop list it lies ahead in only one direction (CP → KTC is outbound; CP → KDOJ is homebound), so the server works out the direction. The Stop Agent's book key becomes `(stop_id, corridor_id, direction)`; a departure is recorded in the book for the bus's direction; the arrival time looks for the target within the bus's own direction. Where the homebound stop really is a different place (a shelter across a wide road), it can still get its own stop ID — a fact about the map, not a rule.

Changes Block 1's book key, so it is a task of its own (`12` Block 2), after the timetable file and before Block 3.

**Direction unknown — Samy, 19 Dec 2026.** A signal can arrive with no destination (for example from another app using `/api/demand`), or with a destination that lies ahead on no path of that route from this stop. ORBIT can't tell which way that person is going, so it doesn't guess. The person is counted at the stop as **direction unknown**: shown in the stop's total on the dashboard, but never recorded against a departure, never confirming an overflow, and given no `expected` number. If the person later sends a destination, they move into the right direction's count (one person, one count at a time). ORBIT's own app always asks for a destination, so this is rare. *Example:* "CP: 12 waiting (1 direction unknown)". (TC160) **They get no arrival time either** (Samy, 22 Dec 2026): ORBIT can't tell which bus is theirs, and the next one may be going the other way. Built in Block 6.

**Built (PR #16, 19 Dec 2026):** each path in `config/routes.json` has `"directions": {"outbound": [first, last], "return": [first, last]}` (both ends included); the timetable loader refuses a leg that crosses the turn. The departure facts and the stop state carry `direction`. Of the 90 Bus E stop pairs, none fits both directions.

**T08 picks up going home — Samy, 19 Dec 2026.** After T08 the bus drives the one-way loop to T02 and leaves T02 for home. It **picks people up at T08** on the way, so T08 belongs to **both** stretches, as K9/10 does on the weekend path (weekday paths: outbound 0–7, return 7–14). *Example:* a student at T08 going to KDOJ is counted as going home, and the bus that has just arrived at T08 carries her round the loop. Before this, every T08 trip came out "direction unknown". **Built in PR #16 round 2** (`1143947`, `ec9106a`): the timetable loads unchanged, and no pair fits both directions. The **8 pairs still unknown** are trips no single Bus E bus makes: T02, T08 and Jalan Amal → K9/10; K9/10 → T02, T08 and Jalan Amal; and N24 ↔ Jalan Amal, both ways. N24 → K9/10 does have a direction, outbound, on the weekend path. Coddy's count; Chatty reproduced it.

**Open, for Block 6 / 12 (Chatty's suggestion, not decided):** a destination is not carried to another stop or route. For a trip with a change of bus (K9/10 → KDOJ: Bus C to CP, then Bus E), the app should send each leg's own end, the change point, as that leg's destination (CP for the Bus C leg). Otherwise the first leg would be "direction unknown".

**Removed:** the old edge-weight formula `base × (1 + 1/(queue + 1))`. It made a busy stop look closer, which is wrong for an arrival time, and its original purpose (choosing where a bus should go) doesn't exist in a no-rerouting system. `update_edge_weights()` was deleted in Block 2 task 2.

---

## Data files — buses, timetable and limits are data, not code

Adding a bus is adding a record. Changing the timetable for a new semester is swapping a file.

**Timetable (one file per semester):**
```json
{
  "effective_from": "2026-10-12",
  "service_days": {"weekday": ["mon","tue","wed","thu","fri"], "weekend": ["sat","sun"]},
  "no_service": [{"days": ["fri"], "from": "12:40", "to": "14:00"}],
  "buses": {
    "E1": {"corridor_id": "E", "path_variant": "via_n24",
           "weekday_departures": {"kdoj": ["07:00","08:00","09:00","11:00"]}},
    "E2": {"corridor_id": "E", "path_variant": "via_jalan_amal",
           "weekday_departures": {"kdoj": ["07:10","08:10","09:10","11:15"]}}
  }
}
```

**Fleet (buses, drivers, the spare pool):**
```json
{
  "seats_default": 28,
  "capacity_default": 45,
  "buses": [
    {"bus_id": "E1", "role": "scheduled", "corridor_id": "E", "has_door_counter": true},
    {"bus_id": "S1", "role": "spare", "has_door_counter": true,
     "waiting_spots": [{"period": "morning_peak", "stop": "kdoj"},
                       {"period": "evening_peak", "stop": "cluster_t02"}]}
  ],
  "drive_minutes_to_route_start": {"kdoj": {"E": 0, "B": 9, "F": 8}},
  "control_points": {"E": ["kdoj", "cluster_t02"]},
  "peak_periods": [{"from": "07:00", "to": "09:30"}, {"from": "16:30", "to": "18:15"}]
}
```
Every number in these examples is a placeholder. The real timetable pattern is in `07_UTM_BUS_ROUTES_REFERENCE.md`.

**The default fleet (Samy, 17 Dec 2026):** the Bus E buses are **scheduled**, as today's timetable runs them — **E1–E5**, since E6 doesn't run this semester — plus **one separate spare** (S1). Pool size, waiting spots and drive times are placeholders. Re-designating E5 as a spare is a simulator scenario (compare the same demand with E5/E6 on fixed trips and as spares), not the default.

**Built (Block 2 task 5, PR #9):** `backend/config/timetable.json` and `backend/route_map/timetable.py`. A departure is a time plus a start position on the bus's cycle (KDOJ = index 0, the Cluster return = 8, CP going home = 11), and drives from there to the end of the cycle. The loader refuses the whole file, listing every problem, if a variant is unknown, a start isn't a stop the bus calls at, times are out of order, **a bus would leave before its own earlier trip that day is back**, or a departure falls in a no-service window. Gaps in the Oct 2026 sheets are left as gaps and listed in the file's `notes` (`12` Block 2, task 5). Not yet modelled: timing points — when a bus is scheduled to *leave* KDOJ and Cluster T02 (`12` Block 3).

**Rebuilt from the official sheets (PR #12, 17 Dec 2026):** 114 legs from `07`'s tables (E1–E5, weekend E1 and E2). **When the guessed travel times don't fit the official timetable, the timetable wins** (Samy, 17 Dec): it still loads and the loader warns, naming the travel time that doesn't fit. Only real mistakes in the file refuse it. With today's placeholders every E2 / E4 pair fits with 0 minutes to spare and every N24 pair with 1. A Friday trip is cancelled when it **starts** in 12:40–14:00. Every column on a UTM Fleet sheet is one **leg** — "leaves KDOJ" runs KDOJ → T08, "leaves Cluster T02" runs T02 → KDOJ — so a departure gets an end as well as a start. On a Friday one leg can run without the other, and the evening starts at the Cluster. A bus can't start a leg before its previous leg has ended plus the drive from there (the T08 → T02 loop, or an empty run along the path). E6 is out (not running this semester), and the old "E6 night" times were F2's (`07`).

**Operating limits are data too:** number of buses, driver hours, the Friday prayer gap, route paths.

---

## The simulator

### Core principle — software in the loop

The system is fully real. All agent code, the Coordinator, the API, the app and the dashboard run exactly as they would in use. The only simulated part is the **outside world**: where buses are, how many people are really at each stop, what door counters read, what drivers and students tap. A virtual injector feeds these in through the same interfaces real sources would use. ORBIT cannot tell the difference.

The simulator also plays everything ORBIT assumes but doesn't build: door counters, the driver's device, GPS, and the spare pool (`00` "Deployment assumptions").

### Two different crowds — keep them apart

| | What it is | Who can see it |
|---|---|---|
| **The real crowd** | The people the simulator decides are standing at a stop | Only the simulator. ORBIT never reads it directly. |
| **What ORBIT sees** | App signals from the share of that crowd who use the app; door counts when they board; driver taps | ORBIT |

`app_share` per stop is a scenario setting (for example 0.25 at KDOJ). This is what lets the simulator play the observation months: ORBIT compares app counts with door counts and learns the share, exactly as it would in real life.

### What the injector feeds in

```python
class VirtualInjector:
    """Feeds simulated outside-world data into the real system."""

    def inject_bus_position(self, bus_id, lat, lng, sim_time, source="paj_gps"): ...
        # → buses/{bus_id}/position, the topic a real GPS feed would use

    def inject_demand_signal(self, stop_id, corridor_id, destination, token,
                             signal_type="initial"): ...
        # → POST /api/demand, the endpoint a real phone would hit
        # signal_type: "initial" | "still_waiting" | "transfer"

    def inject_door_count(self, bus_id, stop_id, boarded, alighted): ...
        # → the load interface a real door counter would use

    def inject_driver_tap(self, bus_id, level): ...
        # level: "empty" | "half" | "full"

    def inject_turned_away_answer(self, bus_id, answer): ...
        # the driver's answer to "Did you have to turn people away?"
        # answer: "yes" | "no" | "not_sure" | None (no answer)

    def inject_driver_answer(self, bus_id, instruction_id, answer): ...
        # answer: "ok" | "cant" | None (no answer)

    def inject_rider_crowd_tap(self, bus_id, level): ...
```

### Bus position drives the events

```
Position update
  → Bus Agent updates where it is
  → arrival times recalculated for the stops ahead
  → bus enters a stop's geofence: "arrived"; boarding happens; door counter reads
  → bus leaves the geofence: "departed"; Bus Agent reports whether it left full;
    Stop Agent updates its count; students with the app open get "did you get on?"
```

### Boarding in the simulator

```python
def simulate_stop_visit(bus, stop, sim_time):
    seats_left = bus.seats - bus.load
    crowd = real_crowd[stop.id][bus.corridor_id]
    boarding = min(crowd, seats_left)
    left_behind = crowd - boarding

    injector.inject_door_count(bus.id, stop.id, boarded=boarding, alighted=alighting_here(bus, stop))
    real_crowd[stop.id][bus.corridor_id] = left_behind

    if left_behind > 0:
        # the driver is asked "turned people away?"; how reliably drivers answer is a scenario setting
        injector.inject_turned_away_answer(bus.id, scenario.driver_answer())   # "yes" / "not_sure" / None
        for person in app_users_among(left_behind, stop.app_share):
            injector.inject_demand_signal(stop.id, bus.corridor_id, person.destination,
                                          person.token, signal_type="still_waiting")
    return boarding, left_behind
```

A left-behind person is one person. (The old "1.5× missed-bus weight" is retired: ORBIT now counts people against seats, and a person and a half doesn't fit that.)

### The demand engine — the simulator's crowd model

Generates the real crowd per stop per tick from class-schedule patterns. Not random: it spikes 15–20 minutes before lectures, drops after a bus boards, varies by college size, and is flat and low on weekends.

**The `expected` number is not the simulator's job.** ORBIT has its own schedule model for it (`backend/demand/`), from the class timetable at first and from ORBIT's own anonymous history later — it has to exist when the simulator is switched off. The two may read the same class-schedule patterns as data, but agent code never imports from `simulation/`. `expected` is used for the dashboard and the strange-count check — never as a trigger, and not produced for CP or Jalan Amal.

**ORBIT's schedule model (Block 2 task 7, PR #17, on `main` since 22 Dec 2026):** the pattern is data, `config/class_schedule.json`, read by `demand/schedule_model.py`. Per stop, route and direction: a baseline, a peak multiplier and a weekend number. Going to the Cluster peaks in the 20 minutes before a lecture; going home peaks in the 20 minutes after one ends. *Example:* KDOJ outbound, Tuesday 7:45 → 3 × 6 = 18. Every number is a placeholder Samy sets.

**Friday has its own lecture slots (Samy, 22 Dec 2026; placeholders):** 08, 09, 10, 11, 15, 16, 17 — nothing between about 12:00 and 15:00, because of Friday prayers. Checked against UTM's documents: the Johor Bahru staff break on Friday is 12:15–14:45 (Pekeliling Pentadbiran 50/2024), and the Friday classes with a stated time in two Faculty of Computing undergraduate timetables (Sem II 2025/2026) are 8–10 am and 10 am–12 pm. Some postgraduate classes are listed at 14:00–16:50, several online, so the 15:00 restart is a simplification.

```python
LECTURE_SLOTS_HOURS = [8, 9, 10, 11, 12, 14, 15, 16, 17]
PRE_LECTURE_WINDOW = 20  # minutes before a slot = peak boarding window

STOP_PROFILES = {
    "kdoj_bus_e": {"baseline": 3, "peak_multiplier": 6,
                   "peak_destinations": ["cluster_t02", "cluster_t08"]},
    "klg_bus_e":  {"baseline": 2, "peak_multiplier": 5, "peak_destinations": ["cluster_t02"]},
    "kdse_bus_e": {"baseline": 2, "peak_multiplier": 5,
                   "peak_destinations": ["cluster_t02", "cluster_t08"]},
    "kp_bus_b":   {"baseline": 3, "peak_multiplier": 5,
                   "peak_destinations": ["cluster_t02", "kolej_9_10"]},
    "ktr_bus_f":  {"baseline": 2, "peak_multiplier": 4, "peak_destinations": ["cp", "jalan_amal"]},
    "ktho_bus_f": {"baseline": 2, "peak_multiplier": 4, "peak_destinations": ["cp"]},
    "ktdi_bus_f": {"baseline": 2, "peak_multiplier": 4, "peak_destinations": ["cp"]},
}

def crowd_arrivals(stop_instance: str, sim_time, minutes: float, scenario) -> int:
    profile = STOP_PROFILES[stop_instance]
    rate = profile["baseline"]
    if is_within_pre_lecture_window(sim_time, PRE_LECTURE_WINDOW):
        rate *= profile["peak_multiplier"] * scenario["peak_scale"]
    noise = random.uniform(1 - scenario["noise"], 1 + scenario["noise"])
    return int(rate * minutes * noise)
```

Destination probabilities per stop and time of day stay as in the earlier version (morning trips to the Cluster, midday and evening back to the colleges). With destination picking in the app, the simulator also draws transfer trips — for example KTR → Cluster: Bus F to CP, then Bus E.

The simulator can also take a **recorded demand history** in place of the engine, and a **proposed timetable** in place of the current one — so a timetable change can be tried against real recorded demand before UTM commits to it.

### Simulation clock

```python
TICK_SECONDS = 5
SPEED_MULTIPLIER = 1      # 1×, 5×, 10×, or as fast as possible for the observation months
```

---

## Scenario library

The four old presets (`normal_day`, `peak_morning`, `exam_week`, `low_demand`) become a library. Each scenario sets the crowd, the app share, how reliably drivers answer the turned-away question, which buses have door counters, and any disruption.

| Scenario | What it shows |
|---|---|
| Normal weekday | The baseline |
| First week of semester | Heavier, less predictable crowds |
| Exam week | Fewer people, spread out; odd peaks |
| Big event (convocation, career fair) | A crowd the schedule model doesn't expect — the strange-count flag |
| Heavy rain | More riders everywhere at once — several routes want the spare |
| Friday (12:40–14:00 gap), weekend, public holiday | Service-hour rules |
| A messy day | A bus breaks down; a jam on one route; a driver says "Can't" |
| Zero app users | ORBIT still works from the driver's "Yes, turned people away" |
| Unsure drivers | Drivers answer "Not sure" or nothing — ORBIT falls back on door counts and student taps, and does nothing when it cannot know |
| A late tap | A student left behind answers five minutes late — still counted, once |

To build over time with Samy's campus knowledge: the academic calendar, recurring events, and habits like "everyone heads to KDOJ after the 5 pm class".

---

## Observation mode in the simulator

For the FYP, the simulator plays the months a real deployment would spend watching.

1. Run many simulated days with the rollout stage set to `observe`.
2. ORBIT logs what it would have done each time (`SHADOW_WOULD_SEND`) and sends nothing.
3. Compare with what happened: did that bus really leave people behind?
4. The report reads: "ORBIT would have sent a spare 9 times; on 8 the bus really did leave people behind."
5. The same runs give the app share per stop and the first planning reports.

---

## Validation checks

Framed as software validation: the system meets its requirements under simulated demand. Run the same scenario twice — timetable only, and with ORBIT acting — as a **performance acceptance test**.

| Check | What is measured |
|---|---|
| People left behind | Count per departure and per day |
| Wait after being left behind | Minutes until the next seat |
| Empty runs | Trips that ran with almost nobody on board |
| Spare trips | How many, and how many were needed |
| Observation hit rate | Of the times ORBIT would have acted, how often it was right |
| Bunching | How often two buses on a route run too close together |
| Timetable kept | No scheduled departure removed or made later by an overflow response |

Pass marks are placeholders to set at build time.

---

## Deployment path — which demand sources are real

| Stage | What is real | What changes |
|---|---|---|
| FYP demo | Nothing physical; the simulator plays it all | — |
| Observation | App + driver taps + whatever GPS exists | Real data starts; ORBIT only watches |
| With door counters | Infrared door counters on buses | Real load per trip; app share can be learned properly |
| Mature | History replaces the class-schedule model | Reports and the spare's waiting spots come from real patterns |

Door counters are the one piece of hardware the full system requires (Samy, 23 Dec 2026: required for the full system, optional to start): privacy-safe, nothing to install at stops. The demo runs with a counter on every bus, plus runs without them to show how the fallback does.
