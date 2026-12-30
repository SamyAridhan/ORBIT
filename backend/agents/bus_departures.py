"""When a bus has left a stop, on which trip, and whether it was full: the Bus Agent's DepartureFacts. Block 3
Task 5; R2, R3, R5, R13, TC166, TC191.

Design: docs_modules/01_AGENT_DESIGN.md "Departure facts"; tracker 3.19, 3.20, 3.23. Rules: Chatty's brief of
25 Dec 2026 ("the bus left").

**A false "the bus left" removes students who are still standing there** from the Stop Agent's count. So where
ORBIT isn't sure, this reports nothing, or says "don't know" (``None``).

**When a bus has left** (:func:`_look`, :func:`_moved`). A reading outside the stop's circle says nothing: a bus parked 60 m from
the pin has many. It has left when one of these is true:

- it is clearly on its way: :data:`~config.thresholds.STOP_READINGS` readings in a row are nearer to the next stop
  on its road than its own stop is, by :data:`~config.thresholds.ON_ITS_WAY_M`, or half the way if that is shorter;
- the tracker has it at another stop. The stops between the two were passed, and each gets its own
  departure: with the time it was really seen there if it was, else one worked out from the travel times.

``departed_at`` is the last reading at the stop, not the moment ORBIT became sure: whoever came after it stays in
the count. With no live position there are no readings, so there is no departure (TC166), and after a gap longer
than :data:`~config.thresholds.PLACE_KEPT_FOR` ORBIT starts again. A timetable estimate is never a reading.

**Which trip** (:func:`_trip`). Picked once, when the bus leaves the trip's first stop, and kept until the bus is at
the start of another.
No trip, no report: the bus drives empty, or is a spare (its extra trip comes with Block 9).

**Was it full, and how many got on** (:func:`_people`): from the counter and the driver's taps while the bus was at
that stop. Riders' taps never decide it.

Everything here is a pure function, as in bus_tracking.py: call :func:`departures` after every message and on
every tick. The wiring to MQTT is Block 5.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from itertools import accumulate, pairwise
from typing import NamedTuple

from agents.bus_agent import BusState
from agents.bus_load import Loads, at_stop, doubt_if_quiet, refresh_load
from agents.bus_timetable import Day, day_of, leg_passing, trip_from
from agents.bus_tracking import Reading, Tracking, refresh
from config.thresholds import (
    DRIVE_PAST_READINGS,
    DRIVE_PAST_WITHIN,
    FULL_MARGIN,
    ON_ITS_WAY_M,
    ON_LEG_WITHIN,
    STOP_READINGS,
    TOP_SPEED,
    TRIP_EARLY,
)
from contracts.departure import DepartureFacts, make_departure_id
from route_map.campus import Campus, Road
from route_map.stops import distance_m
from route_map.timetable import Departure, Timetable

#: What each of the driver's taps says about whether the bus is full.
TAPPED_FULL = {"empty": False, "half": False, "full": True}


class Run(NamedTuple):
    """Readings at one stop with none at another between them: the first and the last."""

    stop: str
    first: datetime
    last: datetime


class Trip(NamedTuple):
    """The trip the bus is on: its leg, ``None`` when it drives empty; and the last position it left on it."""

    leg: Departure | None
    index: int


@dataclass(frozen=True)
class Watch:
    """What ORBIT remembers about a bus leaving stops, beside its record. Start with ``Watch()``.

    Attributes:
        read_at: the latest reading.
        stop: the last stop that counted while the direction wasn't known.
        index: the position on its path the bus is at, or left last; ``None`` = its direction isn't known.
        left_at: when it left there; ``None`` = as far as ORBIT is sure, it hasn't.
        seen_before: the last reading at the stop before that one; ``None`` = nobody saw it come from there.
        since: what is heard at the doors and from the driver after this counts for that stop, or for the
            next one once it has left.
        runs: the stops it was seen at since it got there, or since it left, oldest first.
        gaps: pairs of readings more than :data:`~config.thresholds.DRIVE_PAST_READINGS` apart.
        recent: the latest :data:`~config.thresholds.STOP_READINGS` readings.
        was_full: whether it left its last stop full; ``None`` = don't know.
        trip: see :class:`Trip`; ``None`` = not known.
        reported: the last departure that was reported: the trip's ID and the position on the path. Empty = none.
    """

    read_at: datetime | None = None
    stop: str | None = None
    index: int | None = None
    left_at: datetime | None = None
    seen_before: datetime | None = None
    since: datetime | None = None
    runs: tuple[Run, ...] = ()
    gaps: tuple[tuple[datetime, datetime], ...] = ()
    recent: tuple[Reading, ...] = ()
    was_full: bool | None = None
    trip: Trip | None = None
    reported: tuple[tuple[str, int], ...] = ()


class Left(NamedTuple):
    """One stop the bus has left.

    Attributes:
        index: its position on the path.
        at: the last reading there, or the time worked out for a stop with no reading.
        after, until: what was heard between the two belongs to this stop.
        was_seen: there was a reading there.
        drove_past: ORBIT saw the bus drive past without stopping.
        is_unsure: no reading there, and the ones around it too far apart: people may have got on here or at
            the stop before.
    """

    index: int
    at: datetime
    after: datetime
    until: datetime
    was_seen: bool
    drove_past: bool
    is_unsure: bool


# --- When a bus has left ---

def _with_reading(watch: Watch, reading: Reading) -> Watch:
    """The memory with one more reading in it. When ORBIT started again with it, nothing from before says where
    the bus is; but after a gap that is shorter than half the hour between two trips, it is on the same one. If it
    drove empty that isn't kept: it may have passed the start of a trip."""
    at, last = reading.at, watch.read_at
    if reading.again:
        same_trip = last is not None and at - last <= ON_LEG_WITHIN and watch.trip and watch.trip.leg
        watch = Watch(since=at, trip=watch.trip if same_trip else None, reported=watch.reported)
    elif at - last > DRIVE_PAST_READINGS:
        watch = replace(watch, gaps=(*watch.gaps, (last, at)))
    runs, stop = watch.runs, reading.place.matched
    if stop in [run.stop for run in runs[-1:]]:
        runs = (*runs[:-1], runs[-1]._replace(last=at))
    elif stop is not None:
        runs = (*runs, Run(stop, at, at))
    return replace(watch, read_at=at, runs=runs, recent=(*watch.recent, reading)[-STOP_READINGS:])


def _latest(runs: tuple[Run, ...], stop: str, own: str) -> int | None:
    """Which of ``runs`` is the bus's visit to ``stop``: the latest one there, or ``None``. One with a run at the
    bus's ``own`` stop after it was noise: the bus was still there."""
    last = {run.stop: k for k, run in enumerate(runs)}
    return last[stop] if stop in last and last[stop] >= last.get(own, last[stop]) else None


def _arrived(watch: Watch, road: Road, index: int) -> int:
    """Which of the watch's runs is the bus's arrival at position ``index``, where it is now: the first one there
    after the last at its own stop. That one may have been too short to count by itself."""
    stops = [run.stop for run in watch.runs]
    last = {stop: k for k, stop in enumerate(stops)}
    return stops.index(road.path[index], last.get(road.path[watch.index], 0))


def _seen(watch: Watch, road: Road, end: int, arrived: int) -> list[tuple[int, Run]]:
    """Where the bus was seen from the watch's position up to ``end``, where it arrived with its run number
    ``arrived``, with the readings there. Past the end of the cycle the positions count on."""
    own, runs = road.path[watch.index], watch.runs[:arrived]
    seen = {end: watch.runs[arrived]}
    for position in reversed(range(watch.index, end)):
        k = _latest(runs, road.path[road.place(position)], own)
        if k is not None:
            seen[position], runs = runs[k], runs[:k]
    if watch.left_at is not None:
        seen[watch.index] = Run(own, watch.left_at, watch.left_at)
    return sorted(seen.items())


def _between(here: Run, there: Run) -> datetime:
    """Halfway from one stop to the next: what is heard before it belongs to the first, what is heard later to the
    second. With readings far apart the doors may close at a stop before the first reading there."""
    return here.last + 0.5 * (there.first - here.last)


def _is_possible(road: Road, campus: Campus, here: tuple[int, Run], there: tuple[int, Run]) -> bool:
    """Whether a bus can have driven from ``here`` to ``there`` in the time between."""
    (start, seen), (end, next_seen) = here, there
    first, *others = (campus.stops[road.path[road.place(k)]] for k in (*range(start, end), end))
    metres = sum(distance_m(a.lat, a.lng, b.lat, b.lng) for a, b in pairwise([first, *others]))
    *_, last = others
    outside = metres - first.geofence_radius_m - last.geofence_radius_m
    return outside <= TOP_SPEED * (next_seen.first - seen.last).total_seconds()


def _drove_past(gaps: tuple[tuple[datetime, datetime], ...], seen_before: datetime | None, run: Run) -> bool:
    """Whether ORBIT saw the bus drive past the stop of ``run``: it had readings close together all the way from
    the stop before, and the bus wasn't there for long. ``gaps``: the ones since the stop before."""
    return (seen_before is not None and run.last - run.first < DRIVE_PAST_WITHIN
            and not any(begins <= run.last for begins, _ in gaps))


def _since(gaps: tuple[tuple[datetime, datetime], ...], at: datetime) -> tuple[tuple[datetime, datetime], ...]:
    """The gaps between readings that end after ``at``."""
    return tuple((begins, ends) for begins, ends in gaps if ends > at)


def _passed(road: Road, here: tuple[int, Run], there: tuple[int, Run]) -> list[tuple[int, Run]]:
    """The stops the bus passed unseen between two where it was seen, with the time it did, by the travel times."""
    (start, seen), (end, next_seen) = here, there
    minutes = [road.minutes(road.place(k)) for k in range(start, end)]
    _, *unseen = range(start, end)
    passed = []
    for position, driven in zip(unseen, accumulate(minutes)):
        at = seen.last + driven / sum(minutes) * (next_seen.first - seen.last)
        at = at.replace(microsecond=0)
        passed.append((position, Run(road.path[road.place(position)], at, at)))
    return passed


def _moved(watch: Watch, road: Road, campus: Campus, index: int) -> tuple[Watch, list[Left]]:
    """The tracker has the bus at another stop, position ``index``: the stops it left on the way there.

    A stop was only passed **between two where the bus was seen**. A bus last seen at T02 on its way out, and then
    on its way home from T02 with no reading at T06 or T08, was at T02 to go home all along. And when it can't have
    driven from one to the other in the time between, ORBIT had it wrong until then.
    """
    end = watch.index + road.place(index - watch.index)
    arrived = _arrived(watch, road, index)
    seen_before, since, gaps, left = watch.seen_before, watch.since, watch.gaps, []
    for here, there in pairwise(_seen(watch, road, end, arrived)):
        (_, run), (_, next_run) = here, there
        if not _is_possible(road, campus, here, there):
            seen_before, since, left = None, next_run.first, []
            continue
        drove_past = _drove_past(gaps, seen_before, run)
        seen_before, gaps = run.last, _since(gaps, run.last)
        is_close = not any(ends <= next_run.first for _, ends in gaps)
        unseen = _passed(road, here, there)
        stops = [(here, True, drove_past), *((stop, False, is_close) for stop in unseen)]
        for ((position, at), was_seen, passed), (_, following) in zip(stops, [*unseen, there]):
            until = max(since, _between(at, following))
            left.append(Left(road.place(position), at.last, since, until, was_seen, passed,
                             not (was_seen or is_close)))
            since = until
    if watch.left_at is not None:
        left = [stop for stop in left if stop.index not in (watch.index,)]
    return replace(watch, index=index, left_at=None, seen_before=seen_before, since=since,
                   runs=watch.runs[arrived:], gaps=gaps), left


def _is_leaving(reading: Reading, road: Road, campus: Campus, index: int) -> bool:
    """Whether a reading is clearly on the way from position ``index`` to the next: nearer to it, by enough. How
    far the bus is from ``index`` says nothing: at T02 it may be leaving for T06 or for KTC A."""
    own, ahead = (campus.stops[stop] for stop in road.path[index:index + 2])
    whole = distance_m(own.lat, own.lng, ahead.lat, ahead.lng)
    to_go = distance_m(reading.lat, reading.lng, ahead.lat, ahead.lng)
    return whole - to_go >= min(ON_ITS_WAY_M, whole / 2)


def _look(watch: Watch, reading: Reading, road: Road, campus: Campus, today: Day) -> tuple[Watch, list[Left]]:
    """One more reading: the stops ORBIT is now sure the bus has left.

    A bus that isn't on a trip may have come to T02 for a trip home from there, though the tracker has it there
    on the way out. So both roads out of T02 are looked at, and the one it takes says which visit it was.
    """
    watch, place, left = _with_reading(watch, reading), reading.place, []
    if place.index is None:
        return replace(watch, stop=place.stop), left
    if watch.index is None:
        watch = replace(watch, index=place.index if watch.stop is None else road.visit_before(watch.stop, place.index))
    if watch.index not in (place.index, *road.round_again(place.index)):
        watch, left = _moved(watch, road, campus, place.index)
    again = road.round_again(watch.index)
    if watch.left_at and place.at_stop and not again:
        watch = replace(watch, left_at=None, seen_before=None)      # it came back
    if watch.left_at is not None:
        return watch, left
    is_empty = _trip(watch.trip, watch.index, today, today.now, road).leg is None
    for index in (watch.index, *(again if is_empty else ())):
        if all(_is_leaving(recent, road, campus, index) for recent in watch.recent):
            last = {run.stop: k for k, run in enumerate(watch.runs)}
            run, *later = watch.runs[last[road.path[index]]:]
            until = _between(run, later[0]) if later else reading.at
            left.append(Left(index, run.last, watch.since, until, True, _drove_past(watch.gaps, watch.seen_before, run), False))
            return replace(watch, index=index, left_at=run.last, since=until, runs=tuple(later)), left
    return watch, left


# --- On which trip ---

def _picked(legs: list[Departure], index: int, at: float) -> Departure | None:
    """The leg a bus leaves its first stop on at ``at``; ``None`` when it drives empty: no leg is left, or the
    next is more than :data:`~config.thresholds.TRIP_EARLY` away."""
    leg = trip_from(legs, index, at)
    return leg if leg and timedelta(minutes=leg.at - at) <= TRIP_EARLY else None


def _trip(trip: Trip | None, index: int, today: Day, on_the_road: float | None, road: Road) -> Trip | None:
    """The trip of a bus that left position ``index`` at ``today.now``, when it was on ``trip`` until then.
    ``on_the_road``: when it was seen to have left, in minutes after midnight; ``None`` if it wasn't seen there.

    - **At a trip's first stop** it is picked. If the bus seems too early for any but could have left later
      (it parks where ORBIT hardly sees it), whether it drives empty isn't known: ``None``.
    - **After that it is kept** until the bus is at the start of another. Worked out again, the 7:00 stuck at KLG
      until 7:58 would become the 8:00.
    - **First seen in the middle of a trip:** the leg the record's ``scheduled_departure`` has too.
    """
    legs, starts = today.legs, [leg.start for leg in today.legs]
    if index in starts:
        leg = _picked(legs, index, today.now)
        is_empty = on_the_road is not None and _picked(legs, index, on_the_road) is None
        return Trip(leg, index) if leg or is_empty else None
    if trip and (trip.leg is None or (trip.leg in legs and trip.index <= index)):
        return trip._replace(index=index)
    return Trip(leg_passing(legs, index, today.now, road), index)


def _leg_for_riders(trip: Trip | None, index: int, today: Day, road: Road) -> Departure | None:
    """The leg people get on for at ``index``. At T06 and T08 that is the trip home, if that is the
    bus's very next one: it is still on its way out, but nobody gets on there to go out."""
    if trip is None or trip.leg is None:
        return None
    this_and_next = today.legs[today.legs.index(trip.leg):][:2]
    return {leg.direction: leg for leg in reversed(this_and_next)}.get(road.direction(index))


# --- Was it full, and how many got on ---

def _people(state: BusState, loads: Loads, watch: Watch, left: Left, next_is_unsure: bool) -> tuple[bool | None, int | None]:
    """``left_full`` and ``boarded`` at one stop.

    - **Full:** as at the stop before, if that is known, when ORBIT saw the bus drive past and nobody used the
      doors. Else ``True`` if the driver tapped "full" there or the counter shows the capacity minus
      :data:`~config.thresholds.FULL_MARGIN` or more, ``False`` if the counter shows less or he tapped another level, and
      ``None``, "don't know", if there is neither.
    - **Boarded:** by the counter. With no working one, 0 when it drove past. ``None`` where readings were too far
      apart to tell which of two stops people got on at: here, or at the next.
    """
    heard = at_stop(state, loads, left.after, left.until, at_start=not left.index)
    drove_past = left.drove_past and not heard.doors_used
    if drove_past and watch.was_full is not None:
        full = watch.was_full
    else:
        said = [TAPPED_FULL[heard.tap]] if heard.tap else []
        if heard.load is not None:
            said.append(heard.load >= state.capacity - FULL_MARGIN)
        full = any(said) if said else None
    boarded = 0 if drove_past and heard.boarded is None else heard.boarded
    return full, None if left.is_unsure or next_is_unsure else boarded


# --- The way in ---

def departures(state: BusState, tracking: Tracking, loads: Loads, watch: Watch, timetable: Timetable, now: datetime,
               campus: Campus) -> tuple[BusState, Tracking, Loads, Watch, tuple[DepartureFacts, ...]]:
    """The stops ORBIT has just become sure the bus has left, oldest first: one DepartureFacts for each stop it calls
    at, on a trip. TC166, TC191, R2, R3, R5.

    Call it after every :func:`~agents.bus_tracking.receive` and :func:`~agents.bus_load.refresh_load`. It uses up
    ``tracking.readings``. The record gets ``left_full``, and ``turned_people_away`` goes back to ``None``, also when the
    bus is on no trip and nothing is reported.
    """
    if not tracking.readings:
        return state, tracking, loads, watch, ()
    road, reports = campus.road(state.corridor_id, state.path_variant), []
    for reading in tracking.readings:
        watch, left = _look(watch, reading, road, campus, day_of(state, timetable, reading.at))
        if left:
            loads = doubt_if_quiet(loads, now)
        calls = [road.path[stop.index] in road.calls_at for stop in left]
        unsure = [stop.is_unsure for stop, call in zip(left, calls) if call] + [False]
        for stop, call in zip(left, calls):
            today = day_of(state, timetable, stop.at)
            on_the_road = day_of(state, timetable, stop.until).now if stop.was_seen else None
            watch = replace(watch, trip=_trip(watch.trip, stop.index, today, on_the_road, road))
            if not call:
                continue
            unsure.pop(0)
            full, boarded = _people(state, loads, watch, stop, next_is_unsure=unsure[0])
            watch = replace(watch, was_full=full)
            state = replace(state, left_full=full, turned_people_away=None)
            leg = _leg_for_riders(watch.trip, stop.index, today, road)
            if leg is None:
                continue
            departure_id = make_departure_id(state.bus_id, leg.direction, today.clock(leg.at))
            told = dict(watch.reported)
            if departure_id in told and stop.index <= told[departure_id]:
                continue
            watch = replace(watch, reported=((departure_id, stop.index),))
            reports.append(DepartureFacts(departure_id, state.bus_id, state.corridor_id, road.path[stop.index],
                                          road.direction(stop.index), stop.at, full, boarded))
    tracking = replace(tracking, readings=())
    if tracking.place.index is not None and watch.index in road.round_again(tracking.place.index):
        place = replace(tracking.place, index=watch.index, odd_stop=None)       # it took the road home
        tracking = replace(tracking, place=place)
    state, tracking = refresh(state, tracking, now, campus)
    state, loads = refresh_load(state, tracking, loads, now)
    return state, tracking, loads, watch, tuple(reports)
