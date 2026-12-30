"""Where a bus is on its path, from GPS. Block 3 Task 2; R3, TC172 to TC177, the live half of
TC134.

Design: docs_modules/01_AGENT_DESIGN.md "Where is the bus"; 02 "Arrival times" and "Direction of
travel"; tracker 3.20. Rules: Chatty's brief of 23 Dec 2026.

Three steps, each its own function:

1. **Which position** (:func:`live_fix`). The newest position per source is kept. PAJ's if it is
   live, else the driver's device's if that is, else none. A timetable estimate is not a
   position here (task 3), and never will be a departure (3.20).
2. **Which stop** (:func:`~route_map.stops.stop_at`). The nearest stop on the bus's own path, if
   the position is inside that stop's radius.
3. **Which visit of that stop** (:func:`next_place`). Most stops are passed twice a cycle, so the
   stop does not say which way the bus is going. The stops before it do. The clock is never
   used: a late bus is still going out when the timetable says it should be going home.

**One reading never decides.** A stop counts after :data:`~config.thresholds.STOP_READINGS`
readings in a row, a stop is left after as many away from it, and a stop that is behind the bus
does not move it until a second stop agrees (TC174).

**Seen and skipped are kept apart:** ``position`` only ever moves to a stop the bus was seen at. A stop
skipped in a GPS gap is never a position.

**Nothing here says that a bus has left a stop.** ``at_stop`` only says whether the readings are in the
stop's circle, and a bus parked 60 m from the pin drifts in and out of it. Departures are worked out
from the readings kept in :attr:`Tracking.readings`, in agents/bus_departures.py.

Everything here is a pure function: :func:`receive` and :func:`refresh` take the bus's record and
its :class:`Tracking`, and return new ones. The wiring to MQTT is Block 5.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from types import MappingProxyType
from typing import NamedTuple

from agents.bus_agent import BusState
from config.thresholds import (
    PARKED_WITHIN,
    PLACE_KEPT_FOR,
    POSITION_LIVE_FOR,
    STOP_READINGS,
)
from contracts.departure import campus_time
from route_map.campus import Campus, Road
from route_map.stops import distance_m, on_campus, stop_at

#: The sources that send a real position, best first (R3).
GPS_SOURCES: tuple[str, ...] = ("paj_gps", "driver_device")


class Timed:
    """A message with the sender's own time on it (``timestamp``) and when ORBIT received it
    (``received_at``). A time with no time zone is campus time."""

    timestamp: datetime
    received_at: datetime

    @property
    def sent_at(self) -> datetime:
        """When the sender says it was."""
        return campus_time(self.timestamp)

    @property
    def as_of(self) -> datetime:
        """When it was, as far as ORBIT can tell: never later than the message arrived. A tablet
        whose clock is 10 minutes fast would otherwise look live for 10 minutes after it died."""
        return min(self.sent_at, campus_time(self.received_at))


@dataclass(frozen=True)
class Fix(Timed):
    """One position message (01 "Message topics", ``buses/{bus_id}/position``), plus when ORBIT
    received it.

    Raises:
        ValueError: on a ``source`` that is not one of :data:`GPS_SOURCES`.
    """

    source: str
    lat: float
    lng: float
    timestamp: datetime
    received_at: datetime

    def __post_init__(self) -> None:
        if self.source not in GPS_SOURCES:
            raise ValueError(f"source {self.source!r} is not one of {', '.join(GPS_SOURCES)}")


@dataclass(frozen=True)
class Place:
    """Where the bus is on its path, and the readings that may be about to change that.

    Attributes:
        stop: the last stop that counted; ``None`` = none yet.
        index: which visit of it, as a place on the path; ``None`` = direction not known.
        at_stop: the readings are still there. Not whether the bus has left (the module's docstring).
        matched: the stop of the latest reading; ``None`` = at no stop.
        in_a_row: how many readings in a row said so.
        away: how many readings in a row were not at ``stop``.
        odd_stop: a stop that counted but is behind the bus. It changes nothing by itself.
    """

    stop: str | None = None
    index: int | None = None
    at_stop: bool = False
    matched: str | None = None
    in_a_row: int = 0
    away: int = 0
    odd_stop: str | None = None


class Reading(NamedTuple):
    """One position that was used: when and where, the place after it, and whether ORBIT started again with
    it: nothing from before it says where the bus is."""

    at: datetime
    lat: float
    lng: float
    place: Place
    again: bool


@dataclass(frozen=True)
class Tracking:
    """What ORBIT remembers about a bus's positions, beside its record. Start with ``Tracking()``.

    Attributes:
        fixes: the newest usable position from each source.
        heard_at: when each source was last heard from, whatever it sent: the two of
            :data:`GPS_SOURCES`, and ``door_counter`` (bus_load.py).
        read_at: when the bus was at the last position that was used; ``None`` = none yet.
        path: the route and path variant ``place`` belongs to.
        place: see :class:`Place`.
        is_away: the latest reading was clearly away from the start of the path.
        away_at: the latest one that was, since ORBIT last started again: when the bus arrived there, if it
            has. ``None`` = nobody saw it arrive.
        readings: the positions used since agents/bus_departures.py last looked at them, oldest first.
    """

    fixes: Mapping[str, Fix] = field(default_factory=lambda: MappingProxyType({}))
    heard_at: Mapping[str, datetime] = field(default_factory=lambda: MappingProxyType({}))
    read_at: datetime | None = None
    path: tuple[str | None, str | None] = (None, None)
    place: Place = Place()
    is_away: bool = False
    away_at: datetime | None = None
    readings: tuple[Reading, ...] = ()


# --- Which position (TC172) ---

def _replaces(new: Fix, old: Fix) -> bool:
    """Whether ``new`` is a newer position than ``old``, from the same source.

    The device's own clock decides, so a message that was delayed never replaces a later one, and
    a tracker that resends one old position has sent nothing new. The exception is a clock that
    was fast and has been put right: its new messages look older than its last wrong one, so once
    that one is no longer live they count again.
    """
    if _is_live(old, campus_time(new.received_at)):
        return new.sent_at > old.sent_at
    return new.sent_at != old.sent_at and new.as_of > old.as_of


def _is_live(fix: Fix, now: datetime) -> bool:
    return now - fix.as_of <= POSITION_LIVE_FOR


def live_fix(fixes: Mapping[str, Fix], now: datetime) -> Fix | None:
    """The position to use at ``now``: the best source's that is live, or ``None``. TC172,
    TC134, R3."""
    return next((fixes[source] for source in GPS_SOURCES
                 if source in fixes and _is_live(fixes[source], campus_time(now))), None)


# --- Which visit of the stop (TC174, TC175, TC177) ---

def next_place(place: Place, road: Road, matched: str | None) -> Place:
    """The bus's place after one more reading, which was at ``matched`` (``None``: at no stop)."""
    in_a_row = place.in_a_row + 1 if matched == place.matched else 1
    away = 0 if matched == place.stop else place.away + 1
    place = replace(place, matched=matched, in_a_row=in_a_row, away=away,
                    at_stop=place.at_stop and away < STOP_READINGS)
    if matched is None or in_a_row < STOP_READINGS:
        return place
    return _counted(place, road, matched)


def _counted(place: Place, road: Road, stop: str) -> Place:
    """The bus's place once ``stop`` has counted. Called again on every further reading there, so
    the same stop again must change nothing.

    - **Direction not known yet:** the stop alone, or the stop before it, settles it
      (:meth:`Road.place_after`).
    - **Tracking normally:** the closest visit of the stop, if that is not behind the bus.
    - **Behind the bus:** nothing moves. But when the next stop to count is behind it too, the
      bus really is somewhere else on its path, and the two stops together say where. That is how
      a bus GPS missed at the Cluster is found again on its way home, and one missed at KDOJ
      on its next trip out.
    """
    if place.index is None:
        index = road.place_after(place.stop, stop)
    else:
        index = road.closest_visit(stop, place.index)
        if index < place.index:
            if place.odd_stop in (None, stop):
                return replace(place, odd_stop=stop)
            index = road.place_after(place.odd_stop, stop)
    return replace(place, stop=stop, index=None if index is None else road.place(index),
                   at_stop=True, away=0, odd_stop=None)


# --- The two ways in ---

def heard(tracking: Tracking, source: str, at: datetime) -> Tracking:
    """Something came from ``source`` at ``at``: a position, a driver's tap, anything."""
    before = tracking.heard_at.get(source)
    latest = campus_time(at) if before is None else max(before, campus_time(at))
    return replace(tracking, heard_at=MappingProxyType({**tracking.heard_at, source: latest}))


def receive(state: BusState, tracking: Tracking, fix: Fix, campus: Campus) -> tuple[BusState, Tracking]:
    """A position message came in. The bus was heard from, whatever is in it; the position itself
    is used only if it is on campus and newer than the last one from its source.

    The record is brought up to now first. When PAJ goes quiet the driver's device takes over the
    moment PAJ's last position is too old; its positions from before that are only read here. If
    they were not, the gap would look longer than :data:`~config.thresholds.PLACE_KEPT_FOR` and
    the bus's direction would be lost at every change of source (TC172)."""
    state, tracking = refresh(state, tracking, fix.received_at, campus)
    tracking = heard(tracking, fix.source, fix.received_at)
    old = tracking.fixes.get(fix.source)
    if on_campus(fix.lat, fix.lng) and (old is None or _replaces(fix, old)):
        tracking = replace(tracking, fixes=MappingProxyType({**tracking.fixes, fix.source: fix}))
    return refresh(state, tracking, fix.received_at, campus)


def refresh(state: BusState, tracking: Tracking, now: datetime,
            campus: Campus) -> tuple[BusState, Tracking]:
    """The bus's record as it is at ``now``. Call it on every tick as well as every message: a
    position stops being live without anything coming in. TC172 to TC177.

    Only the position fields and ``last_heard_at`` change. ``status`` and ``on_break_since``
    never do: a tablet that goes quiet during a break is still on a break (TC176).

    With no live position the record says so, and gives no place, direction or next stop. The
    old place is remembered for :data:`~config.thresholds.PLACE_KEPT_FOR` after the last
    position. A new one from within that time carries on from it, even if the message came late;
    after a longer gap, or on another path, the bus is as good as just heard from.
    """
    road = campus.road(state.corridor_id, state.path_variant)
    fix = live_fix(tracking.fixes, now)
    if tracking.path != (state.corridor_id, state.path_variant):
        tracking = replace(tracking, path=(state.corridor_id, state.path_variant), place=Place(),
                           away_at=None, readings=())
    if fix and (tracking.read_at is None or fix.as_of > tracking.read_at):
        tracking = _read(tracking, fix, road, campus)
    state = replace(state, last_heard_at=max(tracking.heard_at.values(), default=None),
                    **_position_fields(fix, tracking.place, road, campus))
    return state, tracking


def _read(tracking: Tracking, fix: Fix, road: Road | None, campus: Campus) -> Tracking:
    """One position, used once: a second look at the same one is not a second reading."""
    if tracking.read_at is not None and fix.as_of - tracking.read_at > PLACE_KEPT_FOR:
        tracking = replace(tracking, place=Place(), away_at=None)
    if road is None:
        return replace(tracking, read_at=fix.as_of)
    on_path = (campus.stops[stop] for stop in road.path)
    place = next_place(tracking.place, road, stop_at(on_path, fix.lat, fix.lng))
    reading = Reading(fix.as_of, fix.lat, fix.lng, place, again=tracking.place == Place())
    start, *_ = (campus.stops[stop] for stop in road.path)
    is_away = distance_m(fix.lat, fix.lng, start.lat, start.lng) > PARKED_WITHIN * start.geofence_radius_m
    return replace(tracking, read_at=fix.as_of, place=place, readings=(*tracking.readings, reading),
                   is_away=is_away, away_at=fix.as_of if is_away else tracking.away_at)


def _position_fields(fix: Fix | None, place: Place, road: Road | None, campus: Campus) -> dict:
    """The record's position fields. A bus with no path (a spare on standby) is at the nearest
    stop within its radius, or at none."""
    fields = dict.fromkeys(("position", "position_source", "at_stop", "next_stop", "direction",
                            "path_index", "segment_left"))
    if fix is None:
        return fields
    if road is None:
        place = Place(stop=stop_at(campus.stops.values(), fix.lat, fix.lng), at_stop=True)
    if place.stop is None:
        return fields
    fields |= {"position": place.stop, "position_source": fix.source, "at_stop": place.at_stop}
    if place.index is not None:
        fields |= {"next_stop": road.next_call(place.index), "direction": road.direction(place.index),
                   "path_index": place.index}
        if not place.at_stop:
            fields["segment_left"] = segment_left(road, place.index, fix, campus)
    return fields


def segment_left(road: Road, index: int, fix: Fix, campus: Campus) -> float:
    """The share of the way from ``index`` to the next position that is still ahead of the bus:
    the distance to the next stop, out of the distances to both. TC173, R13.

    Never below 0 or above 1. It comes from where the bus is, not from how long ago it left, so
    it stays right in a traffic jam.
    """
    behind, ahead = (distance_m(fix.lat, fix.lng, stop.lat, stop.lng)
                     for stop in (campus.stops[road.path[index]], campus.stops[road.path[index + 1]]))
    return ahead / (behind + ahead)
