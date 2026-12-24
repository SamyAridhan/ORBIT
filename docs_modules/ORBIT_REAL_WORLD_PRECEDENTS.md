# ORBIT — Real-World Precedents (evidence that systems like this exist)
> Collected 11 Nov 2026 by web search, after Samy asked "is there a real transport system that works this way?"
> Purpose: concrete backing for the locked design in `ORBIT_DESIGN_REVIEW_OPEN_DECISIONS.md` — the spare bus,
> the driver screen, holding, how ORBIT knows a bus is full, and the planning reports.
> Sources were read as search summaries, not full papers — check each source before citing it in the PSM2 report,
> and add the ones used to `06_RESEARCH_FINDINGS.md` in proper citation format.

## 1. Standby / spare buses waiting at busy points, sent when a route overcrowds (design 3.1)
This is ordinary practice, not a new idea.
- **Winnipeg Transit (Canada):** standby buses are positioned at various points in the city and called on when drivers report overcrowded buses or routes; the director cites daily variation in demand as the reason. https://amp.cbc.ca/news/canada/manitoba/winnipeg-transit-adds-extra-buses-to-meet-demand-on-busy-routes-1.3355378
- **Pittsburgh (Port Authority of Allegheny County, USA):** buses placed on standby along high-priority routes, put into service immediately when a driver reports high ridership and overcrowding (COVID-19 period). https://transitcenter.org/responding-to-covid-19-with-agile-service-changes/
- **Miami-Dade Metro Express (USA, Dec 2025):** five standby buses in the morning and afternoon peaks to help with delays or overcrowding. https://www.miamitodaynews.com/?p=85600
- **Toronto (TTC):** "run as directed" buses kept on standby for overcrowded routes and emergencies (blog analysis; notes their actual use is hard to measure). https://stevemunro.ca/2021/08/16
- **TransitCenter overview:** agencies hold some buses on standby so they can be inserted into gaps in service on frequent routes. https://transitcenter.org/rising-to-the-challenge-of-providing-reliable-service-on-frequent-transit-routes/

## 2. Where the spares wait is usually decided by gut feeling — the gap ORBIT fills (design 3.1, 3.10)
- **Nashville study (arXiv 2403.04072, with the Nashville transit agency):** many agencies station substitute vehicles around their service area and dispatch them to routes with overcrowding or disruption. The partner agency had **no formal policy** for where to station them; it placed them near the central terminal and on high-frequency lines with consistent overcrowding, relying on historical ridership and staff experience. The paper proposes choosing the locations from data. https://arxiv.org/html/2403.04072v1
- **Related (arXiv 2403.03339):** reserve vehicles are dispatched in an ad-hoc way that relies on human experience and intuition. https://arxiv.org/abs/2403.03339v1
- **Research on a shared pool:** "Multiline Bunching Control via Vehicle Substitution" (Transportation Research Part B, 2019) models a standby fleet **shared across several lines and pre-positioned at a few parking locations**; notes pre-positioning shortens the time to respond. https://trid.trb.org/View/1572815 and https://par.nsf.gov/servlets/purl/10111707
- The same line of work mentions Champaign-Urbana MTD (a university town) using bus substitution with standby buses. https://par.nsf.gov/servlets/purl/10079018

**How to use this:** ORBIT's spare pool is standard practice; ORBIT's contribution is deciding *where the spare waits and when it goes* from demand data instead of intuition, and logging every use so the timetable improves.

## 3. Driver tablets and holding for spacing, on a campus bus route (design 3.1 driver side, 3.4)
- **Georgia Tech (USA, 2012):** students, with the campus transport department, built a tablet system on the main campus trolley route (more than 5,000 passengers a day). A server tracks each bus by GPS and tells the driver how long to wait and when to go, to keep buses evenly spaced. Holding happens at a few control points — the ends of the route or special locations such as transfer points. The live trial got positive results and favourable reviews from riders and drivers. Based on Bartholdi & Eisenstein, "A self-coördinating bus route to resist bus bunching", Transportation Research Part B (2012). https://hg.gatech.edu/node/124631 , https://www2.isye.gatech.edu/~jjb/buses/buses.html , https://www.gtalumnimag.com/2012/08/buses-in-a-bunch-no-more
- **Washington DC Metro (WMATA), 2026 Bus Action Plan:** piloting a shift from managing schedules to managing the spacing between buses; early results show less bunching, though it needed extra staff. https://www.wmata.com/content/dam/wmata-com/board-affairs/meeting-materials/2026/2026-06-26-meeting-materials/3A%20Metro%20Bus%20Action%20Plan.pdf

**How to use this:** precedent for the driver-mode screen and for holding, on a university campus, built by students.

## 4. How a system knows a bus is full, and showing it to passengers (design 3.2)
Three sources are used in practice — the same three ORBIT uses, best first.
- **Door counters (APC) feeding rider apps:** AC Transit (California) has counter sensors on each door of its Tempo buses; the onboard count is sent to its website and to apps such as Transit, Google and Moovit. About 80% of its fleet has counters. https://www.masstransitmag.com/technology/miscellaneous/press-release/21161493/ac-transit-ac-transit-now-offering-real-time-onboard-crowding-information , https://www.metro-magazine.com/news/ac-transit-introduces-real-time-info-to-help-bus-capacity , https://actransit.org/rider-capacity
- **Drivers reporting:** in Winnipeg and Pittsburgh (section 1), a driver reporting a crowded bus is what brings in the standby bus.
- **Riders reporting in the app:** the Transit app lets riders in 35 cities report how crowded their bus is with a one-tap survey; where buses have no counters, waiting riders see reports made in the last 10 minutes by riders already on board. https://masstransitmag.com/home/press-release/21160934/transit-app-public-transit-riders-help-one-another-avoid-crowds-with-the-transit-app
- **Rider reports checked against counters:** Big Blue Bus (Santa Monica) and RTC Southern Nevada compare rider reports with door-counter data. https://www.bigbluebus.com/Newsroom/Press/Big-Blue-Bus-Pilots-Predictive-Crowding-Levels-for-All-Lines-in-Transit-App.aspx?type=Press , https://www.metro-magazine.com/news/rtc-partners-with-transit-app-for-real-time-crowding-data
- **NJ Transit "How Full is My Ride":** colour-coded fullness in the app; where staff don't have devices, riders supply it. https://www.njtransit.com/news-events/how-full-my-ride
- **Singapore:** bus apps built on the Land Transport Authority's official data show crowd levels for arriving buses (seats available / standing). https://sg.trip.com/guide/phone/sg-busleh-app.html
- **Caution from the industry:** live counter data should be checked for accuracy before being shown to riders. https://www.masstransitmag.com/technology/passenger-info/article/21154973/occupancy-data-a-real-crowd-pleaser

**How to use this:** precedent for ORBIT's "will I fit?" display, for the door counter → driver tap → rider tap order, and for using rider reports where there are no counters.

## 5. Using passenger data to plan the timetable (design 3.10, planning reports)
- **Singapore LTA:** analysing anonymised fare-card data to find commuter hotspots and manage bus fleets; reports a 92% reduction in the number of bus services with crowding issues. https://smartnation.gov.sg/initiatives/open-data-analytics
- **Door counters are the normal tool for service planning:** e.g. Los Angeles Metro feeding counter data into scheduling (https://libraryarchives.metro.net/dpgtl/employeenews/mymetro/20070411-automatic-passenger-counting-system-aids-scheduling.pdf); TransitCenter notes agencies typically measure ridership with counters and fareboxes (https://transitcenter.org/responding-to-covid-19-with-agile-service-changes/).

**How to use this:** precedent for the planning reports (value layer 1) and for the door-counter assumption.

## What is NOT shown by these sources
- No single system was found that combines all of these with student demand signals from an app. That combination is ORBIT's own design, so its benefit still has to be shown by ORBIT's simulation and, in real use, by the shadow-mode phase.

## 6. Knowing that people were left behind — and asking again after the bus has gone (added 13 Nov 2026)
Collected for Samy's questions about the "still waiting" tap (a student whose bus left full, who answers late) and about how far a driver's "left people behind" tap can be trusted (his worry: optional, easy to forget, and a driver can't always tell at a glance).
- **Drivers log it with a button — Winnipeg Transit:** a "pass-up" is recorded by the bus's on-board computer whenever the operator pushes a button, when a bus is too full to let more passengers board. Published daily as open data (by month since 2011, by route, on a map). Pass-ups peak in September, when students start classes. https://info.winnipegtransit.com/en/open-data/pass-ups/
- **The data is used to decide where to add service — TransLink (Vancouver):** a pass-up is "whenever customers waiting at bus stops cannot board because the bus is too full". By targeting service at the most crowded routes, the share of bus trips with overcrowding fell from 11.2% (2024) to 5.5% (2025); on Route 321 the share of trips with pass-ups fell from 33% to 15%. Service is adjusted every three months. https://buzzer.translink.ca/2026/06/service-increases-led-to-fewer-pass-ups-last-year/
- **An app asks the rider after the departure has passed — Transit app, "Rate-My-Ride":** the app knows when a rider is waiting at a stop. If the data shows the departure has already passed, the rider is asked what happened when they missed the vehicle. On board, riders are asked how crowded it is. No personal or specific location information is in the data given to agencies. Baltimore's MDOT MTA used the crowding answers to calibrate its own crowding categories. https://resources.transitapp.com/article/441-rate-my-ride-instant-surveys-with-go
- **A later tap updates an existing report instead of making a new one — Waze:** how long a report stays on the map depends on how other drivers react; "Not there" shortens it, a positive reaction keeps it relevant. (General description from a guide site, not Waze's own documentation.) https://www.itechguides.com/how-wazes-community-reports-and-police-alerts-work/

- **Warning — a driver button that depends on memory gets under-used — Calgary Transit:** the official left-behind data "comes from bus drivers who record each bus overload in real time". The drivers' union president said "the vast, vast majority of operators don't push that button at some point" (his view from conversations over the years, not from data). Calgary Transit itself says it does not track which routes have the most overloads, wants to strengthen its data collection, and asks customers to report overloads too. https://amp.cbc.ca/news/canada/calgary/calgary-full-buses-leaving-riders-behind-1.7408981
- **Warning — without any automatic record, pass-ups are only known from complaints — San Francisco Muni:** operators of a full vehicle "call in to report the full vehicle and the need to skip stops"; pass-ups are otherwise followed up through rider complaints to 311 (time, location, line, vehicle number). https://www.sfmta.com/blog/why-muni-sometimes-doesnt-stop
- **Caution on door counters too:** a Pittsburgh study found about 43–44% of door-counter data blocks had non-zero errors (mean error near zero, high variance) and concluded the counts need better reliability before real-time use. So no single source should be trusted alone. https://ar5iv.arxiv.org/html/2112.06050

**How to use this:** precedent for the driver's "left people behind" tap (Winnipeg), for using left-behind data to plan service (TransLink), and for the "did you get on?" question asked after the bus has gone (Transit app).
**Not shown by these sources:** the exact rule "one phone counts once, and a later 'still waiting' tap is always accepted for that same person". No source states how these apps de-duplicate. That rule is ORBIT's own design.

## 7. Is a waiting spare realistic for UTM, and where should it wait? (added 24 Dec 2026)
> Samy asked: "this would be a new mechanism that the fleet must adopt, so we have to think realistically and if it really viable". Chatty's findings and recommendation. **Not decided.**

**What others show**
- **NUS (closest match):** extra buses are added mid-route from live occupancy data. Its standby pool is of **drivers, to cover a driver shortage, not spare buses for full stops** (section 9). https://nus.edu.sg/inside-nus/stories/on-the-go--campus-wide-mobility-satisfaction-climbs-amid-industry-wide-challenges
- **University of Maryland:** two extra buses for students left behind at two housing stops, about 10 at a time. https://dbknews.com/0999/12/31/arc-rbccp2l4knfcpi6zrf5kydbcs4
- **Winnipeg:** standby buses wait at set places and go when a driver calls in. No app needed. (Section 1)
- **Warning, Toronto:** the use of standby buses is not reported; an outside analyst found some standing still for long periods. ORBIT's log of every use answers this. https://stevemunro.ca/2021/08/16
- **Warning, Malaysia:** a shortage of bus drivers is reported. The hard part of a spare is the driver, not the bus. https://thesun.my/news/malaysia-news/express-bus-drivers-struggle-with-low-pay-poor-welfare-lp13858829/

- **How big the shortage is:** about 5,000 bus and lorry drivers, says the Pan Malaysia Bus Operators Association's president (Jan 2025). https://thesun.my/news/malaysia-news/bus-and-lorry-companies-facing-shortage-of-drivers-jb13474863/
- **Is there a problem at UTM? Only old evidence was found (24 Dec 2026, search extracts).** A study of UTM's Kolej 15 and 16, with data from 2009 (88 students answered; its own respondent numbers don't fully agree): 51% waited half an hour to an hour, 47% one to two hours; unhappiest about weekends and holidays. https://maxwellsci.com/print/rjaset/v4-3391-3398.pdf . **Points the other way:** a UTM student group's online survey (date and numbers not known, the file could not be opened, only its abstract was seen) concludes that students are generally satisfied with the campus bus. https://eportfolio.utm.my/artefact/file/download.php?file=381039&view=81221 . Searched in English and Malay; Facebook, Telegram and UTM's own records can't be searched from here. Nothing found that counts people left behind on today's timetable. At Universiti Malaya, 60% of those asked found the campus bus crowded. https://knova.um.edu.my/cgi/viewcontent.cgi?article=1451&context=student_works_2020s . (Most search results for "UTM bus" are Toronto Mississauga, another university.)

**Driving time from each waiting place** (map roads, 28 km/h, no heavy traffic; estimates)

| Waits at | KDOJ | KDSE (towards the Cluster) | T02 | KP, start of Bus B | KTR, start of Bus F |
|---|---|---|---|---|---|
| KDOJ | 0 | 3 | 14 | 11 to 12 | 5 |
| Bus park by the stadium | 8 | 6 | 7 | 4 | 3 |
| Cluster T02 | 15 | 13 | 0 | 4 to 5 | 10 |

Add 1 to 3 minutes for the manager's and the driver's answers.

**What follows**
- With a bus every 10 minutes, a spare from the bus park saves Bus E's students almost nothing. From KDOJ it saves 5 to 8 minutes.
- A spare at KDOJ is of little use to Bus B. The bus park is the better place for Bus B and Bus F. "Shared pool" with one spare therefore means choosing whom it serves in the rush.
- One extra trip takes the spare away for about 45 minutes (28 min out, then back empty). One spare answers about one overflow in a morning rush.
- The timetable has 20-minute holes from KDOJ after 7:40 and after 8:40, where E6 used to run. A crowd left there every day needs a timetable trip, not a spare.

**Chatty's recommendation:** morning rush at KDOJ, evening rush at Cluster T02, otherwise the bus park. This is what `config/fleet.json` already has as placeholders. A second spare, if there ever is one, waits at the bus park for Bus B and F. The observation months decide whether it is right.

## 8. Which existing spare-bus system should ORBIT copy? (added 24 Dec 2026)
> Samy asked whether there is really no existing, reliable system with a spare bus to take from. There is. Read as page extracts; re-open before citing.

| System | What it does | What came out | What ORBIT takes |
|---|---|---|---|
| **Winnipeg Transit** (city, 2015 to now) | Drivers call in a full bus; standby buses waiting around the city are sent | Early Dec 2026: seven standby buses on busy school routes avoided a jump in people left behind, and they become permanent trips from mid-December. Its fleet is at its limit in the rush. https://www.cbc.ca/news/canada/manitoba/winnipeg-transit-youth-passes-surge-in-ridership-9.7445775 (seen as a search extract only) | The whole loop: standby first, then a permanent trip where it repeats (rule 4 in `01`) |
| **Champaign-Urbana MTD** (University of Illinois campus) | Extra buses in the morning class rush, and a back-up bus called when students are left behind | Its own manager's problem: they don't know where the extra bus will be needed, so a surprise takes longer. No numbers. Article from 2009. https://dailyillini.com/news-stories/2009/02/10/busy-bus-routes-leave-students-in-cold/ . Drivers short in 2022 and 2023 | Closest to UTM. The problem it names is the one ORBIT is for |
| **NUS** (campus) | Buses added mid-route from live occupancy; a trained standby pool of drivers | 91.6% satisfied (Apr 2025), up from 86 to 87%, but nothing says how much of that is the extra buses | Live occupancy as the trigger; train standby drivers. Details: section 9 |
| **Nashville WeGo** (city) | About 5 reserve buses, sent by staff experience. The study's plain rule: send one at once when those left behind reach 5% of the bus's capacity | The study's smarter method beat that plain rule by about 2% (about 10 passengers a day), in simulation only. https://arxiv.org/html/2403.03339v1 | ORBIT's rule is almost this plain rule, and going smarter gains little, so no AI is needed |

- **5% of 45 is 2.25, so 3 people.** Chatty's suggestion, not decided: start "the smallest crowd worth an extra trip" at 3, not 1.
- **Ottawa (warning):** more standby buses at key places need more buses, more drivers and a budget. https://pub-ottawa.escribemeetings.com/filestream.ashx?DocumentId=256927
- **Honest limit:** the practice is real and old, but no agency found has published a clean before-and-after measurement of it. Winnipeg's is the nearest.

## 9. NUS in detail: how it counts, runs and adds buses (added 24 Dec 2026, asked by Samy)
> Read as page extracts; re-open before citing.

- **Who runs it:** NUS's Campus Services sets the service; ComfortDelGro Bus owns and maintains the buses and manages the drivers. Contract from 2022: several years, over S$30 million. https://landtransportguru.net/nus-internal-shuttle-bus/ , https://www.comfortdelgro.com/wp-content/uploads/2023/05/CDG-AR-2021_6-Apr.pdf
- **Counting:** the Zhongtong electric buses bought for NUS and NTU carry the iris IRMA MATRIX sensor above the doors: infrared light, 500 distance points, a 3D shape of each person, and the direction (on or off). The maker claims about 95% in normal conditions; no independent check was looked for. https://landtransportguru.net/zhongtong-lck6126evg-comfortdelgro , https://www.masstransitmag.com/home/press-release/10821265/iris-gmbh-irma-matrix-the-new-dimension-for-most-accurate-apc . It can't see who is still at the stop.
- **Boarding:** front door in, back door out, so the driver can manage how full it gets. https://uci.nus.edu.sg/resources/faqs/campus-services-transport/
- **On the bus:** a driver touchscreen with GPS and fleet management; forward camera, 360-degree view, anti-fatigue system. Capacity 85 to 89 (22 to 29 seated).
- **What students see:** next three arrivals, crowd level as a colour, live positions (uNivUS app). What each colour means is not published.
- **Extra buses:** "mid-route bus insertions" based on live occupancy. **Not published:** who decides, how many, from where, how fast, how often.
- **Standby drivers:** a pool trained on the campus, "ready to step in when needed", set up because of the driver shortage.
- **Predictable peaks go in the timetable:** since 5 Jan 2026, R1 and R2 add trips in the last 20 minutes of each hour, when students change classes; a separate exam-week schedule. The network was designed by simulation from timetables, trips and door counts.
- **Bunching still happens** at peak, by their own FAQ.
- **The 91.6%:** NUSSU's Exam Welfare Pack survey, April 2025 (86 to 87% in earlier years). The question and the number asked are not given. Between those surveys NUS also gave students priority on the buses over tourists, from January 2025, after complaints in 2024, and brought in the exam timetable. So it can't be credited to the extra buses. A NUS survey in November 2025 found nine in ten satisfied. https://sg.news.yahoo.com/tourist-crowds-stabilise-nus-ntu-070000795.html

**For ORBIT**
- It backs the door counter as a requirement, the driver's screen, "repeats go to the timetable", and simulating before changing the timetable.
- **Written into `01` on 24 Dec (tracker 3.30):** an extra bus can join the route at the stop where people were left, not only at its start. ORBIT's earlier rule sent the spare to the route's start. *Example:* the 7:30 fills at KDOJ and leaves people at KDSE; from the bus park KDSE is 6 minutes away, but by way of KDOJ it is about 11 (8 + 3). It stays on the route's normal road, so it is not a reroute.

## 10. ComfortDelGro and Singapore's public buses: the best-measured example (added 24 Dec 2026)
> ComfortDelGro owns 75% of SBS Transit, Singapore's largest public bus operator, and runs the NUS and NTU campus buses. Read as page extracts; re-open before citing.

- **The scheme (2014 on, modelled on London):** operators are paid or fined on **excess wait time**. To improve it they got more controllers, let buses wait a minute or two at a stop, and used **standby buses that can join mid-route**.
- **Results as reported:** Jun to Nov 2014, 20 of 22 services improved; Dec 2014 to May 2015, 17 of 22; May to Nov 2015, 27 of 34. https://landtransportguru.net/bus-service-reliability-framework/ . The whole package improved; nothing separates the standby buses from the rest. Some commuters said they noticed little difference. https://ifonlysingaporeans.blogspot.com/2014/01/2-year-trial-to-improve-bus-service.html
- **The driver's screen (CFMS):** a coloured bar for early, on time or late; at a stop, the minutes to the bus behind and how full it is; messages with thumbs up or thumbs down; an unanswered message times out and the control centre is told. https://landtransportguru.net/trapeze-common-fleet-management-system/ . Very close to ORBIT's "OK, going" / "Can't" / no answer.
- **What drivers complained about:** stress from timing checks, held buses blocking the bay, the control centre's system and the screen on the bus not agreeing, short rests. https://www.labourbeat.org/opinions/melvin-yong-our-bus-captains-striving-to-meet-higher-standards/ . ORBIT already avoids most of it: one instruction at a time, no message in a break, no scoring of drivers.
- **NTU campus (from Sept 2022):** about 20 buses, 4 routes, a command centre on campus, a passenger counter and GPS on each bus; occupancy also goes to the app. https://www.comfortdelgro.com/wp-content/uploads/2022/02/Media-Release-CDG-Wins-Second-Multi-Million-Dollar-eBus-Tender-Solidifies-Ldrship-Position_.pdf

## See also (added 13 Nov 2026)
- How students come to use a transit app (Grab, Uber, OneBusAway, NUS, Rutgers): evidence in `06_RESEARCH_FINDINGS.md` Part 12; the plan built on it in `08_STUDENT_APP_DESIGN.md`.
- NUS keeps a standby pool of bus captains for its campus shuttle — a campus example alongside section 1. https://nus.edu.sg/inside-nus/stories/on-the-go--campus-wide-mobility-satisfaction-climbs-amid-industry-wide-challenges
