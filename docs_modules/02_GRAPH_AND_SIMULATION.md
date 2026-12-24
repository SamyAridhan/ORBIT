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

# Bus E: see "Bus E's real stops and road" below. Out via N24 (E1, E3, E5) or via
# Jalan Amal (E2, E4); home the same way for all of them. E5 is KDOJ-only.

# Bus F: KTR → KTHO → KTDI → Jln Amal → CP
F_STOPS = ["ktr", "ktho", "ktdi", "jalan_amal", "cp"]

# Bus G: KTR/KTHO/KTDI → N24 → FKT (N29) → P19 → CP
G_STOPS = ["ktr", "ktho", "ktdi", "n24", "fkt_n29", "p19", "cp"]

# Shared by more than one route. A ROUTING fact only.
INTERCHANGE_NODES = ["cp", "jalan_amal", "n24", "ktc"]
```

**E5 and E6 — assumption set by Samy (16 Dec 2026).** The Oct 2026 sheets show E5 and E6 as KDOJ-only (`07`). Samy's assumption: they drive the same road past KLG and KDSE **without stopping**. So a path needs two lists: the road the bus drives (for arrival times) and the stops it calls at (for "which bus can I take" and for setting waiting people against its seats in the whole-route count, Block 4). Built in Block 2 task 5 (PR #9): variants `via_n24_kdoj_only` and `via_jalan_amal_kdoj_only` drive the same 15-stop cycle and carry a `calls_at` set without KLG and KDSE (both ways); `get_eta(..., calls_at)` gives `None` for a stop the bus drives past, and the timetable loader refuses a start at a stop the bus doesn't call at.

**Weekend (task 5):** E1 runs KDOJ / KLG / KDSE → K9/10 via CP – N24 – KTC (`07`), path `weekend_k9_10_via_n24` (13 stops) with the new place `kolej_9_10`. KTC ↔ K9/10 = 4 min each way — a **placeholder Samy sets**. Cycle 46 min.

**Bus D is not modelled yet.** The older reference had D as KDOJ – KLG – KDSE – PKU – CP – Jln Amal. The Oct 2026 D1 sheet shows CP → N24 → FKT (N29) → P19 → CP. The other D sheets are missing. PKU is a Bus E stop too (Samy, 23 Dec 2026).

**"Interchange node" is a routing word.** It means a stop that sits on more than one route's path. It says nothing about demand. The old rule that CP and Jalan Amal "never signal" is gone (`01_AGENT_DESIGN.md`); do not reuse this list for anything about counting people.

### Bus E's real stops and road (Samy, 23 Dec 2026; tracker 3.28)

> Collected with Samy from Google Maps and Street View. The data is in `config/` since PR #24 (24 Dec 2026). Older passages in this file that name `ktc`, `jalan_amal` or `kolej_9_10` on Bus E, a 15-stop cycle, or a way home through N24 or Jalan Amal describe what was built before it.

**The stopping rule (Samy):** a place with a bus stop shelter is a proper stop. Any bus that passes it stops if someone is waiting there or wants to get off; otherwise it drives on. UTM's sheets list only the main stops, and they change often.

**The road (Samy).** Jalan Amal is a one-way shortcut through the campus ring, from the CP side to the electrical faculty. A bus going out takes the ring past N24 **or** Jalan Amal, never both. Going home it takes neither: KTC, electrical junction, south of the ring, CP, Jalan Meranti, PKU, KDSE.

| ID | Stop | Latitude, longitude | Circle | Where it comes from |
|---|---|---|---|---|
| `kdoj` | KDOJ | 1.5755777, 103.619678 | 80 m | Map pin. Where a waiting bus parks is not known |
| `klg` | KLG | 1.57257, 103.62084 | 80 m | Shelter by blocks X1–X2. OpenStreetMap's point; it matches Samy's Street View screenshots (24 Dec 2026, photos from Jul 2016). Replaces the guess 1.5734724, 103.6204145, 110 m away |
| `kdse_boys` | KDSE (boys) | 1.5680599, 103.6245776 | 80 m | Shelter, on the side going home to KLG (Samy's photo, 24 Dec 2026). 315 m from `kdse` |
| `kdse` | KDSE | 1.5666244, 103.6270271 | 80 m | 2 shelters, one on each side of the road (Samy's photo, 24 Dec 2026) |
| `pku` | PKU | 1.5585183, 103.6277156 | 80 m | Middle of 2 shelters, 33 m apart |
| `ktf_1` | KTF 1 | 1.5579596, 103.6296758 | 80 m | Middle of 2 shelters, 85 m apart |
| `ktf_2` | KTF 2 | 1.5590384, 103.6313271 | 100 m | Middle of 2 shelters, 132 m apart, both on the side towards CP |
| `meranti` | Meranti | 1.559423, 103.6327846 | 80 m | Middle of 2 shelters, 33 m apart |
| `cp` | CP | 1.5596991, 103.6347539 | 100 m | Map pin |
| `ktdi` | KTDI | 1.5627121, 103.6365757 | 80 m | Shelter |
| `n24` | N24 | 1.5626438, 103.6391773 | 80 m | Shelter |
| `p19` | P19 | 1.560404, 103.6415172 | 80 m | Shelter |
| `jalan_amal_1` | Jalan Amal 1 | 1.5612124, 103.6366122 | 80 m | Shelter (D01) |
| `jalan_amal_2` | Jalan Amal 2 | 1.5609848, 103.6394018 | 80 m | Shelter near D06; probably the "D05" on UTM's sheet (Chatty's guess) |
| `electrical` | Electrical | 1.5583152, 103.6402972 | 80 m | Junction. "People always wait here" |
| `ktc_a` | KTC A | 1.554784, 103.6482129 | 100 m | One of 3 shelters; the others are 44 m and 60 m away |
| `ktc_b` | KTC B | 1.5553366, 103.6465375 | 80 m | Shelter by S05 |
| `ktc_c` | KTC C | 1.5551522, 103.6445915 | 80 m | Middle of 2 shelters, 57 m apart |
| `ktc_d` | KTC D | 1.5565689, 103.6425893 | 80 m | Shelter, seen on the side going to the Cluster only |
| `kolej_9` | K9 | 1.5586569, 103.6491731 | 80 m | Shelter; weekends, passed twice |
| `kolej_10` | K10 | 1.5605172, 103.6488142 | 80 m | Shelter; weekends, where the bus turns round |
| `cluster_t02` | Cluster T02 | 1.56442, 103.6533449 | 80 m | Shelter |
| `cluster_t06` | Cluster T06 | 1.5625253, 103.6557588 | 80 m | Junction, "where they really pick up" |
| `cluster_t08` | Cluster T08 | 1.5601057, 103.6557846 | 80 m | Shelter |

Expect 10 to 20 m of error. Not stops: Arked Lestari, T03.

**Found by comparing with Samy's photos on the 3D map (24 Dec 2026):** `ktf_2`'s point is the middle between two shelters, so nothing stands there. The eastern one (green, with a red bay) is near 1.55939, 103.63192; the 100 m circle covers both, so nothing has to change. **K10's shelter is on the east side** of the road: the weekend bus turns round first and then stops.

**KDSE (boys) is a stop of its own (24 Dec 2026).** Until then it was "not a stop, just the roadside". Samy's photo shows a real shelter there, so his stopping rule makes it one. It is too far for `kdse`'s circle, so without it a boy waiting there would never be counted. *Built in PR #24.*
- It is on **both** the way out and the way home. The shelter is on the way-home side; going out, no shelter was seen, and boys stand by the road or walk to KDSE's shelter towards PKU (Chatty's reading, not confirmed by Samy).
- E5 skips it, like KLG and KDSE (the same guess).

**The paths** (one full cycle each):
- **Out via N24:** KDOJ, KLG, KDSE (boys), KDSE, PKU, KTF 1, KTF 2, Meranti, CP, KTDI, N24, P19, Electrical, KTC D, C, B, A, T02, T06, T08
- **Out via Jalan Amal:** the same, with Jalan Amal 1 and 2 in place of KTDI, N24 and P19
- **Home, every bus:** T08, round to T02, KTC A, B, C, D, Electrical, CP, Meranti, KTF 2, KTF 1, PKU, KDSE, KDSE (boys), KLG, KDOJ
- **Weekend:** as via N24 to KTC A, then K9, K10, K9, KTC A, and home

**T06 is on both stretches, like T08:** a bus at T06 is still on its way to T08, and students get on there to go home. So the way home starts at T06 (Chatty's reading, not confirmed by Samy).

**No Bus E goes home from KTDI, N24, P19 or Jalan Amal.** A student there who picks a home college is "direction unknown" and gets no arrival time. The nearest stops with a bus home are Electrical and CP. **Open for the trip plan (Block 6 / 12):** tell them to walk there.

### Base travel times (all estimates — placeholders)

**Bus E.** One rule (Chatty, 24 Dec 2026): straight-line metres ÷ 276, rounded, at least 1 minute. 276 is the pace that keeps KDOJ → T08 via N24 at the 26 minutes already checked against the timetable. Every segment is 1 minute except:

| Segment | Minutes |
|---|---|
| KLG ↔ KDSE (boys) | 3 (then KDSE (boys) ↔ KDSE is 1, so every total below stays the same. With KLG's real point the rule would give 2; kept at 3 until a real ride is timed) |
| KDSE ↔ PKU | 3 |
| Electrical → CP (home) | 2 |
| KTC A ↔ Cluster T02 | 4 |
| Cluster T08 → T02 | 2 |
| KTC A ↔ K9 | 2 |

- Via N24: **24 min** to T02, **26** to T08. Via Jalan Amal: **23** and **25**. Home from T02: **22**. Cycle: 50 and 49 min. Weekend: 23 min to K10, 21 back.
- Timetable check: each Bus E leaves KDOJ and leaves Cluster T02 30 minutes later. With the loop that is 28 min of driving via N24 and 27 via Jalan Amal. All 114 legs fit, with no warnings.
- **Before the real stops — return leg as built in Block 2 task 4 (PR #8):** each path in `config/routes.json` is one full cycle, KDOJ to KDOJ (15 stops; the return leaves from the second T02, index 8); 18 segments. Cycle: 52 min via N24, 54 via Jalan Amal. Each bus runs a 60-minute cycle, so the simulator needs it. **Assumption set by Samy (16 Dec 2026), until the real stop order is known:** the outbound path in reverse with the same times — **except at the Cluster**, where the loop is one-way (T02 → T08): the bus closes the loop T08 → T02 (placeholder, 3 min), leaves T02 for the return, then KTC → its own variant (N24 or Jalan Amal) → CP → KDSE → KLG → KDOJ. T02 is visited twice in one cycle.
- **Travel times are data** since task 4: `config/routes.json` → `E.edges` (`{"from", "to", "minutes"}`, optional `note`), read by `load_edges("E")`. Every placeholder now lives in `config/`.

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

> **An arrival time is plain travel time, plus any hold that is left, plus the wait if the bus is parked before its next trip. Nothing else.**

**The wait (Samy, 23 Dec 2026; tracker 3.27; built in Block 3 task 3).** A bus parked at the start of its next trip isn't leaving yet, so the time until its scheduled leave time is added. *E1 is at KDOJ at 10:00 and leaves at 11:00: KLG is 61 min away, not 1.* Once the leave time has passed and it is still parked, only the driving time counts. Details worked out by Chatty on a copy of the code (24 Dec 2026), for task 3:
- **Which trip:** the first of its trips from that place whose following trip hasn't started yet. "The next leave time" would be wrong: a bus still there at 8:02 on its 8:00 trip would show 59 minutes.
- **No trip left today: no arrival time** (TC204).
- **"Parked"** means its place is the trip's start and it is within twice the stop's circle (placeholder). With the circle alone, a bus parked 60 m from the pin showed a wrong short time in 178 of 200 waits (TC205).
- **Open, for Samy:** a bus on its way out also has a wait ahead of it at T02 or K10, usually 2 to 3 min on weekdays, 7 at weekends, and 62 for E3's 12:30 on a Friday. His rule says a moving bus is unchanged, so a student going home is told a time that is too short. Chatty suggests adding that wait too.

1. Where PAJ's own ETA exists, use it.
2. Otherwise: sum the base travel times from the bus's position to the stop along its path, and add `hold_remaining`.
3. If the position is only a timetable estimate, label the result "approximate". **Task 3's rules (Chatty, 24 Dec 2026):** with no live position the arrival time is the timetable's own time at that stop, with the time it is due. A due time that has just passed stays for 5 minutes (placeholder), because ORBIT doesn't know the bus left. Between two trips that don't start where the last one ended, ORBIT gives no place at all. An estimate never becomes a departure and never influences the GPS tracking (TC206).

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
**Drive times are needed to every stop, not only to route starts (24 Dec 2026; tracker 3.30).** The extra bus joins at the first stop where people were left (`01`). They can be worked out from the route map instead of typed in. *Not built: `config/fleet.json` still has route starts only. Due with Block 9, or in Block 4 if the log says which stop the spare would have joined.*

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
6. **The rules for the watching stages apply here too** (Samy, 24 Dec 2026; `01`): the pretend spare is busy for the whole trip and the drive back; each case records how long the people waited and which waiting place would have been in time; the report says whether the marks for moving on are met, and which overflows repeat on most days.

The simulator can check something real life can't: the true number left behind, against what ORBIT thought.

### The fair contest (Samy, 24 Dec 2026; TC199)
The same recorded people, three runs: (1) today's timetable; (2) the timetable plus one bus and driver on fixed extra trips, as many as fit in the duty hours, at the worst times; (3) the same bus, driver and hours as a spare. Compare people left behind, excess wait and driver hours. The report names the best, even when it isn't the spare. Runs 1 and 2 can be done after Block 7; run 3 needs Block 9.

---

## The 3D map as the simulator's window (24 Dec 2026)

A true-size 3D UTM (`ORBIT_3D_MAP.md`). It is **not** the simulator and ORBIT never reads from it. What it can lend, if Samy wants it:
- **A picture of a run:** the injector or the message bridge sends it bus positions and queues, and it draws them. A run can be recorded and played again.
- **Lateness:** its traffic rules and travel times run without the page (`traffic.js`, `travel_times.mjs`).
- **Checking data by eye:** stop circles over real shelters. This is how KLG, KTF 2 and K10 were found.

Its own "pretend day" uses made-up people and its own rules. Never quote its passenger numbers as ORBIT's.

---

## Validation checks

Framed as software validation: the system meets its requirements under simulated demand. Run the same scenario twice — timetable only, and with ORBIT acting — as a **performance acceptance test**.

| Check | What is measured |
|---|---|
| People left behind | Count per departure and per day |
| Wait after being left behind | Minutes until the next seat |
| Excess wait | How much longer people waited than the timetable promises, counting every bus and counting only buses with room (`01`) |
| Helped | Of the real cases, how often the spare came at least 3 minutes before the next bus with room |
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
