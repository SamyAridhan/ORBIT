"""How full a bus is, and who says so. Block 3 Tasks 4 and 5; R2, TC130, TC163.

Design: docs_modules/01_AGENT_DESIGN.md "How full is the bus"; tracker 3.19 and 3.23. Rules:
Chatty's briefs of 24 and 25 Dec 2026 ("how full the bus is", "the bus left").

**Three sources, best first:** the door counter, the driver's latest tap, the riders' taps. The best one
that has a number wins, also when another one is newer, and the record names it (``load_source``).
None has one: the load is ``None``, "don't know", never 0.

**The door counter's load is a running sum** of people on minus people off. It starts again at the start
of the bus's cycle (position 0, KDOJ), because counters miss people and the error grows. Nowhere else: at
T06 and T08 people get on to go home while others are still getting off. At KDOJ (:func:`_at_the_start`):

1. **It starts at 0** if ORBIT saw the bus arrive and heard the counter within
   :data:`~config.thresholds.COUNTER_SILENT_FOR` of its last reading clearly away from there, or if it is
   before the bus's first trip of the day.
2. **The old sum goes on** if ORBIT missed the arrival but the counter kept talking.
3. **Otherwise it means nothing** until the next KDOJ, and gives no load: people may have got on uncounted.

The sum is lost too when GPS and the counter were both quiet that long while the bus was on the road. A bus
that is switched off while it waits at KDOJ is there for one stay, and its sum goes on.

**A broken counter gives no load** (TC163). ``silent``: it has not been heard from for
:data:`~config.thresholds.COUNTER_SILENT_FOR` although the bus has reached another stop since. A counter that
never spoke is silent too, never "0 people". ``impossible``: a negative count, or a sum no bus can hold. It works
again with the first good message after the bus reaches position 0; on the road people got on and off
uncounted. The record says so for the manager (``counter_fault``, ``counter_fault_since``).
Sooner than that, a counter that was quiet for :data:`~config.thresholds.POSITION_LIVE_FOR` when the bus left a
stop is not used until it speaks again (:func:`doubt_if_quiet`): it may have died with people getting on.

**A tap counts until the bus turns**, and for :data:`~config.thresholds.TAP_KEPT_FOR` at most.

Only a place from live GPS counts here, never the timetable's estimate. A rider's token stays in
:class:`Loads` and goes when the tap runs out; it is in no record, message or log.

Everything here is a pure function, as in bus_tracking.py: call :func:`refresh_load` whenever the record's
place has changed, and on every tick. The wiring to MQTT is Block 5.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from types import MappingProxyType
from typing import NamedTuple

from agents.bus_agent import LOAD_SOURCES, BusState, not_heard_from
from agents.bus_timetable import day_of
from agents.bus_tracking import GPS_SOURCES, Timed, Tracking, heard, refresh
from config.thresholds import (
    COUNTER_LOWEST_SUM,
    COUNTER_MOST_CAPACITIES,
    COUNTER_SILENT_FOR,
    TAP_KEPT_FOR,
    TAP_SHARES,
)
from contracts.departure import campus_time
from route_map.campus import Campus
from route_map.fleet import Bus
from route_map.timetable import Timetable


@dataclass(frozen=True)
class DoorCount(Timed):
    """One message from a door counter (01 "Message topics", ``buses/{bus_id}/load``): how many got on and off,
    sent each time the doors close; 0 and 0 is its sign of life. A time with no time zone is campus time."""

    boarded: int
    alighted: int
    timestamp: datetime
    received_at: datetime


@dataclass(frozen=True)
class Tap(Timed):
    """How full somebody says the bus is, ``level`` being ``empty``, ``half`` or ``full``. It doesn't say who.

    Raises:
        ValueError: on another ``level``.
    """

    level: str
    timestamp: datetime
    received_at: datetime

    def __post_init__(self) -> None:
        if self.level not in TAP_SHARES:
            raise ValueError(f"level {self.level!r} is not one of {', '.join(TAP_SHARES)}")


class Counted(NamedTuple):
    """A door message as the sum uses it: when it was, who got on, the change in people, and whether it can
    be true."""

    at: datetime
    boarded: int
    change: int
    possible: bool


class Stay(NamedTuple):
    """One stay of the bus at the start of its cycle: when it was first and last known to be near it, and up to
    when the counter's first message there starts the sum; ``None`` = nobody saw the bus arrive."""

    since: datetime
    until: datetime
    start_by: datetime | None


@dataclass(frozen=True)
class Counter:
    """What ORBIT remembers of a bus's door counter.

    Attributes:
        heard_at: the time of its newest message; until there is one, when ORBIT began to listen.
        sum_from: when the bus reached the start the sum is counted from; ``None`` = no known start.
        counts: the messages of the sum by the time the counter gave them, signs of life left out.
        carried_on: the stay at the start during which the old sum goes on, by its ``since``.
        silent_since: its last message before it went silent; ``None`` = it has not.
        spoke_at, doubted: the time of its newest message, and what that was when ORBIT began to doubt the counter
            (:func:`doubt_if_quiet`). While the two are the same its number isn't used: it hasn't spoken
            since, or never (``None``).
    """

    heard_at: datetime | None = None
    sum_from: datetime | None = None
    counts: Mapping[datetime, Counted] = field(default_factory=lambda: MappingProxyType({}))
    carried_on: datetime | None = None
    silent_since: datetime | None = None
    spoke_at: datetime | None = None
    doubted: datetime | None = None


@dataclass(frozen=True)
class Loads:
    """What ORBIT remembers about how full a bus is, beside its record. Start with :func:`starting_loads`.

    Attributes:
        counter: ``None`` for a bus whose fleet record says it has none.
        driver: the driver's latest tap, while it counts.
        riders: each rider's latest tap by token, while it counts. Never printed.
        tapped: every tap of the driver's from the last :data:`~config.thresholds.TAP_KEPT_FOR`, for what he said
            at one stop. The bus's turn doesn't matter here.
        read_at: the last position that was used.
        stop, reached_at: the last stop the bus was seen at, and when it got there from another one.
        at_start, stay: whether it is at the start of its cycle, and its latest stay there.
        direction, turned_at: its last known direction, and when that last changed.
    """

    counter: Counter | None
    driver: Tap | None = None
    riders: Mapping[str, Tap] = field(default_factory=lambda: MappingProxyType({}), repr=False)
    tapped: tuple[Tap, ...] = ()
    read_at: datetime | None = None
    stop: str | None = None
    reached_at: datetime | None = None
    at_start: bool = False
    stay: Stay | None = None
    direction: str | None = None
    turned_at: datetime | None = None


def starting_loads(bus: Bus) -> Loads:
    """The memory of a bus nothing was heard about yet."""
    return Loads(Counter() if bus.has_door_counter else None)


# --- Where the bus is ---

def _live(state: BusState) -> bool:
    return state.position_source in GPS_SOURCES


def _followed(state: BusState, tracking: Tracking, loads: Loads, now: datetime) -> Loads:
    """The memory with the bus's place in it, if that is live. With none nothing changes: GPS that drops
    and comes back while the bus stands at KDOJ is one stay, and the people who got on are not lost.

    A spare with no path is on standby, with nobody on board: that is a start too. A scheduled bus with
    no path only hasn't been given one yet, and may be full.
    """
    live = _live(state)
    loads = replace(loads, read_at=tracking.read_at)
    if live and state.position not in (None, loads.stop):
        loads = replace(loads, stop=state.position, reached_at=loads.stop and now)
    if live and state.direction not in (None, loads.direction):
        loads = replace(loads, direction=state.direction, turned_at=loads.direction and now)
    on_standby = state.role in ("spare",) and state.path_variant is None
    if on_standby or (live and state.path_index == 0):
        stay = loads.stay if loads.at_start else Stay(
            now, now, tracking.away_at and tracking.away_at + COUNTER_SILENT_FOR)
        if on_standby:
            stay = Stay(stay.since, now, now)
        elif not tracking.is_away:
            stay = stay._replace(until=now)
        return replace(loads, at_start=True, stay=stay)
    return replace(loads, at_start=loads.at_start and not live)


# --- The door counter ---

def _at_the_start(counter: Counter, stay: Stay, at: datetime, first_trip: datetime | None) -> Counter:
    """What a message sent at ``at``, during the bus's ``stay`` at the start of its cycle, does to the sum: the
    three rules of the module's docstring. What came in earlier but is from later in the stay is kept, and in
    the morning everything since midnight: whoever got on is still on board."""
    if stay.since in (counter.sum_from, counter.carried_on):
        return counter
    sum_from, after = stay.since, stay.since
    if stay.start_by is None or at > stay.start_by:
        if first_trip is not None and at < first_trip:
            after = at.replace(hour=0, minute=0, second=0, microsecond=0)
        elif counter.sum_from and counter.silent_since is None:
            return replace(counter, carried_on=stay.since)
        else:
            sum_from = None
    counts = {sent: count for sent, count in counter.counts.items() if count.at > after}
    return replace(counter, sum_from=sum_from, silent_since=None, counts=MappingProxyType(counts))


def _with_count(counter: Counter, stay: Stay | None, count: DoorCount, first_trip: datetime | None) -> Counter:
    """The counter's memory with one more message in it.

    The message's own time decides where it belongs, not when it came in. In a sum that starts at the start of
    the cycle only boardings count while the bus is there: everyone who arrives gets off. The same message
    again, or one from before the sum's start, changes nothing.
    """
    at = count.as_of
    at_start = stay is not None and stay.since <= at <= stay.until
    if at_start:
        counter = _at_the_start(counter, stay, at, first_trip)
    counts, all_get_off = counter.counts, at_start and counter.carried_on not in (stay.since,)
    too_old = counter.sum_from is not None and at < counter.sum_from
    if (count.boarded or count.alighted) and count.sent_at not in counts and not too_old:
        change = count.boarded - (0 if all_get_off else count.alighted)
        counted = Counted(at, count.boarded, change, min(count.boarded, count.alighted) >= 0)
        counts = MappingProxyType({**counts, count.sent_at: counted})
    return replace(counter, heard_at=max(counter.heard_at, at), spoke_at=max(counter.spoke_at or at, at), counts=counts)


def _is_quiet(counter: Counter, now: datetime) -> bool:
    return now - counter.heard_at >= COUNTER_SILENT_FOR


def _in_doubt(counter: Counter) -> bool:
    return counter.spoke_at in (counter.doubted,)


def _reading(counter: Counter, capacity: int) -> tuple[int | None, tuple[str, datetime] | None]:
    """The people on board by the counter, or ``None``; and what is wrong with it and since when, or ``None``.

    The sum is checked after every message, in the order they happened: 60 people "getting off" is not
    made good by the 20 who get on later. It is worked out again each time, so a message that was only
    late puts right a sum that looked impossible without it.
    """
    if counter.silent_since is not None:
        return None, ("silent", counter.silent_since)
    on_board = 0
    for count in sorted(counter.counts.values(), key=lambda c: c.at):
        on_board += count.change
        fits = COUNTER_LOWEST_SUM <= on_board <= COUNTER_MOST_CAPACITIES * capacity
        if not count.possible or (counter.sum_from is not None and not fits):
            return None, ("impossible", count.at)
    return (None if counter.sum_from is None else max(0, on_board)), None


def _listened(before: Loads, loads: Loads, capacity: int, now: datetime) -> Loads:
    """The memory with the counter found silent, if it is, or its sum lost. ``before`` is the memory before the
    bus's place was brought up to now.

    - **Silent:** quiet, and the bus has reached another stop. Both are needed: a parked bus with its engine
      off is quiet too, but it reaches no other stop.
    - **Lost:** quiet, and GPS was quiet for as long, unless the bus is at the start of its cycle. Nobody
      knows what happened at the doors.
    """
    counter = loads.counter
    if counter is None:
        return loads
    if counter.heard_at is None:
        counter = replace(counter, heard_at=now)
    if _is_quiet(counter, now) and _reading(counter, capacity)[1] is None:
        no_gps = before.read_at is not None and now - before.read_at >= COUNTER_SILENT_FOR
        if loads.reached_at is not None and loads.reached_at > counter.heard_at:
            counter = replace(counter, silent_since=counter.heard_at)
        elif no_gps and not loads.at_start:
            counter = replace(counter, sum_from=None)
    return replace(loads, counter=counter)


class AtStop(NamedTuple):
    """What ORBIT knows of the people at one stop the bus was at, or drove past.

    Attributes:
        load: the counter's number when the bus left; ``None`` = no working counter, or no known start.
        boarded: who got on there, by the counter; ``None`` = no working counter.
        doors_used: somebody got on or off.
        tap: what the driver last tapped there.
    """

    load: int | None
    boarded: int | None
    doors_used: bool
    tap: str | None


def at_stop(state: BusState, loads: Loads, after: datetime, until: datetime, at_start: bool) -> AtStop:
    """What was heard while the bus was at one stop: later than ``after`` and up to ``until``. ``at_start``: the
    stop is the start of the cycle. There its whole stay counts, also from before a GPS gap, and whoever is in a
    sum that started there got on there."""
    if at_start and loads.stay is not None:
        after = min(after, loads.stay.since)
    taps = [tap for tap in loads.tapped if after < tap.as_of <= until]
    tap = max(taps, key=lambda tap: tap.as_of).level if taps else None
    counter = loads.counter
    if counter is None:
        return AtStop(None, None, False, tap)
    all_here = at_start and loads.stay is not None and counter.sum_from in (loads.stay.since,)
    here = [count for count in counter.counts.values() if (all_here or after < count.at) and count.at <= until]
    boarded = sum(count.boarded for count in here)
    if _in_doubt(counter) or _reading(counter, state.capacity)[1]:
        return AtStop(None, None, bool(here), tap)
    load = None
    if counter.sum_from is not None:
        load = sum(count.change for count in counter.counts.values() if count.at <= until)
    return AtStop(load, boarded, bool(here), tap)


def doubt_if_quiet(loads: Loads, now: datetime) -> Loads:
    """The memory when the bus has just been found to have left a stop: a counter that hasn't been heard from for
    :data:`~config.thresholds.POSITION_LIVE_FOR` isn't used until it speaks again. It may have died while
    people were getting on; whether it is broken is decided later (:func:`_listened`)."""
    if loads.counter is None or not not_heard_from(loads.counter.heard_at, now):
        return loads
    return replace(loads, counter=replace(loads.counter, doubted=loads.counter.spoke_at))


# --- The taps ---

def _people(tap: Tap, capacity: int) -> int:
    """A tap in people, rounded down: half of 45 is 22. ``load_source`` says that nobody counted them."""
    return int(TAP_SHARES[tap.level] * capacity)


def _without_old_taps(loads: Loads, now: datetime) -> Loads:
    """The memory without the taps that no longer count: too old, or from before the bus turned. A driver's
    "full" at KTC A says nothing about the bus once it has emptied at T08."""
    def counts(tap: Tap) -> bool:
        return now - tap.as_of <= TAP_KEPT_FOR and (loads.turned_at is None or tap.as_of >= loads.turned_at)
    driver = loads.driver if loads.driver and counts(loads.driver) else None
    tapped = tuple(tap for tap in loads.tapped if now - tap.as_of <= TAP_KEPT_FOR)
    riders = {token: tap for token, tap in loads.riders.items() if counts(tap)}
    return replace(loads, driver=driver, tapped=tapped, riders=MappingProxyType(riders))


def _riders_say(loads: Loads, capacity: int) -> int | None:
    """The middle one of the riders' taps; with an even number, the fuller of the two in the middle."""
    levels = sorted(_people(tap, capacity) for tap in loads.riders.values())
    return levels[len(levels) // 2] if levels else None


def _newer(tap: Tap, old: Tap | None) -> Tap:
    """The later tap of one person: a message that was delayed never replaces a newer one."""
    return tap if old is None or tap.as_of >= old.as_of else old


# --- The ways in ---

def refresh_load(state: BusState, tracking: Tracking, loads: Loads, now: datetime) -> tuple[BusState, Loads]:
    """The load, its source and the counter's fault as they are at ``now``, from the best source that has a
    number. Call it after :func:`~agents.bus_tracking.receive` and on every tick: a counter goes silent
    and a tap runs out without anything coming in. TC130, TC163, R2.

    **With no live position** a quiet counter can't be told from a parked bus, so it is not called broken. But
    its number may be old, so after :data:`~config.thresholds.COUNTER_SILENT_FOR` it isn't used until ORBIT
    hears the counter or sees the bus again.
    """
    now = campus_time(now)
    followed = _followed(state, tracking, loads, now)
    loads = _without_old_taps(_listened(loads, followed, state.capacity, now), now)
    counted = fault = None
    if loads.counter is not None:
        counted, fault = _reading(loads.counter, state.capacity)
        if _in_doubt(loads.counter) or (_is_quiet(loads.counter, now) and not _live(state)):
            counted = None
    tapped = _people(loads.driver, state.capacity) if loads.driver else None
    numbers = zip((counted, tapped, _riders_say(loads, state.capacity)), LOAD_SOURCES)
    load, source = next((found for found in numbers if found[0] is not None), (None, None))
    why, since = fault or (None, None)
    return replace(state, load=load, load_source=source, counter_fault=why, counter_fault_since=since), loads


def receive_count(state: BusState, tracking: Tracking, loads: Loads, count: DoorCount,
                  timetable: Timetable, campus: Campus) -> tuple[BusState, Tracking, Loads]:
    """A door counter's message came in. The bus was heard from, but that doesn't mean the driver can be
    reached, so it is kept apart from ``driver_device`` in ``Tracking.heard_at``.

    The record is brought up to now first, so a counter that was silent for too long stays broken when it
    speaks again on the road. As after ``receive``, a timetable estimate has to be put back by
    :func:`~agents.bus_timetable.refresh_with_timetable`.
    """
    now = count.received_at
    state, tracking = refresh(state, heard(tracking, "door_counter", now), now, campus)
    state, loads = refresh_load(state, tracking, loads, now)
    if loads.counter is not None:
        today = day_of(state, timetable, count.as_of)
        first_trip = today.clock(today.legs[0].at) if today.legs else None
        loads = replace(loads, counter=_with_count(loads.counter, loads.stay, count, first_trip))
    return _with_load(state, tracking, loads, now)


def receive_driver_tap(state: BusState, tracking: Tracking, loads: Loads, tap: Tap,
                       campus: Campus) -> tuple[BusState, Tracking, Loads]:
    """The driver tapped how full the bus is (D1). The driver's device was heard from."""
    now = tap.received_at
    state, tracking = refresh(state, heard(tracking, "driver_device", now), now, campus)
    loads = replace(loads, driver=_newer(tap, loads.driver), tapped=(*loads.tapped, tap))
    return _with_load(state, tracking, loads, now)


def receive_rider_tap(state: BusState, tracking: Tracking, loads: Loads, token: str, tap: Tap,
                      campus: Campus) -> tuple[BusState, Tracking, Loads]:
    """A rider tapped how full the bus is (S8). It came from a student's phone, so the bus was **not** heard
    from. ``token`` stays in the memory only (S9)."""
    now = tap.received_at
    state, tracking = refresh(state, tracking, now, campus)
    riders = {**loads.riders, token: _newer(tap, loads.riders.get(token))}
    return _with_load(state, tracking, replace(loads, riders=MappingProxyType(riders)), now)


def _with_load(state: BusState, tracking: Tracking, loads: Loads,
               now: datetime) -> tuple[BusState, Tracking, Loads]:
    state, loads = refresh_load(state, tracking, loads, now)
    return state, tracking, loads
