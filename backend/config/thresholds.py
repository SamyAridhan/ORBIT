"""Placeholder constants for the ORBIT MAS backend.

Every value here is a PLACEHOLDER (00_MASTER_CONTEXT.md "Placeholder values — not
finalized"): set at build time, tuned during development, never presented as
settled. Keep them here, not as magic numbers in the logic.
"""

from datetime import timedelta

#: How long an app signal counts before it is dropped as stale, if nothing
#: updates it. 01 Stop Agent "When a signal stops counting": 30 minutes is the
#: starting value. PLACEHOLDER.
SIGNAL_EXPIRY: timedelta = timedelta(minutes=30)

#: Strange-count rule, first layer (01 Stop Agent "Strange counts"): a count is
#: flagged when it is MORE THAN this many times `expected`... PLACEHOLDER.
STRANGE_COUNT_MULTIPLIER: int = 3

#: ...AND at least this many people. Without a floor the multiplier is noise at
#: small numbers ("expected 1, counted 4" is not strange). PLACEHOLDER.
STRANGE_COUNT_MINIMUM: int = 10

#: How old a GPS position may be and still count as live (Block 3 task 2; TC172). The GTFS
#: Realtime best practices use the same limit for vehicle positions
#: (https://gtfs.org/documentation/realtime/). Also how long a source may be silent before it
#: is "not heard from" (TC176). PLACEHOLDER.
POSITION_LIVE_FOR: timedelta = timedelta(seconds=90)

#: How many readings in a row a bus needs at a stop before the stop counts, and away from it
#: before the bus has left (Block 3 task 2; TC174). PLACEHOLDER.
STOP_READINGS: int = 2

#: How long a bus's place on its path is kept with no reading; after that ORBIT starts again,
#: as for a bus just heard from (Block 3 task 2). It must stay below the shortest drive between
#: two visits to one stop (2 min today: K9 to K10 and back to K9, at weekends), or a bus could
#: come back to a stop unnoticed; a test works that out from config/routes.json. Today it is the
#: same as POSITION_LIVE_FOR. PLACEHOLDER.
PLACE_KEPT_FOR: timedelta = timedelta(seconds=90)

#: How far from a stop's pin a bus may stand and still count as parked there, in stop radii (Block 3
#: task 3; TC205). For arrival times, and for whether ORBIT saw a bus come to KDOJ (task 5); never for
#: departures. With the circle alone (1), a bus parked 60 m from the pin seemed to have left whenever GPS
#: drifted. PLACEHOLDER.
PARKED_WITHIN: int = 2

#: How long a timetable time that has just passed still counts, as 0 minutes, when there is no live
#: position: ORBIT doesn't know that the bus left (Block 3 task 3). PLACEHOLDER.
DUE_KEPT_FOR: timedelta = timedelta(minutes=5)

#: How far a moving bus may be from a leg's own time at its place, early or late, and still be
#: taken to be on that leg (Block 3 task 3; the record's ``scheduled_departure``). Bus E's legs are an
#: hour apart, so half of that. PLACEHOLDER.
ON_LEG_WITHIN: timedelta = timedelta(minutes=30)

#: How long a door counter may be quiet before it is silent, if the bus has also reached another stop
#: (Block 3 task 4; TC163). While it is on, a counter sends something at least once a minute. PLACEHOLDER.
COUNTER_SILENT_FOR: timedelta = timedelta(minutes=3)

#: The lowest and the highest sum a working door counter can give (Block 3 task 4; TC163): people on
#: minus people off since KDOJ, and that many times the bus's capacity. In Chatty's runs, with 4% of
#: people missed and 1% counted twice, sums went from -4 to 49. PLACEHOLDER.
COUNTER_LOWEST_SUM: int = -5
COUNTER_MOST_CAPACITIES: int = 2

#: How long a tap of how full the bus is counts, a driver's or a rider's, if the bus doesn't turn
#: before that (Block 3 task 4; TC130). PLACEHOLDER.
TAP_KEPT_FOR: timedelta = timedelta(minutes=10)

#: The levels a tap can have, about empty, half and full, as shares of the bus's capacity (Block 3 task 4;
#: D1). PLACEHOLDER.
TAP_SHARES: dict[str, float] = {"empty": 0, "half": 0.5, "full": 1}

#: How much nearer to the next stop on its road than its own stop is, in metres, a bus must be to be on its way
#: there; half the way where that is shorter (Block 3 task 5). It has to be so for STOP_READINGS readings
#: in a row. PLACEHOLDER.
ON_ITS_WAY_M: float = 200

#: How early a bus may leave a trip's first stop and still be on that trip (Block 3 task 5). A bus that
#: leaves earlier than this is driving empty. PLACEHOLDER.
TRIP_EARLY: timedelta = timedelta(minutes=10)

#: Below the capacity by no more than this, a door counter says "full" (Samy, 25 Dec 2026): 42 of 45.
#: Counters miss a few people. Not the old 85% rule. PLACEHOLDER.
FULL_MARGIN: int = 3

#: ORBIT saw a bus drive past a stop when no two readings since the stop before were further apart than
#: DRIVE_PAST_READINGS, and the bus was at the stop for less than DRIVE_PAST_WITHIN (Block 3 task 5). With
#: readings further apart it can't tell at which of two stops people got on either. PLACEHOLDER.
DRIVE_PAST_READINGS: timedelta = timedelta(seconds=15)
DRIVE_PAST_WITHIN: timedelta = timedelta(seconds=25)

#: No bus drives faster than this, in metres a second (90 km/h). Two places on the path that are further apart
#: than that allows mean that ORBIT had the bus wrong, not that it passed the stops between (Block 3 task 5).
#: PLACEHOLDER.
TOP_SPEED: float = 25

#: A box around the campus, (lowest, highest) degrees. A stop outside it is a mistake in
#: config/stops.json (lat and lng swapped, say); a GPS position outside it is not used.
#: PLACEHOLDER.
CAMPUS_LAT: tuple[float, float] = (1.53, 1.58)
CAMPUS_LNG: tuple[float, float] = (103.61, 103.66)
