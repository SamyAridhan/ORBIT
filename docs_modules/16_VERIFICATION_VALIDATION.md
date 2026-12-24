# Module 16 — Verification and Validation (V&V)
> New module, 23 Dec 2026. Samy asked for QA, verification, validation and requirement checking to be
> enforced, not just planned, and approved the four parts below the same day.
> The gate reads the tables marked **[gate]**. Keep their column order and headings.
> The table contents (how each requirement is checked, its test cases, its block) are Chatty's
> draft from `01`, `12` and `14`; Samy can change any row.

---

## In plain words

| Word | Question | How ORBIT checks it |
|---|---|---|
| **QA** | Are the tests strong enough to catch broken code? | The gate (`15`): coverage, mutation, flaky check |
| **Verification** | Did we build it the way the design says? | Every test case in `01`, plus Chatty's review of each pull request |
| **Requirement coverage** | Is every requirement checked by something? | The two tables below, read by the gate |
| **Validation** | Is it the right system for real use? | Samy's sign-off at the end of each block; full-system runs after Blocks 7, 9 and 13 |

*Example.* "Capacity is 45, and the bus is full at 45" can pass every test (verification) and still be wrong if a real bus holds 60 (validation).

---

## The rules

1. **Only real IDs count.** A test names its ID at the start of the comment above it (`# TC141, R2: ...`) or in its name (`test_tc141_...`). An ID in the test's body doesn't count, and an ID that isn't in `01` or `14` is an error.
2. **Every requirement in `14` has one row here, and at least one test case.** A new requirement without a row turns the gate red.
3. **A block closes only when** every test case due in it is named by a passing test, every walkthrough due in it is recorded, and Samy has signed it off.
4. **The next block's work can't start before that.** A new test may not name a test case due in a block later than the current one.
5. **Only Samy signs.** Coddy never writes a sign-off row on his own; Chatty writes it after Samy's yes in chat. This file is on the gate's protected list, so a pull request that changes it is red by design and needs Samy's bypass.

**What this can't do.** The gate sees that a test *names* TC112. It can't see that the test really *checks* TC112. So at the end of each block, Coddy lists every test case due beside the test that covers it, and Chatty compares the two line by line before Samy signs.

---

## Current block [gate]

| Current block |
|---|
| 3 |

---

## Requirements [gate]

"Finished in" is the block where the last piece is built. Before that, a requirement is at most partly met, whatever its tests say. **Walkthrough** means a person also uses the screen and records what happened.

| Requirement | Checked by | Test cases | Finished in block |
|---|---|---|---|
| S1 | Test + walkthrough | TC109 | 12 |
| S2 | Test + walkthrough | TC166, TC177 | 12 |
| S3 | Test + walkthrough | TC178 | 12 |
| S4 | Test | TC103, TC150, TC156, TC157, TC192 | 6 |
| S5 | Test + walkthrough | TC110, TC142, TC151, TC152 | 12 |
| S6 | Test + walkthrough | TC107, TC109 | 12 |
| S7 | Test + walkthrough | TC179 | 12 |
| S8 | Test + walkthrough | TC180 | 12 |
| S9 | Test | TC104 | 6 |
| D1 | Test + walkthrough | TC146, TC161, TC167, TC169, TC170, TC191 | 12 |
| D2 | Test + walkthrough | TC181 | 12 |
| D3 | Test + walkthrough | TC128, TC129, TC168, TC171, TC176 | 12 |
| D4 | Test | TC127 | 9 |
| D5 | Test | TC182 | 8 |
| M1 | Test + walkthrough | TC183 | 13 |
| M2 | Test + walkthrough | TC162 | 13 |
| M3 | Test + walkthrough | TC120 | 13 |
| M4 | Test + walkthrough | TC120, TC121, TC122, TC123 | 13 |
| M5 | Test + walkthrough | TC133 | 13 |
| M6 | Test + walkthrough | TC184 | 13 |
| M7 | Test + walkthrough | TC185 | 13 |
| M8 | Test + walkthrough | TC138, TC165, TC195, TC197, TC202 | 13 |
| R1 | Test | TC101, TC102, TC108, TC157, TC160 | 5 |
| R2 | Test | TC130, TC161, TC163 | 3 |
| R3 | Test | TC134, TC166, TC172, TC174, TC175, TC206 | 3 |
| R4 | Test | TC111 | 4 |
| R5 | Test | TC112, TC113, TC143, TC144, TC153, TC154, TC155, TC158, TC160, TC162, TC167, TC191 | 9 |
| R6 | Test | TC112, TC115, TC116, TC200, TC201 | 9 |
| R7 | Test | TC117 | 9 |
| R8 | Test | TC118, TC119, TC194 | 9 |
| R9 | Test | TC131, TC132, TC149, TC203 | 10 |
| R10 | Test | TC105, TC106 | 11 |
| R11 | Test | TC124, TC140, TC164, TC194, TC195, TC196, TC198 | 8 |
| R12 | Test | TC186 | 8 |
| R13 | Test | TC131, TC136, TC137, TC159, TC173, TC175, TC177, TC190, TC192, TC193, TC204, TC205 | 10 |
| R14 | Test | TC139 | 6 |
| R15 | Test | TC126, TC141 | 4 |
| R16 | Test | TC187, TC199 | 9 |
| N1 | Test | TC115, TC125 | 9 |
| N2 | Test | TC133, TC200 | 9 |
| N3 | Test | TC188 | 13 |
| N4 | Test | TC105, TC145 | 4 |
| N5 | Test | TC111, TC114 | 4 |
| N6 | Test | TC128, TC129 | 3 |
| N7 | Test | TC147, TC148 | 4 |
| N8 | Test | TC135 | 5 |
| N9 | Test | TC189 | 11 |

---

## Test cases by block [gate]

The block where the test case must pass. If part of a test case is a screen ("the app says ..."), the rule behind it is due here and the screen is checked in the walkthrough. This replaces the cross-reference table that was in `12`.

| Block | Test cases |
|---|---|
| 1 | TC101, TC102, TC103, TC105, TC107, TC108, TC109, TC110, TC142, TC143, TC150, TC151, TC152, TC154, TC156 |
| 2 | TC136, TC137, TC141, TC157, TC158, TC159, TC160 |
| 3 | TC128, TC129, TC130, TC133, TC134, TC146, TC161, TC163, TC166, TC167, TC168, TC169, TC170, TC171, TC172, TC173, TC174, TC175, TC176, TC177, TC190, TC191, TC192, TC193, TC204, TC205, TC206 |
| 4 | TC106, TC111, TC113, TC114, TC124, TC126, TC144, TC145, TC147, TC148, TC153, TC155, TC162, TC194 |
| 5 | TC135 |
| 6 | TC104, TC139, TC178, TC180 |
| 7 | TC164, TC187 |
| 8 | TC138, TC140, TC165, TC182, TC186, TC195, TC196, TC197, TC198, TC202 |
| 9 | TC112, TC115, TC116, TC117, TC118, TC119, TC120, TC121, TC122, TC123, TC125, TC127, TC199, TC200, TC201 |
| 10 | TC131, TC132, TC149, TC203 |
| 11 | TC189 |
| 12 | TC179, TC181 |
| 13 | TC183, TC184, TC185, TC188 |

---

## Walkthroughs [gate]

One row per requirement marked "Test + walkthrough", when its block closes.

| Requirement | Date | Who | What was done and seen | Result |
|---|---|---|---|---|

---

## Block sign-off [gate]

**How it works.** When a block's work is merged, Chatty gives Samy 3 to 5 real situations in plain words, each with what ORBIT really did (from a run, not from the design). For each one Samy says right, wrong or not sure. For each requirement the block finishes, he also says whether it is still what he wants: keep, change or drop. "Wrong", "change" and "not sure" keep the block open until they are settled.

*Example.* "The 7:30 leaves KDOJ full. 5 students tap 'still waiting'. The 7:40 leaves with room. At 7:42 a sixth student taps. ORBIT recorded 6 left behind and sent no spare. Right?"

**Show it, where that helps.** A situation can be played on the 3D map with ORBIT's real answers on screen (`ORBIT_3D_MAP.md`, "ORBIT check"). The scene must come from a run. The "Spare bus" scenes are the plan, written by hand, so they are never evidence for a sign-off.

| Block | Closed | Signed by | Situations shown | Result |
|---|---|---|---|---|
| 0 | before this rule | - | - | setup only |
| 1 | before this rule | - | - | to be looked at with Block 3 |
| 2 | before this rule | - | - | to be looked at with Block 3 |

---

## Full-system validation — after Blocks 7, 9 and 13

The simulator plays the same day twice with exactly the same people: timetable only, and with ORBIT acting. The checks are in `02` "Validation checks" (people left behind, wait for the next seat, empty runs, spare trips, how often ORBIT was right, bunching, timetable kept).

- After Block 7 ORBIT can only observe, so this run checks the measuring and the simulator, and gives the "timetable only" numbers. The run with ORBIT acting needs Block 9.
- **After Block 9 there is a third run: the fair contest** (Samy, 24 Dec 2026; `01` "Rules for the watching stages", rule 6). The same bus and driver hours as fixed extra trips instead of a spare. The report names the best of the three, even when it isn't the spare.
- **Samy picks the pass marks before the run, not after seeing the numbers.** Until then they are open.
- One pass mark is already fixed by the design: no scheduled departure removed or made later (N1).
- It includes the bad days: no door counters, drivers who don't answer, no GPS, no app users.

**Limit to state honestly:** the simulator and Samy's sign-off show that ORBIT does what Samy, who knows the campus, expects. They don't show that real students and drivers would find it useful.

**Open, not decided (Chatty's suggestion):** once the app is rebuilt in Block 12, a few students who aren't on the project try it on their own phones.
