# Module 17: checks for the 3D map
> 24 Dec 2026. Samy asked for proper QA, verification and requirement validation for the whole map. The map is outside the gate (`15`) and outside `16`'s tables: it is not product code. IDs are MAP1 to MAP19 so they can't be mixed up with ORBIT's own.
> Run everything: `python qa.py` in the map's folder (about 5 minutes; needs Node, Chrome and Playwright). It writes `QA_RESULT.md`.

## Result, 24 Dec 2026, 13:41 (after the real bus stops): 38 of 38 checks pass

| ID | What the map must do | How it is checked | Seen |
|---|---|---|---|
| MAP1 | Be UTM, at true size | KDOJ to T02 in a straight line; the landmarks are there | 3,944 m, real 3,944 m |
| MAP2 | Have the real slopes | Height at the 24 stops against the satellite; no ground through a road | Half within 1 m, worst 6.2 m; under 0.05% of road points |
| MAP3 | Have Bus E's stops where Samy pinned them | 12 pins | Furthest 14 m |
| MAP4 | Stop buses with the doors at the shelter | 165 moments when a bus is at a stop | All near, all on the left |
| MAP5 | Follow UTM's timetable, never over 45 on a bus | A whole Monday, Friday and weekend day; buses never jump, flip on the spot or drive through each other | 90, 80 and 24 trips, all within 12 seconds of the timetable; no jumps |
| MAP6 | Never make a student vanish or appear in front of you, and never have one run after a bus that left | 7.5 minutes at each of 4 stops; full buses at KDOJ and KDSE, at normal speed and 5 times | 0, 0 and 0 |
| MAP7 | Have traffic that behaves | 80, 140, 260, 400 vehicles for 20 minutes | Nobody stuck up to 260; long queues and some overlap at 400 |
| MAP8 | Walk like a first-person game | Look, walk, run, jump, menu, get on and off a bus, no right-click menu; the view stays still when the mouse does, also in a page that refuses to hold the mouse, like Claude's | Pass, in Chrome |
| MAP9 | Have normal students, and funny ones when switched on | Everyone around KDSE looked at, with "Funny students" off and on | Off: 269 people, none odd. On: 7 guests, 21 kinds of costume or item |
| MAP10 | Be drivable by code | Send, refuse, close a road, record, replay | 0.0 m off; 7 of 7 bad messages refused |
| MAP11 | Play ORBIT's real answers | All 6 scenes, labelled as a test | Pass |
| MAP12 | Show the spare-bus plan as `01` says it | 68 checks of the rules below, at every half second of every scene; all scenes and both endings played in the browser | Pass |
| MAP13 | Never mislead | The label on every mode; the map credit; no arrival-compression words | Pass |
| MAP14 | Work on a phone and a small laptop | Nothing cut off or covered; one panel opened after another, never one on top of another | Pass |
| MAP15 | Be silent until asked | Sound off at the start | Pass |
| MAP17 | Work in rain, at night, in every quality | Draws in all of them; roads close and open | Pass |
| MAP18 | Keep running | 15 minutes at 60 times speed; page errors during all of this | Nothing piles up, no errors |
| MAP19 | Work without the internet, and hold no private data | Outside requests | Only the font, and it has a stand-in |

(MAP16, speed, is measured by hand: `ORBIT_3D_MAP.md`.)

**The rules MAP12 checks:** a bus leaves at 7:30 and at 7:40 in every scene; no scheduled bus leaves late; the spare's driver says yes before the next bus is told anything; nobody is told before the manager's yes; drivers are asked only while standing; the spare gets one job; people get on only at the shelter; nobody disappears; buses pull away, brake and turn like buses; each caption stays long enough to read; the bus park is about 8 minutes from KDOJ.

**Can these checks fail?** Broken on purpose, in a copy: the next bus told too early, a scheduled bus made 2 minutes late, 52 on a bus, the manager skipped, bumpy ground, students deleted when they finish. All six turned red. In the afternoon three more: a view that drifts, buses that drive too hard, students slower than the bus's clock. All three turned red. (The last check passed at first because it watched a bus that waits minutes after loading; it now watches full buses at KDSE, which leave at once.)

## What it found while being built
- Two scenes let students board before they had arrived.
- The old hills were up to 18 m wrong.
- The open drains cost a third of all drawing. Now almost nothing.
- The new button sat on the small map on a laptop screen.

**Found by using it with mouse and keyboard (Samy asked for this, 24 Dec):**
- Walk mode drifted: Claude's page refuses to hold the mouse, and the map then kept turning at the edge of the window.
- Students at 5 times speed walked slower than the clock, so the bus left without them.
- The spare-bus scenes ran up to 22 times faster and ignored bends.
- Buses at KDOJ waited in the middle of the road past the stop and flipped round on the spot.
- Cards opened on top of panels; trees hid the bus you follow; the KDOJ view showed the back of the shelter.
- On Friday noon one bus jumped 550 m (the timetable has no trip home there; it now drives back empty).

**Found by standing where Samy's screenshots were taken and looking the same way (24 Dec, `tmp/cmp.py`):**
- CP was a small hut; it is two long brown pavilions with a red lay-by.
- Most shelters had the wrong look; N24, T02, KTC, KTF, T06, K9 and K10 each have their own.
- KTF 2 stood at a middle point where there is no shelter, and K10 on the wrong side of the road.
- Yellow boxes and black-and-white kerbs were drawn at stops that have neither.
- **Still wrong, said by Samy 24 Dec: the main gate.**

## Not checked
- **Firefox and Edge** by machine (Samy used Firefox at work and it ran, before the afternoon's changes).
- Speed at full screen, and on any computer but Samy's.
- Walk mode inside Claude's own page: a machine can't click there. It was tested in a copy that refuses the mouse in the same way.
- Whether it *looks* like UTM. Only someone who knows UTM can say.

## Samy's walkthrough (validation)
Say right, wrong or not sure for each. Chatty writes the row after his answer.

| # | Do this | Question | Samy |
|---|---|---|---|
| 1 | Walk mode at KDSE boys' stop, look up the hill | Is the slope like the real one? | |
| 2 | Walk from KDOJ to KLG | Are the ground and drains like UTM? | |
| 3 | Walk mode, mouse and W A S D | Does it feel like a game? | |
| 4 | Stand 2 minutes at KDSE | Does nobody vanish or chase a bus? | |
| 5 | Spare bus, all 4 scenes | Is this the plan you want? (Also Block 4's gate) | 24 Dec, before the rework: "makes sense on paper, logic is right", but the spare must start where buses really park, and it must be cleaner for a demo. Reworked the same day; not yet watched again, and not counted as Block 4's go-ahead |

| Closed | Signed by | Result |
|---|---|---|
| | | |
