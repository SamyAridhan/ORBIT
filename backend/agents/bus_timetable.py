"""What the timetable adds to a bus's record and its arrival times: the wait of a parked bus, and
the estimate when there is no GPS. Block 3 Task 3; R3, R13, TC134, TC190, TC204 to TC206.

Design: docs_modules/01_AGENT_DESIGN.md "Where is the bus"; 02 "Arrival times"; tracker 3.20 and
3.27. Rules: Chatty's brief of 24 Dec 2026, with Samy's "turn yes".

**With a live position** the arrival time is the driving time, plus every wait on the way: a bus
that is at the start of one of its trips too early stands there until the trip's leave time. That
is so where it is parked now (TC190), and at a start it still has to pass (T02 or K10, before it
goes home). It never waits when it is late. For someone **at** such a start the wait counts as well:
the time is when the bus leaves, not when it pulls in (Samy, 24 Dec 2026), as it is once the bus is parked.

**With no live position** the arrival time is the timetable's own time at the stop, labelled
approximate, with the time it is due. The bus's place is worked out from the timetable too.

**An estimate can never look like a departure** (tracker 3.20). Departures come from GPS readings alone
(agents/bus_departures.py), and an estimate is not one. In the record, an estimated place has
``at_stop`` ``None``, always: :class:`BusState` refuses any other.

**An estimate never feeds the tracking** (TC206). Nothing here returns a :class:`Tracking` that
:func:`~agents.bus_tracking.refresh` did not make, and ``refresh`` writes every position field
from GPS alone.

A bus with no legs today on the path it is on (a spare, always) gets neither a wait nor an
estimate. The caller sets ``path_variant`` for the day (``Timetable.path_variant``).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from itertools import pairwise
from typing import NamedTuple

from agents.bus_agent import BusState, road_ahead
from agents.bus_tracking import Fix, Tracking, live_fix, refresh
from config.thresholds import DUE_KEPT_FOR, ON_LEG_WITHIN, PARKED_WITHIN
from contracts.departure import campus_time
from route_map.campus import Campus, Road
from route_map.stops import distance_m
from route_map.timetable import WEEK, Departure, Timetable

_MINUTE = timedelta(minutes=1)


@dataclass(frozen=True)
class Arrival:
    """When a bus reaches a stop. The caller adds any hold (Block 10).

    Attributes:
        minutes: from now; never negative.
        approximate: ``True`` when it is the timetable's time, because no source has a live position.
        due: the timetable's time at the stop, for "No live tracking. Due about 7:30 (timetable)."
            ``None`` with a live position.
    """

    minutes: float
    approximate: bool
    due: datetime | None


class Day(NamedTuple):
    """One bus's day, as :func:`day_of` gives it: its legs in time order, midnight, and ``now`` in minutes
    after it."""

    legs: list[Departure]
    midnight: datetime
    now: float

    def clock(self, minutes: float) -> datetime:
        return self.midnight + minutes * _MINUTE


def day_of(state: BusState, timetable: Timetable, now: datetime) -> Day:
    """The legs the bus has on the day of ``now``, on the path it is on."""
    now = campus_time(now)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    legs = [leg for leg in timetable.on(WEEK[now.weekday()])
            if (leg.bus_id, leg.path_variant) == (state.bus_id, state.path_variant)]
    return Day(legs, midnight, (now - midnight) / _MINUTE)


# --- Which trip a bus at a leg's start is there for ---

def trip_from(legs: list[Departure], start: int, at: float) -> Departure | None:
    """The leg a bus standing at position ``start`` at ``at`` (minutes after midnight) leaves on,
    or ``None`` when none is left today. TC190, TC204, R13.

    It is the first leg from there whose following leg hasn't started yet, not the next one to
    leave: at 8:02 a bus still there on its 8:00 trip is late, not 58 minutes early for the 9:00.
    A leg with no following leg is over at its own arrival time, and so is one whose following
    leg starts from the same place: at 15:50 E1 is at T02 for its 16:00, not for its 14:30, which
    was home at 14:52.

    **Accepted limit:** a bus more than about 30 minutes late at a leg's start (22 for a leg that is
    over at its own arrival time) is taken for the next trip, or for done with the last one: the
    timetable can't tell the two apart.
    """
    for leg, after in pairwise([*legs, None]):
        over = leg.arrives_at if after is None or after.start == leg.start else after.at
        if leg.start == start and at < over:
            return leg
    return None


# --- With a live position ---

def _parked(state: BusState, fix: Fix, legs: list[Departure], campus: Campus) -> bool:
    """Whether the bus is still parked at the start of one of its legs: its place is that start, and
    its latest position is within :data:`~config.thresholds.PARKED_WITHIN` times the stop's
    radius. TC205.

    ``at_stop`` is not enough: a bus parked 60 m from the stop's pin drifts in and out of the
    circle, and the arrival time would jump between 61 minutes and 1. Further away than this it has
    set off, early or not. For arrival times only: it says nothing about departures.
    """
    if state.path_index not in {leg.start for leg in legs}:
        return False
    stop = campus.stops[state.position]
    return distance_m(fix.lat, fix.lng, stop.lat, stop.lng) <= PARKED_WITHIN * stop.geofence_radius_m


def leg_passing(legs: list[Departure], place: int, at: float, road: Road) -> Departure | None:
    """The leg a bus at position ``place`` at ``at`` (minutes after midnight) is on: of the legs that pass
    there, the one due there closest to then, and ``None`` when that is more than
    :data:`~config.thresholds.ON_LEG_WITHIN` away (a bus driving empty to where its next leg starts).
    At K10, the end of one leg and the start of the next, it is on the next."""
    off_by = {leg: abs(leg.at + road.drive(leg.start, place) - at)
              for leg in legs if leg.start <= place <= leg.end}
    leg = max(off_by, key=lambda leg: (leg.start, -off_by[leg]), default=None)
    return leg if leg and off_by[leg] * _MINUTE <= ON_LEG_WITHIN else None


def _live_leg(state: BusState, fix: Fix, today: Day, road: Road, campus: Campus) -> Departure | None:
    """The leg a bus with a live position is waiting for, or the one it is on (:func:`leg_passing`)."""
    place = state.path_index
    if place is None:
        return None
    if _parked(state, fix, today.legs, campus):
        return trip_from(today.legs, place, today.now)
    return leg_passing(today.legs, place, today.now, road)


def _live_minutes(state: BusState, fix: Fix, today: Day, road: Road, campus: Campus, target: str,
                  direction: str | None) -> float | None:
    """The driving time to ``target`` plus the waits on the way, a wait at ``target`` itself included
    (the module's docstring)."""
    parked = _parked(state, fix, today.legs, campus)
    if parked:      # wherever in the bay it stands, the whole drive is still ahead
        state = replace(state, at_stop=True, segment_left=None)
    partial, first = road_ahead(state, road)
    onwards = road.eta(first, target, direction)
    if onwards is None:
        return None
    starts = sorted({leg.start for leg in today.legs if leg.start > state.path_index})
    drive_to = {start: partial + road.drive(first, start)
                for start in starts if road.drive(first, start) <= onwards}
    if parked and not _goes_on_empty(today, state.path_index, drive_to):
        drive_to = {state.path_index: 0, **drive_to}
    waited = 0.0
    for start, drive in drive_to.items():
        there = today.now + drive + waited
        leg = trip_from(today.legs, start, there)
        if leg is None:
            return None
        waited += max(0, leg.at - there)
    return partial + onwards + waited


def _goes_on_empty(today: Day, place: int, ahead: dict[int, float]) -> bool:
    """Whether a bus parked at ``place`` has a leg from further along the way to do first. At 15:10 E1
    is at KDOJ, and its next leg from there is the 16:30. Before that it drives to T02 for the
    16:00: it is at KTC A at 16:04, not after the 16:30."""
    here = trip_from(today.legs, place, today.now)
    before = today.legs[:today.legs.index(here)] if here else today.legs
    return any(leg.start in ahead and today.now < leg.at for leg in before)


# --- With no live position ---

def _along(road: Road, start: int, minutes: float) -> tuple[int, float]:
    """The place of a bus that left ``start`` that many minutes ago: the last position it passed, and
    the share of the way to the next that is still ahead."""
    while minutes >= road.minutes(start):
        minutes -= road.minutes(start)
        start += 1
    return start, 1 - minutes / road.minutes(start)


def _estimate(today: Day, road: Road) -> tuple[int, float | None, Departure] | None:
    """The bus's place by the timetable, the share of its segment still ahead (``None`` when it is
    waiting at a leg's start), and its leg. R3, TC134.

    Until its last leg to start has arrived, the bus is on it. After that, it is known only when
    the next leg starts right there, or at the very next position (T08 round to T02): it drives
    there and waits. ``None``, no place, before the first leg, after the last, and when the next
    leg starts somewhere else: nobody knows when it drives over.
    """
    started = [leg for leg in today.legs if leg.at <= today.now]
    if not started:
        return None
    leg, driven = started[-1], today.now - started[-1].arrives_at
    if driven < 0:
        return *_along(road, leg.start, today.now - leg.at), leg
    here, after = road.place(leg.end), next(iter(today.legs[len(started):]), None)
    if after is None or after.start not in (here, here + 1):
        return None
    if driven < road.drive(here, after.start):
        return *_along(road, here, driven), leg
    return after.start, None, after


def _due(today: Day, road: Road, target: str, direction: str | None) -> float | None:
    """The first time today that one of the bus's legs is due at ``target`` (minutes after midnight),
    at a visit inside the direction's stretch. A time that passed no more than
    :data:`~config.thresholds.DUE_KEPT_FOR` ago still counts: ORBIT doesn't know that the bus left.

    The direction is matched by the visit's position, not by the leg's own direction: people going
    home get on at T06 and T08 while the bus is on its outbound leg (TC192)."""
    drives = [(leg, road.eta(leg.start, target, direction)) for leg in today.legs]
    due = [leg.at + drive for leg, drive in drives
           if drive is not None and drive <= leg.arrives_at - leg.at]
    return min((at for at in due if (today.now - at) * _MINUTE <= DUE_KEPT_FOR), default=None)


# --- The two ways in ---

def refresh_with_timetable(state: BusState, tracking: Tracking, timetable: Timetable, now: datetime,
                           campus: Campus) -> tuple[BusState, Tracking]:
    """:func:`~agents.bus_tracking.refresh`, and then what the timetable adds to the record.

    ``scheduled_departure`` is the leave time of the leg the bus is waiting for or on; ``None`` when
    there is none. With no live position from any source, the record gets the estimated place,
    if there is one, with ``position_source`` ``timetable`` (R3, TC134). ``last_heard_at`` and
    ``status`` never change here: an estimate is not hearing from the bus.
    """
    state, tracking = refresh(state, tracking, now, campus)
    today, road = day_of(state, timetable, now), campus.road(state.corridor_id, state.path_variant)
    fix = live_fix(tracking.fixes, now)
    fields: dict = {}
    if fix is not None:
        leg = _live_leg(state, fix, today, road, campus)
    elif (found := _estimate(today, road)) is not None:
        index, segment_left, leg = found
        fields = {"position": road.path[index], "position_source": "timetable",
                  "next_stop": road.next_call(index), "direction": road.direction(index),
                  "path_index": index, "segment_left": segment_left}
    else:
        leg = None
    return replace(state, scheduled_departure=leg and today.clock(leg.at), **fields), tracking


def arrival(state: BusState, tracking: Tracking, timetable: Timetable, now: datetime, campus: Campus,
            target: str, direction: str | None = None) -> Arrival | None:
    """When the bus reaches ``target``, for someone going ``direction``. R3, R13, TC134, TC190,
    TC204, TC205.

    With a live position: the driving time (:func:`~agents.bus_agent.arrival_minutes`) and the waits.
    With none: the timetable's time, approximate, which exists even when the bus has no place.

    ``None`` when the bus does not come there (again), when it has no trip left, and when it is
    heard but its direction isn't known: no estimate stands in for that (TC175).
    """
    state, tracking = refresh(state, tracking, now, campus)
    today, road = day_of(state, timetable, now), campus.road(state.corridor_id, state.path_variant)
    fix = live_fix(tracking.fixes, now)
    if fix is None:
        due = _due(today, road, target, direction)
        return None if due is None else Arrival(max(0.0, due - today.now), True, today.clock(due))
    if state.path_index is None:
        return None
    minutes = _live_minutes(state, fix, today, road, campus, target, direction)
    return None if minutes is None else Arrival(minutes, False, None)
