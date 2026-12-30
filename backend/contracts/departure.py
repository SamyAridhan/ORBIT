"""Departure facts — the contract between the three agents.

Design: docs_modules/01_AGENT_DESIGN.md "Departure facts — the contract between
the three agents". Every time a bus leaves a stop, these facts exist. The Bus
Agent produces :class:`DepartureFacts` (Block 3), the Stop Agent adds its own
part to make a :class:`DepartureSnapshot` (Block 1 Task 6), and the Coordinator
reads the snapshot (Block 4). No agent owns this module, and it is never in
``simulation/``: tests on any one agent fake the others' parts with these shapes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any

from route_map.campus_graph import DIRECTIONS
from route_map.data_file import bus_id_ok

#: Malaysian time, the timetable's: UTC+8 all year, no daylight saving.
CAMPUS_TIME = timezone(timedelta(hours=8))


def on_campus_clock(when: datetime) -> datetime:
    """``when`` as the campus clock shows it. A time with no time zone already is."""
    return when if when.tzinfo is None else when.astimezone(CAMPUS_TIME)


def campus_time(when: datetime) -> datetime:
    """``when`` with the campus time zone on it, so that any two times can be compared. A time
    with no time zone is campus time, as in :func:`on_campus_clock`."""
    return on_campus_clock(when).replace(tzinfo=CAMPUS_TIME)


def make_departure_id(bus_id: str, direction: str, scheduled: datetime, *, extra: bool = False) -> str:
    """The ID of one trip: one leg, by one bus, on one day. Block 3 task 1.

    ``E1-20261223-0730-return``, or ``S1-20261223-0732-outbound-extra`` for a spare's extra
    trip. The same trip always gives the same ID, also after a restart; two different trips
    never share one. Every stop on the leg uses the same ID. It is opaque to everyone else:
    never take it apart, the facts carry the bus, direction and time as their own fields.

    Args:
        bus_id: the bus's ID in the fleet file.
        direction: the leg's direction, one of :data:`~route_map.campus_graph.DIRECTIONS`.
        scheduled: the day and time the leg is **scheduled** to leave its first stop, never
            when it really left: a 7:40 told to leave at 7:35, or running late, is still the
            7:40. An extra trip has no timetable slot, so it is the ``depart_at`` of its
            instruction. Any time zone; the ID uses the campus clock.
        extra: a spare's extra trip.

    Raises:
        ValueError: on a ``bus_id`` with anything but letters, digits and hyphens in it, an
            unknown ``direction``, or a ``scheduled`` that is not a whole minute. Scheduled
            times are whole minutes, so seconds mean an actual time was passed by mistake.
    """
    if not bus_id_ok(bus_id):
        raise ValueError(f"bus_id must be letters, digits and hyphens, got {bus_id!r}")
    if direction not in DIRECTIONS:
        raise ValueError(f"direction must be one of {', '.join(DIRECTIONS)}, got {direction!r}")
    leaves = on_campus_clock(scheduled)
    if leaves.second or leaves.microsecond:
        raise ValueError(f"scheduled must be a whole minute, got {leaves.isoformat()}")
    trip = f"{bus_id}-{leaves:%Y%m%d-%H%M}-{direction}"
    return f"{trip}-extra" if extra else trip


class TurnedAway(Enum):
    """The driver's answer to "Did you have to turn people away at the door?" (D1).

    ``None`` on :attr:`DepartureFacts.turned_people_away` means not asked or no
    answer. ``NO`` and unknown (``NOT_SURE`` / ``None``) must stay distinguishable:
    "not sure" is never "nobody was left".
    """

    YES = "yes"
    NO = "no"
    NOT_SURE = "not_sure"


@dataclass(frozen=True)
class DepartureFacts:
    """What the Bus Agent knows when one bus leaves one stop.

    Attributes:
        departure_id: identifies one trip of one bus, from :func:`make_departure_id`. The
            same at every stop of the trip. An opaque string: nobody parses it.
        bus_id, corridor_id, stop_id: which bus, on which route, left which stop.
        direction: which way the bus was running, ``outbound`` or ``return``
            (:data:`route_map.campus_graph.DIRECTIONS`, the timetable's words). The Bus
            Agent fills it from the leg it is on (Block 3). The Stop Agent records the
            departure only in the book for this stop, route and direction (TC158).
        departed_at: when it left.
        left_full: whether the bus left full: the door counter shows its capacity (seats plus
            standing room) minus a margin or more, or the driver tapped "full". ``None`` =
            ORBIT doesn't know, never "it had room" (tracker 3.19).
        boarded: how many boarded here, from the door counter; 0 when ORBIT saw the bus drive
            past; ``None`` = ORBIT doesn't know (no working counter, say).
        turned_people_away: see :class:`TurnedAway`.

    Raises:
        ValueError: on an empty ``departure_id``, a ``direction`` that is not one of
            :data:`~route_map.campus_graph.DIRECTIONS`, or a negative ``boarded``.
    """

    departure_id: str
    bus_id: str
    corridor_id: str
    stop_id: str
    direction: str
    departed_at: datetime
    left_full: bool | None
    boarded: int | None = None
    turned_people_away: TurnedAway | None = None

    def __post_init__(self) -> None:
        if not self.departure_id:
            raise ValueError("departure_id must be a non-empty string")
        if self.direction not in DIRECTIONS:
            raise ValueError(f"direction must be one of {', '.join(DIRECTIONS)}, got {self.direction!r}")
        if self.boarded is not None and self.boarded < 0:
            raise ValueError(f"boarded must be non-negative, got {self.boarded}")

    def to_dict(self) -> dict[str, Any]:
        """The Bus Agent's part of the contract, for a message or a log."""
        return {
            "departure_id": self.departure_id,
            "bus_id": self.bus_id,
            "corridor_id": self.corridor_id,
            "stop_id": self.stop_id,
            "direction": self.direction,
            "departed_at": self.departed_at.isoformat(),
            "left_full": self.left_full,
            "boarded": self.boarded,
            "turned_people_away": self.turned_people_away.value if self.turned_people_away else None,
        }


@dataclass(frozen=True)
class DepartureSnapshot:
    """One departure as the Stop Agent recorded it: the facts plus its own part.

    Attributes:
        facts: the Bus Agent's :class:`DepartureFacts`.
        waiting_at_departure: how many app users were waiting at that moment —
            counted *before* anyone is marked as boarded. The live count changes
            straight after, so this is the fixed number the Coordinator compares
            with door-counter boardings (Way 1).
        flagged_at_departure: whether that count was flagged as strange. A flagged
            count is never used for the automatic check (N4).
        still_waiting_tokens: the tokens that said "still waiting" against this
            departure. **Only ever grows** — this is the history, not the live
            state. Held as a set so one person tapping twice is one person. Tokens
            stay inside the Stop Agent; :meth:`to_dict` publishes the count only.
    """

    facts: DepartureFacts
    waiting_at_departure: int
    flagged_at_departure: bool = False
    still_waiting_tokens: frozenset[str] = frozenset()

    @property
    def still_waiting_taps(self) -> int:
        """How many people tapped "still waiting" against this departure (Way 2)."""
        return len(self.still_waiting_tokens)

    def to_dict(self) -> dict[str, Any]:
        """The contract's fields, for a message or a log. No tokens."""
        return self.facts.to_dict() | {
            "waiting_at_departure": self.waiting_at_departure,
            "flagged_at_departure": self.flagged_at_departure,
            "still_waiting_taps": self.still_waiting_taps,
        }
