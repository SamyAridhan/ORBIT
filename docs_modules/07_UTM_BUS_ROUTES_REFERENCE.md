# Module 07 — ORBIT UTM Bus Routes Reference
> Rewritten 13 Nov 2026 from the UTM Fleet driver sheets Samy photographed on 17 Oct 2026
> (effective 12/10/2026; the A1 sheet is dated 6/10/2025).
> **Updated 17 Dec 2026** from UTM Fleet's official Facebook post of 5 Oct 2026 ("Kemas kini jadual
> perkhidmatan shuttle bas kampus sesi 2026/2027", effective 12/10/2026), screenshots sent by Samy.
> The Bus E, Bus B and Bus F tables below are read straight from those sheets, both columns.
> **The post has no E6 sheet: E6 doesn't run this semester (Samy, 17 Dec 2026).** The night times 07 used to give E6 are the F2 sheet's (see Bus E).
> **The previous version of this file was stale** (2019 / 2023 data: 2 Bus E buses, Sunday–Thursday
> service, a 60-minute gap between B1 and B2). None of that is true any more.
> Timetables change a little each semester. Treat this as the operating pattern, not fixed
> numbers — the real timetable belongs in a config file per semester (`02_GRAPH_AND_SIMULATION.md`).
> Do not invent stops or times. Where a sheet is missing, this file says so.

---

## Quick facts

- **Operating days:** Monday–Friday. No service on Saturday, Sunday, public holidays or semester breaks — **except** Bus E1 and E2, which run a weekend route (both sheets are in the post).
- **Friday:** no service 12:40–14:00 on all routes.
- Every sheet says arrival times "may not be accurate due to traffic".
- **Main interchange:** CP (Canselori / Center Point). Jalan Amal is the second.
- **Buses in the 5 Oct 2026 post:** A1; B1–B3; C1–C3; D1; **E1–E5**; F1, F2; G1, G2; H; weekend E1 and E2. **No E6 this semester** (Samy, 17 Dec 2026), though the 17 Oct photos showed one.
- **Every sheet has two columns:** departures from one end and departures from the other. A trip from each end is its own departure — on Fridays one can run while the other doesn't (example: E2 leaves KDOJ at 12:15 on a Friday, but its 12:45 from the Cluster doesn't run).

---

## Bus E — KDOJ / KLG / KDSE → Faculty Cluster

The route ORBIT is built on first.

**The sheets name only the main stops** (Samy, 23 Dec 2026). Bus E also passes PKU, KTF, Meranti, KTDI, P19, the electrical junction and several KTC shelters, and stops there if someone is waiting or wants to get off. Every stop, and the way home: `02`, "Bus E's real stops and road".

**Two paths (as the sheets give them):**
- **E1, E3, E5:** KDOJ – KLG – KDSE – CP – **N24** – KTC – Cluster (T02 – T08)
- **E2, E4:** KDOJ – KLG – KDSE – CP – **Jalan Amal (D05)** – KTC – Cluster
- E6: not running this semester (Samy, 17 Dec 2026). Earlier it ran via Jalan Amal.

**Which stops:** E1–E4 serve KDOJ, KLG and KDSE. **E5's sheet says "KDOJ to Cluster"** — KDOJ-only, as Samy assumed (16 Dec).

**Weekday timetable (from 12/10/2026).** Two columns per bus: leaves KDOJ, and leaves Cluster T02. `*` = no service on Friday (12:40–14:00, all routes).

| Bus | Path | Leaves KDOJ | Leaves Cluster T02 |
|---|---|---|---|
| E1 | N24 | 7:00 8:00 9:00 · 11:00 12:00 13:00* 14:00 · 16:30 17:30 | 7:30 8:30 9:30 · 11:30 12:30 13:30* 14:30 · 16:00 17:00 18:00 |
| E2 | Jalan Amal | 7:10 8:10 9:10 · 11:15 12:15 13:15* 14:15 · 16:45 17:45 | 7:40 8:40 9:40 · 11:45 12:45* 13:45* 14:45 · 16:15 17:15 18:15 |
| E3 | N24 | 7:20 8:20 9:20 · 11:30 12:30 13:30* 14:30 · 17:00 18:00 | 7:50 8:50 9:50 · 12:00 13:00* 14:00 15:00 · 16:30 17:30 18:30 |
| E4 | Jalan Amal | 7:30 8:30 9:30 · 11:45 12:45* 13:45* 14:45 · 17:15 18:15 | 8:00 9:00 10:00 · 12:15 13:15* 14:15 15:15 · 16:45 17:45 18:45 |
| E5 | N24, KDOJ-only | 7:40 8:40 · 10:00 11:00 · 15:15 16:15 · 17:30 | 8:10 9:10 · 10:30 11:30 · 15:45 · 17:00 18:00 (Cluster T02–T08) |

What the sheets show:
- **Morning:** a bus every 10 minutes from KDOJ, 7:00–8:50 (E1–E5 each hour), then E1–E4 at 9:00–9:30. Each bus leaves the Cluster 30 minutes after it left KDOJ.
- **After 9:30 until 11:00:** only E5 leaves KDOJ (10:00). This is how the sheets are, not missing data.
- **Evening:** each of E1–E4 *starts* at the Cluster (16:00, 16:15, 16:30, 16:45 — "no service" from KDOJ before that), because the evening rush is from the faculties home. E5 runs 15:15 – 18:00. Last departure 18:45 (E4 from the Cluster).
- Most pairs are 30 minutes apart, but not all: E5 leaves KDOJ at 16:15 and the Cluster at 17:00 (45 minutes), and its 15:15 → 15:45 pair is followed by the 16:15. A bus can also start its day at either end.

**Weekend (Saturday and Sunday), E1 and E2** — both KDOJ / KLG / KDSE → **K9/10** via CP – N24 – KTC. No service on public holidays.

| Bus | Leaves KDOJ | Leaves K9/10 |
|---|---|---|
| E1 | 7:30 9:00 11:00 13:00 15:00 17:00 | 8:00 9:30 11:30 13:30 15:30 17:30 |
| E2 | 8:00 10:00 12:00 14:00 16:00 18:00 | 8:30 10:30 12:30 14:30 16:30 18:30 |

**The old "E6 night" line was wrong.** 07 used to say "Night (E6): from KDOJ 19:45, 20:15; from CP (FABU) 20:00, 22:00, 23:00". Those are exactly the night times on the **F2** sheet (and on A1 and C2). The post has no E6 sheet. Coddy's clash in Block 2 task 5 (those times don't fit one Bus E cycle) came from this mix-up.

**What this means for ORBIT:**
- UTM already adds buses — Bus E went from 2 to 5 (6 earlier this year). E5 is a fixed extra that runs whether anyone is waiting or not. In ORBIT's design, buses like these *can* become the **shared spare pool** (`01_AGENT_DESIGN.md`); the default fleet keeps them scheduled (Samy, 17 Dec).
- A bus gets back to the terminus only a few minutes before its next departure. So "the next bus leaves early" is rarely possible — which is why the spare waits nearby instead.
- Jalan Amal is a real stop on half of Bus E's trips to the Cluster, and on none going home (Samy, 23 Dec 2026).
- PKU is a Bus E stop (Samy, 23 Dec 2026, reasoned from the road). This file said the opposite until 24 Dec.

---

## Bus B — KP → Faculty Cluster (B1–B3)

```
KP → K9/10 → T02 → T08 → K9/10 → KP
```

Weekday only. Two columns: leaves KP, leaves Cluster T02. `*` = no service on Friday.

| Bus | Leaves KP | Leaves Cluster T02 |
|---|---|---|
| B1 | 7:00 7:30 8:00 8:30 9:00 9:30 · 11:35 12:15 12:55* 13:35* 14:15 · 16:20 17:00 17:40 | 7:15 7:45 8:15 8:45 9:15 9:45 · 11:15 11:55 12:35 13:15* 13:55* 14:35 · 16:00 16:40 17:20 18:00 |
| B2 | 7:10 7:40 8:10 8:40 9:10 9:40 · 11:45 12:25 13:05* 13:45* 14:25 · 16:30 17:10 17:50 | 7:25 7:55 8:25 8:55 9:25 9:55 · 11:25 12:05 12:45* 13:25* 14:05 14:45 · 16:10 16:50 17:30 18:10 |
| B3 | 7:20 7:50 8:20 8:50 9:20 9:50 · 12:00 12:40* 13:20* 14:00 14:40 · 16:45 17:25 18:05 | 7:35 8:05 8:35 9:05 9:35 10:05 · 11:40 12:20 13:00* 13:40* 14:20 15:00 · 16:25 17:05 17:45 18:25 |

- Morning: a bus every 10 minutes from KP, each on a 30-minute cycle (leaves the Cluster 15 minutes after KP).
- Midday and evening: 40-minute cycles; midday and evening start at the Cluster.

---

## Bus C — K9/10 → KTC → CP → Jalan Amal (C1–C3)

```
K9/10 → KTC → CP → Jln Amal → KTC → K9/10
```

- Morning peak: every 10 minutes.
- C2 has a night service.

---

## Bus D (D1 sheet only)

```
CP → N24 → FKT (N29) → P19 → CP        every 30 minutes
```

**Conflict, not resolved:** the older reference (and the official map legend quoted in earlier modules) had Bus D as KDOJ – KLG – KDSE – PKU – CP – Jln Amal – KDOJ. The Oct 2026 D1 sheet shows the loop above. The other D sheets are missing. Bus D is not modelled until Samy supplies them.

---

## Bus F — KTR → KTHO → KTDI → Jalan Amal → CP (F1, F2)

```
KTR → KTHO → KTDI → Jln Amal → CP → KTR        (sheet title: "KTR to Lingkaran Ilmu")
```

Weekday only. Two columns: leaves KTR (K01), leaves **FKE (P19a)** — the turn-round point. FKE (P19a) isn't in ORBIT's route map yet; where it sits on the loop is for Samy to say when Bus F is built. `*` = no service on Friday.

| Bus | Leaves KTR | Leaves FKE (P19a) |
|---|---|---|
| F1 | 7:05 7:35 8:05 8:35 9:05 9:35 · 11:35 12:15 12:55* 13:35* 14:15 · 16:25 17:05 17:45 18:25 | 7:20 7:50 8:20 8:50 9:20 9:50 · 11:15 11:55 12:35 13:15* 13:55* 14:35 · 16:05 16:45 17:25 18:05 18:45 |
| F2 | 7:15 7:45 8:15 8:45 9:15 9:45 · 11:45 12:25 13:05* 13:45* 14:25 · 16:35 17:15 17:55 · **19:45 20:15** | 7:30 8:00 8:30 9:00 9:30 10:00 · 11:25 12:05 12:45* 13:25* 14:05 14:45 · 16:15 16:55 17:35 · **20:00 · 22:00 23:00** |

- Morning: a bus every 10 minutes from KTR (F1 and F2 alternate), 30-minute cycles; leaves FKE 15 minutes after KTR.
- **F2 has the night service** (bold) — the times 07 used to give to E6.

---

## Bus G — KTR / KTHO / KTDI → N24 → FKT (N29) → P19 → CP (G1, G2)

- About every 15 minutes.

---

## Bus H — CP → Jalan Amal → V01 (Taman U) → CP

- Every 30–40 minutes.

---

## Bus A1 — KP → CP → Jalan Amal → KP

- Every 30 minutes, plus a night service.

---

## Stops shared by more than one route

| Stop | Routes | Note |
|---|---|---|
| CP | A, C, D, E, F, G, H | Main interchange. Students change bus here. |
| Jalan Amal | A, C, E (E2/E4), F, H | Second interchange, and a real stop on half of Bus E's trips. |
| N24 | D, E (E1/E3/E5), G | Shared stop |
| KTC | C, E | Shared stop |
| KDOJ / KLG / KDSE | E (and D on the older map) | |
| K9/10 | B, C, and E1 / E2 on weekends | |

**Counting at shared stops:** a student who picks a bus in the app counts for that bus, at any stop — CP and Jalan Amal included. ORBIT only declines to *guess* at CP and Jalan Amal when nobody there uses the app, because seven routes pass through and it can't tell who wants which bus.

**Changing bus:** the app plans it. Example: K9/10 → KDOJ is Bus C to CP, then Bus E. Example inside the simulated routes: KTR → Cluster is Bus F to CP, then Bus E.

---

## Simulation scope

Three routes: **Bus E** (built first), **Bus B**, **Bus F**. Buses, spares and timetables are loaded from data files, so adding a route later is adding data.

---

## Seeing the routes (24 Dec 2026)
Bus E's real road and stops can be driven and walked on the 3D map (`ORBIT_3D_MAP.md`, with every leg in metres). **The bus park:** Samy always sees many buses at the car park by the stadium ("if I'm not mistaken"); by road it is about 3.6 km, 8 minutes, from KDOJ.

**What the timetable leaves open on Bus E:** from KDOJ there is no bus between 7:40 and 8:00, or between 8:40 and 9:00, where E6 used to run. A crowd left there every day needs a timetable trip, not a spare.

---

## Still missing

- **How many students are left behind, on which bus and how often.** No numbers were found (24 Dec 2026, English and Malay). Samy's own memory of riding Bus E would be a better start for the simulator than made-up crowds.
- The other Bus D sheets.
- Whether Bus E really drives from T08 round to T02 before going home (Samy's assumption, 16 Dec). The rest of the way home is known (`02`).
- Where FKE (P19a) sits on Bus F's loop.
- Whether Cluster T04 is a stop. T06 is (Samy, 23 Dec 2026).

Samy supplies these when convenient. Until then they are marked as assumptions in the config.
