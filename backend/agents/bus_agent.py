"""Bus Agent logic for the ORBIT MAS backend.

Design: docs_modules/01_AGENT_DESIGN.md "Bus Agent" (locked 11 Nov 2026; Samy's Block 3
decisions of 23 Dec 2026, tracker 3.19 to 3.25).
Requirement IDs: docs_modules/14_SYSTEM_REQUIREMENTS.md.

Block 3 state of this module:
  Task 1  — the bus's record: BusStatus, BusState, and starting_state, which builds a bus's
            first record from its fleet record. Shapes only: nothing here reads GPS, picks a
            source or moves a bus between statuses.                                TC141
            The trip ID is contracts.departure.make_departure_id.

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

from contracts.departure import TurnedAway, on_campus_clock
from route_map.fleet import ROLES, Bus

#: Where a position can come from, best first (R3). ``timetable`` is an estimate.
POSITION_SOURCES: tuple[str, ...] = ("paj_gps", "driver_device", "timetable")

#: Where a load can come from, best first (R2).
LOAD_SOURCES: tuple[str, ...] = ("door_counter", "driver_tap", "rider_taps")


class BusStatus(Enum):
    """What a bus is doing (01 Bus Agent "States")."""

    IDLE = "IDLE"              # a scheduled bus at a terminus
    COMMUTING = "COMMUTING"
    BOARDING = "BOARDING"
    HOLDING = "HOLDING"        # at a control point, for spacing only (R9)
    STANDBY = "STANDBY"        # a spare at its waiting spot
    ON_BREAK = "ON_BREAK"
    OFFLINE = "OFFLINE"        # nothing heard from the bus


@dataclass(frozen=True)
class BusState:
    """One bus's record (01 Bus Agent "State"). Build a bus's first one with
    :func:`starting_state`; every change is a new record (``dataclasses.replace``).

    Attributes:
        bus_id, role: from the fleet file; ``role`` is ``scheduled`` or ``spare``.
        corridor_id: the route it runs; ``None`` for a spare on standby.
        path_variant: its path on that route; ``None`` until it is on a leg.
        position: the last stop it passed; ``None`` = don't know.
        position_source: one of :data:`POSITION_SOURCES`; ``None`` when there is no position.
        next_stop: ``None`` = don't know, or none.
        load: people on board; ``None`` = don't know. **May be above ``capacity``**: buses
            get packed and counters are imperfect, so the number is kept as it came.
        load_source: one of :data:`LOAD_SOURCES`; ``None`` when there is no load.
        left_full: whether it left its last stop full; ``None`` = don't know, never "no".
        turned_people_away: the driver's answer; ``None`` = not asked or no answer.
        seats: seats on the bus.
        capacity: seats plus standing room. "Full" means this (tracker 3.23).
        status: see :class:`BusStatus`.
        hold_remaining_s: seconds left of a hold.
        on_break_since: when the break began. Set while ``ON_BREAK``, and only then.
        scheduled_departure: when its leg is scheduled to leave; ``None`` when not on one.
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
    next_stop: str | None
    load: int | None
    load_source: str | None
    left_full: bool | None
    turned_people_away: TurnedAway | None
    seats: int
    capacity: int
    status: BusStatus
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
        name; ``scheduled_departure`` is a campus clock time, ``"07:30:00"``."""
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
            "left_full": self.left_full,
            "status": self.status.name,
            "hold_remaining_s": self.hold_remaining_s,
            "scheduled_departure": f"{on_campus_clock(leaves):%H:%M:%S}" if leaves else None,
        }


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
            or _source_problem("load", s.load, s.load_source, LOAD_SOURCES))


def starting_state(bus: Bus) -> BusState:
    """A bus's record before anything is heard from it. Implements TC141 (R15): any bus in
    the fleet file gets one, scheduled or spare, with no code change.

    What the fleet file says is filled in; everything else is "don't know". The status is
    ``OFFLINE`` until a source says otherwise: ``IDLE`` or ``STANDBY`` would claim the bus is
    at its terminus or waiting spot, and a spare on ``STANDBY`` could be offered a job.
    """
    return BusState(
        bus_id=bus.bus_id,
        role=bus.role,
        corridor_id=bus.corridor_id,
        path_variant=None,
        position=None,
        position_source=None,
        next_stop=None,
        load=None,
        load_source=None,
        left_full=None,
        turned_people_away=None,
        seats=bus.seats,
        capacity=bus.capacity,
        status=BusStatus.OFFLINE,
        hold_remaining_s=0,
        on_break_since=None,
        scheduled_departure=None,
        current_job_id=None,
    )
