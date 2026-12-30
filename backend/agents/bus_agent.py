"""Bus Agent logic for the ORBIT MAS backend.

Design: docs_modules/01_AGENT_DESIGN.md "Bus Agent" (locked 11 Nov 2026; Samy's Block 3
decisions of 23 Dec 2026, tracker 3.19 to 3.25).
Requirement IDs: docs_modules/14_SYSTEM_REQUIREMENTS.md.

Block 3 state of this module:
  Task 1  — the bus's record: BusStatus, BusState, and starting_state, which builds a bus's
            first record from its fleet record. Shapes only.                       TC141
            The trip ID is contracts.departure.make_departure_id.
  Task 2  — where the bus is on its path, from GPS: the fields are here, and arrival_minutes,
            which times a bus between two stops (TC173). What fills them in, from the
            position messages, is agents/bus_tracking.py.                  TC172 to TC177
  Task 3  — a place the timetable estimates may be in the record, and can never look like a
            departure. The estimate, and the wait of a parked bus, are agents/bus_timetable.py.
  Task 4  — how full the bus is, and whether its door counter is broken: the fields are here. What
            fills them in is agents/bus_load.py.                          TC130, TC163
  Task 5  — when the bus has left a stop, on which trip, and whether it was full: left_full is set by
            agents/bus_departures.py, which makes the DepartureFacts.     TC166, TC191

**What a bus is doing, and whether ORBIT can hear it, are two facts** (01, 23 Dec 2026).
``status`` is what it was last known to be doing; :func:`not_heard_from` works out the other
from ``last_heard_at``. So a tablet that goes quiet during a break is still on a break (TC176).

**"Don't know" is a real answer** (Samy, 23 Dec 2026): ``None`` in this record always means
"ORBIT doesn't know", or "doesn't apply" where a field says so. It is never read as "no" or 0.

This module never imports from simulation/ — agents must not know the simulator
exists (AGENTS_BACKEND.md section 4).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any

from config.thresholds import POSITION_LIVE_FOR
from contracts.departure import TurnedAway, campus_time, on_campus_clock
from route_map.campus import Campus, Road
from route_map.campus_graph import DIRECTIONS
from route_map.fleet import ROLES, Bus

#: Where a position can come from, best first (R3). ``timetable`` is an estimate.
POSITION_SOURCES: tuple[str, ...] = ("paj_gps", "driver_device", "timetable")

#: Where a load can come from, best first (R2).
LOAD_SOURCES: tuple[str, ...] = ("door_counter", "driver_tap", "rider_taps")

#: What can be wrong with a door counter (TC163): not heard from, or numbers that can't be true.
COUNTER_FAULTS: tuple[str, ...] = ("silent", "impossible")


class BusStatus(Enum):
    """What a bus is doing (01 Bus Agent "States"). "Offline" is not here: whether ORBIT can
    hear a bus is a separate fact (:func:`not_heard_from`)."""

    IDLE = "IDLE"              # a scheduled bus at a terminus
    COMMUTING = "COMMUTING"
    BOARDING = "BOARDING"
    HOLDING = "HOLDING"        # at a control point, for spacing only (R9)
    STANDBY = "STANDBY"        # a spare at its waiting spot
    ON_BREAK = "ON_BREAK"


@dataclass(frozen=True)
class BusState:
    """One bus's record (01 Bus Agent "State"). Build a bus's first one with
    :func:`starting_state`; every change is a new record (``dataclasses.replace``).

    Attributes:
        bus_id, role: from the fleet file; ``role`` is ``scheduled`` or ``spare``.
        corridor_id: the route it runs; ``None`` for a spare on standby.
        path_variant: its path on that route; ``None`` until it is on a leg.
        position: the last stop it passed on the road, whether or not it calls there;
            ``None`` = don't know.
        position_source: one of :data:`POSITION_SOURCES`; ``None`` when there is no position.
        at_stop: ``True`` while the readings are in the circle of ``position``, ``False`` once
            they are not; ``None`` when there is no position, and always when the position is the
            timetable's estimate (tracker 3.20). **This going to ``False`` is not a departure**:
            a bus parked 60 m from the stop's pin does it again and again. When a bus has left is
            worked out in agents/bus_departures.py.
        next_stop: the next stop it calls at; ``None`` = don't know, or none.
        direction: ``outbound`` or ``return`` (:data:`~route_map.campus_graph.DIRECTIONS`);
            ``None`` = don't know.
        path_index: its place on its path, the index of ``position``. Most stops are passed
            twice a cycle, so the stop alone doesn't say. Known exactly when ``direction`` is.
        segment_left: between two stops, the share (0 to 1) of the way from ``position`` to the
            stop after it on the road that is still ahead; ``None`` at a stop, or don't know.
        last_heard_at: when ORBIT last heard from the bus, from any source; ``None`` = never.
        load: people on board; ``None`` = don't know. **May be above ``capacity``**: buses
            get packed and counters are imperfect, so the number is kept as it came.
            A tap is a rough level in people; ``load_source`` tells it from a count.
        load_source: one of :data:`LOAD_SOURCES`; ``None`` when there is no load.
        counter_fault: why its door counter is broken, one of :data:`COUNTER_FAULTS`, for the
            manager; ``None`` = as far as ORBIT knows it is not, or the bus has none. A broken
            counter is never the ``load_source``.
        counter_fault_since: from when its numbers are no good: the last message of a silent
            counter (or when ORBIT began to listen, if there was none), the first impossible one.
        left_full: whether it left its last stop full, as far as ORBIT noticed it leaving;
            ``None`` = don't know, never "no".
        turned_people_away: the driver's answer; ``None`` = not asked or no answer.
        seats: seats on the bus.
        capacity: seats plus standing room. "Full" means this (tracker 3.23).
        status: what it was last known to be doing (:class:`BusStatus`); ``None`` = never
            heard from.
        hold_remaining_s: seconds left of a hold.
        on_break_since: when the break began. Set while ``ON_BREAK``, and only then.
        scheduled_departure: when the leg it is waiting for, or is on, is scheduled to leave;
            ``None`` when there is none.
        current_job_id: a spare's extra trip; ``None`` when it has none.

    Raises:
        ValueError: on a record that can't be true (see :func:`_problem`).
    """

    bus_id: str
    role: str
    corridor_id: str | None
    path_variant: str | None
    position: str | None
    position_source: str | None
    at_stop: bool | None
    next_stop: str | None
    direction: str | None
    path_index: int | None
    segment_left: float | None
    last_heard_at: datetime | None
    load: int | None
    load_source: str | None
    counter_fault: str | None
    counter_fault_since: datetime | None
    left_full: bool | None
    turned_people_away: TurnedAway | None
    seats: int
    capacity: int
    status: BusStatus | None
    hold_remaining_s: int
    on_break_since: datetime | None
    scheduled_departure: datetime | None
    current_job_id: str | None

    def __post_init__(self) -> None:
        problem = _problem(self)
        if problem:
            raise ValueError(f"bus {self.bus_id!r}: {problem}")

    def to_dict(self) -> dict[str, Any]:
        """The state message's ``data`` payload (03 "Bus state" shape). ``status`` goes by
        name; ``scheduled_departure`` is a campus clock time, ``"07:30:00"``; the other three
        times are ``"2026-11-16T07:29:50+08:00"``."""
        leaves = self.scheduled_departure
        return {
            "bus_id": self.bus_id,
            "role": self.role,
            "corridor_id": self.corridor_id,
            "path_variant": self.path_variant,
            "position": self.position,
            "position_source": self.position_source,
            "next_stop": self.next_stop,
            "load": self.load,
            "seats": self.seats,
            "capacity": self.capacity,
            "load_source": self.load_source,
            "counter_fault": self.counter_fault,
            "counter_fault_since": _iso(self.counter_fault_since),
            "left_full": self.left_full,
            "status": self.status.name if self.status else None,
            "hold_remaining_s": self.hold_remaining_s,
            "on_break_since": _iso(self.on_break_since),
            "direction": self.direction,
            "last_heard_at": _iso(self.last_heard_at),
            "scheduled_departure": f"{on_campus_clock(leaves):%H:%M:%S}" if leaves else None,
        }


def _iso(when: datetime | None) -> str | None:
    """A time as the messages carry it: campus time, to the second."""
    return campus_time(when).isoformat(timespec="seconds") if when else None


def _source_problem(what: str, value: object, source: str | None, sources: tuple[str, ...]) -> str | None:
    """A value and its source come together, and the source is a known one."""
    match value, source:
        case None, None:
            return None
        case (None, _) | (_, None):
            return f"{what} {value!r} with {what}_source {source!r}: both or neither"
    if source not in sources:
        return f"{what}_source {source!r} is not one of {', '.join(sources)}"
    return None


def _counter_problem(s: BusState) -> str | None:
    """A broken counter has a reason and a time, and gives no load (TC163)."""
    match s:
        case BusState(counter_fault=None, counter_fault_since=None):
            return None
        case BusState(counter_fault=None) | BusState(counter_fault_since=None):
            return (f"counter_fault {s.counter_fault!r} with counter_fault_since "
                    f"{s.counter_fault_since}: both or neither")
        case BusState(load_source="door_counter"):
            return "a broken door counter gives no load"
    if s.counter_fault not in COUNTER_FAULTS:
        return f"counter_fault {s.counter_fault!r} is not one of {', '.join(COUNTER_FAULTS)}"
    return None


def _place_problem(s: BusState) -> str | None:
    """Position, direction and place on the path have to agree with each other."""
    if s.direction not in (None, *DIRECTIONS):
        return f"direction {s.direction!r} is not one of {', '.join(DIRECTIONS)}"
    match s:
        case BusState(position_source="timetable", at_stop=bool()):
            return f"at_stop {s.at_stop} on a timetable estimate, which must never look like a departure"
        case BusState(position_source="timetable"):
            pass
        case BusState(position=None, at_stop=bool()) | BusState(position=str(), at_stop=None):
            return f"position {s.position!r} with at_stop {s.at_stop}: both or neither"
    match s:
        case BusState(direction=str(), path_index=None) | BusState(direction=None, path_index=int()):
            return f"direction {s.direction!r} with path_index {s.path_index}: both or neither"
        case BusState(path_index=int(), position=None) | BusState(path_index=int(), path_variant=None):
            return f"path_index {s.path_index} needs a position and a path_variant"
        case BusState(segment_left=float(), path_index=None) | BusState(segment_left=float(), at_stop=True):
            return "segment_left is only for a bus between two stops of its path"
        case BusState(path_index=int(), at_stop=False, segment_left=None):
            return "a bus between two stops of its path needs segment_left"
    if s.segment_left is not None and not 0 <= s.segment_left <= 1:
        return f"segment_left {s.segment_left} is not from 0 to 1"
    return None


def _problem(s: BusState) -> str | None:
    """The first thing that can't be true about a record, or ``None``. A load above capacity
    is possible, so it is not here."""
    if s.role not in ROLES:
        return f"role {s.role!r} is not one of {', '.join(ROLES)}"
    match s:
        case BusState(role="scheduled", corridor_id=None):
            return "a scheduled bus has a route"
        case BusState(role="scheduled", status=BusStatus.STANDBY):
            return "only a spare is on standby"
        case BusState(role="scheduled", current_job_id=str()):
            return "only a spare has an extra trip"
        case BusState(status=BusStatus.ON_BREAK, on_break_since=None):
            return "on a break, but on_break_since is not set"
        case BusState(status=BusStatus.ON_BREAK):
            pass
        case BusState(on_break_since=datetime()):
            return "on_break_since is set, but the bus is not on a break"
    if s.load is not None and s.load < 0:
        return f"load must be non-negative, got {s.load}"
    if s.hold_remaining_s < 0:
        return f"hold_remaining_s must be non-negative, got {s.hold_remaining_s}"
    return (_source_problem("position", s.position, s.position_source, POSITION_SOURCES)
            or _place_problem(s)
            or _source_problem("load", s.load, s.load_source, LOAD_SOURCES)
            or _counter_problem(s))


def starting_state(bus: Bus) -> BusState:
    """A bus's record before anything is heard from it. Implements TC141 (R15): any bus in
    the fleet file gets one, scheduled or spare, with no code change.

    What the fleet file says is filled in; everything else is "don't know", the status too:
    ``IDLE`` or ``STANDBY`` would claim the bus is at its terminus or waiting spot, and a spare
    on ``STANDBY`` could be offered a job.
    """
    return BusState(
        bus_id=bus.bus_id,
        role=bus.role,
        corridor_id=bus.corridor_id,
        path_variant=None,
        position=None,
        position_source=None,
        at_stop=None,
        next_stop=None,
        direction=None,
        path_index=None,
        segment_left=None,
        last_heard_at=None,
        load=None,
        load_source=None,
        counter_fault=None,
        counter_fault_since=None,
        left_full=None,
        turned_people_away=None,
        seats=bus.seats,
        capacity=bus.capacity,
        status=None,
        hold_remaining_s=0,
        on_break_since=None,
        scheduled_departure=None,
        current_job_id=None,
    )


def not_heard_from(last_heard_at: datetime | None, now: datetime) -> bool:
    """Whether a bus, or one of its sources, has been quiet for longer than a position stays
    live (:data:`~config.thresholds.POSITION_LIVE_FOR`), or was never heard from. TC176.

    Give it ``BusState.last_heard_at`` for the bus, or one source's time from
    ``bus_tracking.Tracking.heard_at``: with a live PAJ tracker and a dead tablet ORBIT knows
    where the bus is, but can't reach the driver.
    """
    return last_heard_at is None or campus_time(now) - campus_time(last_heard_at) > POSITION_LIVE_FOR


def road_ahead(state: BusState, road: Road) -> tuple[float, int]:
    """Where a bus that knows its place drives on from: the minutes to a position on its path, and
    that position. At a stop: 0, and the one it is at. Between two: what is left of the segment,
    and the one ahead. TC173."""
    if state.segment_left is None:
        return 0, state.path_index
    return state.segment_left * road.minutes(state.path_index), state.path_index + 1


def arrival_minutes(state: BusState, campus: Campus, target: str,
                    direction: str | None = None) -> float | None:
    """Minutes of plain driving time until the bus reaches ``target``, wherever it is on its
    path. TC173, TC175, R13. The wait of a bus that is early for its next trip is not in it:
    that is :func:`agents.bus_timetable.arrival`, which is what a student is told.

    At a stop, that is :meth:`Road.eta` from there. Once the bus has left it, it is what is left
    of the segment it is on, plus :meth:`Road.eta` from the next position. So a stop it has just
    left is not "0 min away", and halfway from KTC A to T02 (4 min), T02 is 2 min away.

    Args:
        state: the bus's record.
        campus: the paths. The state's own is looked up here, so it can't be another bus's.
        target: the stop.
        direction: the way the student is going, as in ``get_eta``.

    Returns ``None``, never a guess, when there is no live position or the direction is not
    known, and whenever ``get_eta`` does: the bus does not call there, or not again before the
    end of its cycle. The caller adds any hold (Block 10).
    """
    match state:
        case BusState(path_index=None) | BusState(position_source="timetable"):
            return None
    road = campus.road(state.corridor_id, state.path_variant)
    partial, first = road_ahead(state, road)
    onwards = road.eta(first, target, direction)
    return None if onwards is None else partial + onwards
