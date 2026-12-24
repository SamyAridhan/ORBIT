# UTM campus in 3D (rewritten 24 Dec 2026)

> Samy asked for it on 24 Dec 2026: a recognisable, true-size 3D UTM, first for the demo, then for observing and testing ORBIT, and drivable by code. Chatty built it. **Not in the repo and not part of any block yet.** Checks and Samy's sign-off: `17_3D_MAP_QA.md`.

**Open it:** "UTM campus in 3D", https://claude.ai/artifact/YD4id2GL9JVL64gxUJA8Xy (private to Samy; any browser with 3D graphics).
**The funny version** (costumes, silly walks), kept as Samy asked: "UTM campus in 3D (funny version, 24 Dec)", https://claude.ai/artifact/USSMuBqDKAS47nkY7K5wwb. The main map now shows normal students; View → Funny students brings the others back.
**Run it on a computer:** `orbit_3d_map.zip`, unzip, `python serve.py`. Needed whenever code drives the map: the Claude page can't be reached by code.
**Where it should live: Samy hasn't decided.** Chatty's suggestion: the Claude page for viewing and demo; the files in the ORBIT repo in their own folder (say `campus_map/`), through a small Coddy task; a copy on the laptop on demo day.

**How it fits into ORBIT, in one picture:**
```
Now:      made-up people, ORBIT's recorded answers, the hand-written plan  →  3D map  →  your eyes
Block 5:  ORBIT's messages (buses/+/state, stops/+/+/state)  →  small bridge  →  3D map
Block 7:  simulator  →  ORBIT  →  bridge  →  3D map, and a recording of the run
```
Arrows only go **to** the map. No agent, test or requirement reads from it (`05` Trap 18).

**The rule that keeps it safe: it only draws. It decides nothing.** Whatever is on screen says which of these it is: made-up demo, a test of ORBIT's real code, the plan, or live from ORBIT.

---

## What it can do, and when to use it

| Part | What it is | Use it for |
|---|---|---|
| **The campus** | 3,982 buildings, the roads, hills, lakes, drains, 1 unit = 1 metre | Explaining any stop, road or distance to anyone |
| **Pretend day** | E1 to E5 on UTM's real Oct 2026 timetable and Bus E's real road. The passengers are made up | Seeing why buses fill up; the opening of the demo |
| **ORBIT check** (button) | 6 scenes: where a bus really was, and what ORBIT's **real tracking code** (`38b384b`) said | Block 3: deciding the GPS rule, and the sign-off |
| **Spare bus** (button) | The plan in `01` as 4 scenes: nearby, further away, none, and "the answer comes too late" with both endings. **Hand-written, not ORBIT running.** Plays at normal speed and cuts to the next moment, with the clock on screen | Block 4's gate: Samy confirms the plan by watching it. Later: explaining it to the panel |
| **Live feed** | Code sends buses, queues and events; the map draws them; a report can be read back | Blocks 5, 7, 9: watching ORBIT and the simulator |
| **Record and replay** | Every message kept in a file, played again at any speed | Showing a bug, or two runs of the same day (R16) |
| **Traffic** | Cars with rules, breakdowns, closed roads, all adjustable | Block 7's "messy day"; realistic lateness |
| **Walk mode** | First person, W A S D and mouse, get on and off buses | Demo; judging what a student sees |

## For each block (a reminder to use it)

| Block | What to do with the map |
|---|---|
| 3 | Real stops: draw the new `stops.json` circles over the shelters before merging. Sign-off: rerun `orbit_check/` on the finished tracking and add the driver's card situations as scenes |
| 4 | **Before it starts:** Samy watches the "Spare bus" scenes and says yes or what to change. After: replace the hand-written text with what the Coordinator really logged |
| 5 | A small bridge: subscribe to `buses/+/state` and `stops/+/+/state`, send them to the map. The first time ORBIT itself is on screen |
| 7 | The injector and the simulator feed it. Use `traffic.js` for lateness and `travel_times.mjs` for travel times (both run without the page). Record each scenario |
| 8 | Replay the day behind a number in a report; show where excess wait is worst |
| 9 | The same 4 scenes, now played by the real Coordinator. They must look the same as the plan. Then the fair contest: the same morning three times, side by side |
| 10 | Two buses too close, a hold, the gap opening: easiest to judge by eye |
| 12, 13 | Next to the student app and the dashboard, so all three can be seen to agree |
| Demo | Pretend day, then ORBIT check, then the spare bus. Record it beforehand as a backup |

**When a rule in `01` changes, change `web/plan.js` too** and run `node plan_test.mjs`. An old scene on screen is worse than none. *Checked 24 Dec afternoon against the new rule "the extra bus joins where people were left": the four scenes still hold, because in all of them people are left at KDOJ. A fifth scene at KDSE would show the new rule; not made.*

---

## How code drives it
Open `http://localhost:8765/?feed=/state&report=/report` and POST the whole picture to `http://localhost:8765/state`:
`{"hour":8.5,"buses":{"E1":{"lat":1.5666,"lng":103.6270,"passengers":21,"capacity":45}},"stops":{"KDSE":{"waiting":14,"level":"HIGH"}}}`
- A bus left out of the message disappears. `level` is a colour only. Bad messages are refused with the reason.
- It can also set rain, events, a second see-through bus at its GPS position, traffic, closed roads, breakdowns and the camera. All fields are in the zip's `README.md`.
- **Read back:** GET `/report`. **Record:** `python serve.py --record monday`. **Replay:** `/?replay=recordings/monday.jsonl&speed=5`.

## What is measured and what is estimated
| Measured | Estimated |
|---|---|
| Positions and outlines of buildings, roads, lakes, courts (OpenStreetMap) | Building heights (from the floors that type usually has), road widths |
| Bus E's stops (Samy, 23 and 24 Dec) | Where most trees stand; colours of the colleges (by eye, from public photos) |
| **What the bus stops look like** (24 Dec): built by eye to match Samy's own Street View screenshots of 23 Dec, for every Bus E stop he photographed. Also from them: the fronts of D01, N24, D07, the cream block behind Jalan Amal 2 and T02; the red brick of KTF and KRP; plain kerbs; no yellow boxes on the road | Exact sizes of the shelters. **The main gate is still wrong** and waits for Samy's pictures. Buildings nobody has photographed still have a general look |
| **The slopes:** Copernicus satellite heights, one every 30 m. **The bus park:** the car park by the stadium, where Samy always sees many buses (24 Dec, "if I'm not mistaken") | How many buses stand there, and how buses turn round at KDOJ (drawn on the small real roads west of the shelter); Bare soil, dry grass, leaves, drains, and three patches (the hill steps behind KDSE, the dry field beside them, the dark middle of the stadium field), placed by eye |

- **Heights.** The first version used points about 180 m apart and was up to 18 m wrong (KDSE boys: drawn at 64 m, really about 46). The satellite sees roofs and tree tops, so those were taken out, then roads, buildings and fields were levelled into the slope. At the 24 stops half are within 1 m of the satellite; the furthest, Jalan Amal 1, is 6 m lower (buildings around it).
- **Google Maps and Street View were only looked at** to see what kind of ground UTM has. Nothing was traced or copied; their terms don't allow it.
- **Credits that must stay:** OpenStreetMap (on screen always), Copernicus (in the View panel). The characters from outside are CC0: KayKit by Kay Lousberg, the robot by Tomas Laulhe. Costumes, faces and jokes were made for this map.
- **The capacity on the bus labels is 45** (seats plus standing, tracker 3.23), a placeholder.

**Speed on Samy's laptop, small window, High (24 Dec):** 45 to 62 pictures a second. Full screen not measured. It lowers its own quality when slow; the View panel has the setting.

## What it taught us about ORBIT
1. **The gap between Case 1 and Case 2** (found writing the scenes, 24 Dec; in `01`, for Samy). As written, Case 1 is chosen whenever the spare can arrive before the next bus leaves. A spare that can cover 7:40 can by definition arrive by 7:40, so Case 2 is almost never chosen. The missing rule is what "nearby" means.
2. **The two-readings rule fails with slow GPS** (`ORBIT_TRACKING_CHECK_24DEC.md`): right 99.6% at one reading every 10 seconds, 29% at 30.
3. **KLG:** the map has "KLG Bus Stop" at 1.57257, 103.62084, about 110 m from the old guess in `02`, outside its 80 m circle. **Settled 24 Dec: Samy confirmed the map's point.** It is in `02` and in the code (PR #24).
4. Samy's pins agree with the official map: most within 5 to 16 m of a mapped stop; PKU 19 m, KTC D 34 m. Two pins need care (24 Dec, from his screenshots): **KTF 2** in `02` is the middle point between two shelters 132 m apart, so nothing stands there; the map now stops at the green shelter with the red bay, near 1.55939, 103.63192. **K10's** shelter is on the east side of the road, so the weekend bus turns round first and then stops.
5. **The bus park is about 8 minutes from KDOJ** (3.6 km by road, 28 km/h on average, in the map). So a spare called from there for a 7:30 overflow is back in time for 7:40 only if everybody answers within about a minute. A spare that already waits at KDOJ in the rush leaves within 2 minutes. Scene 1 shows it waiting at KDOJ, scenes 2 and 4 coming from the bus park. Where it should wait is Samy's to decide.

## Bus E in metres and minutes
**One round trip:** via N24 18.4 km, via Jalan Amal 18.0 km, weekend 13.6 km. The map's way home leaves out KTF 2; `02` includes it and wins.

**Slopes on Bus E's road:** half of it is under 3%, the steepest short piece about 14%.

**Driving times, pretend buses in pretend traffic** (`node travel_times.mjs`). The bus speed (30 km/h) was chosen so a whole trip roughly matches `02`, so the totals prove nothing. The share between legs is worth reading. A finding, not a decision:

| Leg | Minutes in `02` | In the map |
|---|---|---|
| T02 → T06 | 1 | 1.9 |
| T02 → KTC A (home, with the loop's road) | 4 | 4.8 |
| CP → Meranti (home) | 1 | 1.4 |
| KLG ↔ KDSE (boys) | 3 | 1.9 |
| KDSE ↔ PKU | 3 | 2.3 to 2.4 |

Heavy traffic changes only two legs much: Electrical → CP (1.8, up to 4.4) and P19 → Electrical (0.6, up to 2.3).
**A rough check (24 Dec):** Samy looked up WA3 KDSE to T02 by car: 14 min, 6.2 km. The map's road is 6.1 or 6.5 km and its bus takes about 16 min with stops; `02` says 18 to 19. One real ride timed by Samy would settle it.

Metres by road:
- **Out:** KDOJ 365 KLG 839 KDSE (boys) 355 KDSE 1080 PKU 312 KTF 1 about 335 KTF 2 about 97 Meranti 289 CP (KTF 2 at its real shelter since the afternoon of 24 Dec)
- **CP via N24:** CP 406 KTDI 299 N24 394 P19 272 Electrical. **Via Jalan Amal:** CP 310 Amal 1 332 Amal 2 346 Electrical
- **KTC and Cluster:** Electrical 336 KTC D 432 KTC C 236 KTC B 196 KTC A 1825 T02 780 T06 412 T08 1080 T02 2113 KTC A
- **Home:** KTC A 197 KTC B 233 KTC C 438 KTC D 331 Electrical 808 CP 539 Meranti 391 KTF 1 316 PKU 1088 KDSE 345 KDSE (boys) 838 KLG 369 KDOJ
- **Weekend:** KTC A 517 K9 284 K10 (with the turn before it) 203 K9

## Waiting for
- **The main gate:** 3 pictures from Samy (outside facing it, from the lake side, from above), or his laptop connected so Chatty can look at Street View. The real roof is one long narrow building over both roads, beside the guard house; the map draws it twice, in the wrong shape.
- **Other buildings beside Bus E's road,** the same way.
- Class schedules from FKM, FKA, FC and others (Samy is collecting them): for the made-up passengers and for `class_schedule.json`. Names, matric and IC numbers covered first.
- Where the map should live (Samy).
