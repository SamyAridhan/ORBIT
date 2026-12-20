"""Stop Agent logic for the ORBIT MAS backend (Bus E first).

Design: docs_modules/01_AGENT_DESIGN.md "Stop Agent" (locked 11 Nov 2026).
Requirement IDs: docs_modules/14_SYSTEM_REQUIREMENTS.md.

Block 1 state of this module:
  Task 1  — demand level (display colour only): classify_demand + DemandLevel.   TC101, TC102
  Task 2R — the per-tick state the Stop Agent publishes, built at EVERY level:
            StopState + build_stop_state. (Task 9 "state message" pulled forward
            and merged here.) There is deliberately no "should I report?" gate.   TC101
  Task 3R — CP and Jalan Amal: app signals there count like anywhere else; the
            only special case is that no schedule-based `expected` number is
            produced for them: NO_EXPECTED_STOP_IDS + produces_expected.          TC108

  Task 4  — the waiting count from app signals: one SignalRecord per token in a
            SignalBook (one book per stop + route). expire_signals,
            waiting_count, waiting_app_from_book. Feeds StopState.waiting_app. R1, TC107
  Task 5  — signal types (`initial`, `still_waiting`, `transfer`) as updates to
            that record, the lost-track rule, and the two times on a record:
            apply_signal (add_initial_signal is its `initial` shorthand).  TC103, TC150-152

  Task 6  — after the bus leaves: record_departure (snapshot, then who is assumed
            boarded), the attach rule inside apply_signal (a "still waiting" goes
            against the last FULL departure at or after the person started
            waiting), left_behind_by_departure (the live map), state_from_book,
            prune_departures.                          TC110, TC142, TC143, TC153, TC154

  Task 7  — the strange-count flag, rule layer: is_strange_count (more than 3x
            `expected` AND at least a minimum; no `expected` -> never). Applied
            where the state is built and where a departure is snapshotted. The
            count is kept, never dropped.                                    TC105

  Task 8  — one person, one book at a time: apply_signal_anywhere over a
            collection of books (a signal for a different stop or route moves
            the person), remove_token, books_holding.                 TC109, TC156

Direction of travel (Block 2, Samy's decision of 17 Dec 2026; module 02): one stop
ID per place, the direction comes from the destination the student picked. A book
is one stop, one route and one direction: its key is (stop_id, corridor_id,
direction), direction ``outbound`` / ``return`` (the timetable's words) or ``None``,
direction unknown, which is a book of its own. apply_signal_anywhere asks the route
map's lookup (passed in) for the direction, so a change of destination at the same
stop moves the person between direction books. A departure is recorded only in the
book of its own direction, never in an unknown book. A person in an unknown book is
counted (stop_totals) and gets no ``expected``; nothing else.  TC157, TC158, TC160

The second flagging layer (Isolation Forest) is Block 11. Where the collection of
books lives at run time, and MQTT publishing, are Blocks 5/6.

This module never imports from simulation/ — agents must not know the simulator
exists (AGENTS_BACKEND.md section 4).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from enum import Enum, IntEnum
from types import MappingProxyType
from typing import Any, NamedTuple

from config.thresholds import (
    SIGNAL_EXPIRY,
    STRANGE_COUNT_MINIMUM,
    STRANGE_COUNT_MULTIPLIER,
)
from contracts.departure import DepartureFacts, DepartureSnapshot
from route_map.campus_graph import DIRECTIONS, DirectionLookup

# ---------------------------------------------------------------------------
# Task 1 — demand level (a colour, nothing more)
# ---------------------------------------------------------------------------


class DemandLevel(IntEnum):
    """Demand level of a stop's count, per 01 "Demand level — a colour, nothing more".

    Levels are shown on the dashboard and in the app. They trigger nothing (R1).
    Defined as an ``IntEnum`` so the levels are ordered (``LOW < MEDIUM < HIGH <
    CRITICAL``) for the Block 1 Testing Session's monotonicity property test.
    """

    LOW = 0
    MEDIUM = 1
    HIGH = 2
    CRITICAL = 3


def classify_demand(queue_count: int) -> DemandLevel:
    """Map a count to its display level. Implements Block 1 Task 1 (TC101, TC102).

    Bands per 01 (cut-offs are placeholders)::

        LOW       count < 5          (0-4)
        MEDIUM    5 <= count <= 15
        HIGH      16 <= count <= 30
        CRITICAL  count > 30         (31+)

    Pure ``count -> level``. It does not decide anything — nothing does, on a level.

    Raises:
        ValueError: if ``queue_count`` is negative. A count cannot be below zero;
            surfacing it is preferable to silently bucketing it as LOW.
    """
    if queue_count < 0:
        raise ValueError(f"queue_count must be non-negative, got {queue_count}")
    if queue_count < 5:
        return DemandLevel.LOW
    if queue_count <= 15:
        return DemandLevel.MEDIUM
    if queue_count <= 30:
        return DemandLevel.HIGH
    return DemandLevel.CRITICAL


# ---------------------------------------------------------------------------
# Task 3R — CP and Jalan Amal: counted like anywhere else, but no `expected`
# ---------------------------------------------------------------------------

#: Stops for which the Stop Agent does NOT produce a schedule-based ``expected``
#: number (01 Stop Agent Rule 3; TC108). Seven routes pass through CP; with nobody
#: using the app there ORBIT can't tell who wants which bus, so it doesn't guess.
#: App signals at these stops count exactly like anywhere else (S6) — this set
#: silences nothing. It is also NOT module 02's routing ``INTERCHANGE_NODES`` list
#: (which adds n24 and ktc): that is a routing fact and says nothing about demand.
NO_EXPECTED_STOP_IDS = frozenset({"cp", "jalan_amal"})


def produces_expected(stop_id: str) -> bool:
    """Whether a schedule-based ``expected`` number is produced for ``stop_id``.

    Implements 01 Stop Agent Rule 3 (TC108). Keys off the canonical stop id,
    case-insensitively, so the set stays in one place.
    """
    return stop_id.lower() not in NO_EXPECTED_STOP_IDS


# ---------------------------------------------------------------------------
# Task 7 — the strange-count flag (rule layer): flag, keep, never drop
# ---------------------------------------------------------------------------


def is_strange_count(
    count: int,
    expected: int | None,
    multiplier: int = STRANGE_COUNT_MULTIPLIER,
    minimum: int = STRANGE_COUNT_MINIMUM,
) -> bool:
    """Whether ``count`` looks implausible against ``expected``. Implements Block 1
    Task 7 (TC105; R10) — the first, rule-based flagging layer.

    Flagged when the count is **more than** ``multiplier`` times ``expected`` **and**
    **at least** ``minimum`` people. The floor is there because the multiplier alone
    is noise at small numbers: "expected 1, counted 4" is not strange. Both numbers
    are placeholders from ``config/thresholds.py``.

    With no ``expected`` (CP, Jalan Amal, or no schedule model yet) the rule flags
    nothing — there is nothing to compare with.

    This only answers a question. It never changes, caps or drops the count: a
    flagged count is kept and shown, and whether to believe it is the Coordinator's
    call (it is believed if a driver or door counter agrees — Block 4).

    Raises:
        ValueError: on a negative ``count`` or ``expected``.
    """
    if count < 0:
        raise ValueError(f"count must be non-negative, got {count}")
    if expected is None:
        return False
    if expected < 0:
        raise ValueError(f"expected must be non-negative, got {expected}")
    return count >= minimum and count > multiplier * expected


def _expected_for(stop_id: str, direction: str | None, expected: int | None) -> int | None:
    """The ``expected`` a book may carry: none at CP and Jalan Amal (Rule 3), and none in
    a direction-unknown book (TC160): ORBIT doesn't know which bus they want."""
    return expected if direction is not None and produces_expected(stop_id) else None


def _rule_flag(stop_id: str, direction: str | None, count: int, expected: int | None) -> bool:
    """:func:`is_strange_count` for a book, with :func:`_expected_for` applied first: where
    there is no ``expected`` (CP, Jalan Amal, direction unknown) the rule never flags."""
    return is_strange_count(count, _expected_for(stop_id, direction, expected))


# ---------------------------------------------------------------------------
# Task 2R (+ Task 9) — the state published on every report tick
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class StopState:
    """What one Stop Agent (stop + route) publishes on every report tick.

    Fields per 01 Stop Agent "State" and the 13 Nov ruling that ``left_behind`` is
    kept per departure. Build it with :func:`build_stop_state`, which derives
    ``level`` and ``left_behind`` and applies Rule 3 — don't construct it by hand.

    Attributes:
        stop_id, corridor_id: which stop, for which route.
        direction: which way: ``outbound``, ``return``, or ``None`` for the people at this
            stop whose direction is unknown (TC160).
        waiting_app: students who picked this route here in the app and haven't boarded.
        left_behind: total of ``left_behind_by_departure`` (the overflow trigger's half).
        left_behind_by_departure: ``{departure_id: count}`` — a "still waiting" tap
            attaches to the most recent departure of this route from this stop.
        expected: schedule-based estimate; ``None`` at CP and Jalan Amal, and when the
            direction is unknown. Never a trigger.
        estimated_total: ``waiting_app`` scaled by the learned app share; ``None`` until
            the share is known (R12).
        app_share: learned share of riders here who use the app; ``None`` until learned.
        level: display colour, from the best count available (``estimated_total`` if
            known, otherwise ``waiting_app``).
        flagged: the count looks strange (Task 7). Flagged counts are kept, never dropped.
        last_bus_visit_time: when a bus last departed this stop; ``None`` if never.
    """

    stop_id: str
    corridor_id: str
    direction: str | None
    waiting_app: int
    left_behind: int
    left_behind_by_departure: Mapping[str, int]
    expected: int | None
    estimated_total: int | None
    app_share: float | None
    level: DemandLevel
    flagged: bool
    last_bus_visit_time: datetime | None

    def to_dict(self) -> dict[str, Any]:
        """The state message's ``data`` payload (03 "Stop state" shape).

        ``level`` is serialised by name (``"MEDIUM"``); the by-departure map is a
        plain dict. ``minutes_since_last_bus`` is derived at send time, not here.
        """
        return {
            "stop_id": self.stop_id,
            "corridor_id": self.corridor_id,
            "direction": self.direction,
            "waiting_app": self.waiting_app,
            "left_behind": self.left_behind,
            "left_behind_by_departure": dict(self.left_behind_by_departure),
            "expected": self.expected,
            "estimated_total": self.estimated_total,
            "app_share": self.app_share,
            "level": self.level.name,
            "flagged": self.flagged,
            "last_bus_visit_time": (
                self.last_bus_visit_time.isoformat() if self.last_bus_visit_time else None
            ),
        }


def build_stop_state(
    stop_id: str,
    corridor_id: str,
    waiting_app: int = 0,
    *,
    direction: str | None,
    left_behind_by_departure: Mapping[str, int] | None = None,
    expected: int | None = None,
    estimated_total: int | None = None,
    app_share: float | None = None,
    flagged: bool = False,
    last_bus_visit_time: datetime | None = None,
) -> StopState:
    """Build the per-tick state. Implements Block 1 Task 2R / Task 9 (TC101, TC108).

    Called on every report tick, at every level — there is no condition under which a
    Stop Agent stays silent (01 Stop Agent Rule 1; R1). The level is a by-product of
    the count, never a reason to publish or not.

    - ``level`` = :func:`classify_demand` of the best count available: ``estimated_total``
      once the app share is known, otherwise ``waiting_app`` (01 "Demand level").
    - ``left_behind`` = sum of ``left_behind_by_departure``.
    - Rule 3: for CP and Jalan Amal ``expected`` is forced to ``None`` whatever the
      caller passed — this builder is the one place the Stop Agent produces its state,
      so the rule is enforced here rather than in every caller. The same for a
      ``direction`` of ``None`` (direction unknown, TC160): no ``expected``, so the rule
      layer never flags those people. ``direction`` has no default: every caller says
      which book the state is for.
    - ``flagged`` = the caller's ``flagged`` (another layer already flagged it — the
      Isolation Forest, Block 11) **or** the rule layer, :func:`is_strange_count` of
      ``waiting_app`` against ``expected`` after Rule 3 (Task 7, TC105). The count is
      carried exactly as given, flagged or not.

    Raises:
        ValueError: on a negative ``waiting_app``, ``estimated_total``, ``expected`` or
            per-departure count. Counts cannot be below zero.
    """
    if waiting_app < 0:
        raise ValueError(f"waiting_app must be non-negative, got {waiting_app}")
    if estimated_total is not None and estimated_total < 0:
        raise ValueError(f"estimated_total must be non-negative, got {estimated_total}")

    by_departure = dict(left_behind_by_departure or {})
    for departure_id, count in by_departure.items():
        if count < 0:
            raise ValueError(
                f"left_behind for departure {departure_id!r} must be non-negative, got {count}"
            )

    best_count = estimated_total if estimated_total is not None else waiting_app

    return StopState(
        stop_id=stop_id,
        corridor_id=corridor_id,
        direction=direction,
        waiting_app=waiting_app,
        left_behind=sum(by_departure.values()),
        left_behind_by_departure=MappingProxyType(by_departure),
        expected=_expected_for(stop_id, direction, expected),
        estimated_total=estimated_total,
        app_share=app_share,
        level=classify_demand(best_count),
        flagged=flagged or _rule_flag(stop_id, direction, waiting_app, expected),
        last_bus_visit_time=last_bus_visit_time,
    )


# ---------------------------------------------------------------------------
# Tasks 4 + 5 + 6 — app signals: one record per token, three signal types, the
#                   lost-track rule, two times on a record, and what happens
#                   when a bus leaves
# ---------------------------------------------------------------------------


class SignalStatus(Enum):
    """What ORBIT currently believes about one person (one token) at a stop + route.

    ``WAITING`` and ``LEFT_BEHIND`` both count as waiting — a left-behind person is
    still at the stop and hasn't boarded; ``LEFT_BEHIND`` only adds *which bus* left
    them. ``ASSUMED_BOARDED`` is the one status that does not count. One record per
    token means one token is never counted more than once at a stop and route
    (01 "One phone is one person"; TC150).

    A plain ``Enum`` on purpose (Block 1 Testing Session): members compare only by
    identity, never with ``<`` / ``>`` and never equal to a raw string, so no rule can
    come to depend on how the values happen to sort.
    """

    WAITING = "waiting"
    ASSUMED_BOARDED = "assumed_boarded"
    LEFT_BEHIND = "left_behind"


class SignalType(Enum):
    """The three app signals (01 "One phone is one person"; `demand/signal`).

    ``INITIAL`` — "I'm waiting": a new person, or nothing if ORBIT already has them.
    ``STILL_WAITING`` — "the bus passed and I'm still here": an update about a known
    person. ``TRANSFER`` — "I've arrived here by changing bus": likewise an update;
    the move out of the other book is :func:`apply_signal_anywhere`. Neither update ever adds a second
    person.

    A plain ``Enum``, like :class:`SignalStatus`: an incoming message is parsed with
    ``SignalType(value)`` (Block 5), and members are never ordered or compared with
    raw strings.
    """

    INITIAL = "initial"
    STILL_WAITING = "still_waiting"
    TRANSFER = "transfer"


@dataclass(frozen=True)
class SignalRecord:
    """One person's signal at one stop for one route, keyed by their anonymous token.

    Two times, on purpose (01 Stop Agent "Built shape"):

    - ``started_waiting_at`` — when ORBIT first saw this person waiting. **Never
      refreshed by a tap.** It decides which departures could have left them behind
      (a bus can only have left someone who was already waiting when it left).
    - ``last_heard_at`` — the latest accepted ``still_waiting`` / ``transfer`` (or the
      tap that created or restored the record). **Expiry runs on this one.**

    Attributes:
        token: the app's anonymous token. No name, no student ID (S9).
        destination: the stop they picked, if the app sent one.
        status: see :class:`SignalStatus`.
        left_by_departure: the departure that left them. Set exactly when
            ``status`` is ``LEFT_BEHIND``; ``None`` otherwise.
    """

    token: str
    started_waiting_at: datetime
    last_heard_at: datetime
    destination: str | None = None
    status: SignalStatus = SignalStatus.WAITING
    left_by_departure: str | None = None


def _empty_mapping() -> Mapping[str, Any]:
    return MappingProxyType({})


@dataclass(frozen=True)
class SignalBook:
    """Everything one Stop Agent (one stop, one route, one direction) remembers. Immutable.

    Attributes:
        stop_id, corridor_id: which stop, for which route.
        direction: ``outbound`` or ``return`` (:data:`~route_map.campus_graph.DIRECTIONS`),
            or ``None``: the book of the people here whose direction is unknown (no
            destination, or one that lies ahead on no path of this route from here).
            Such a book never records a departure, so it never confirms an overflow
            (TC160).
        records: read-only ``token -> SignalRecord``. The live state: who is here.
        departures: read-only ``departure_id -> DepartureSnapshot``. A short history
            of recent departures — what the attach rule looks through, and where the
            per-departure "still waiting" history is kept (it only grows).
        last_departure_at: when a bus of this route last left this stop; ``None``
            until one has. Kept apart from ``departures`` so pruning the history
            doesn't forget it.

    Every operation below returns a new book and leaves its input untouched, so the
    functions are pure: time is passed in, nothing is read from a clock or from
    ``simulation/``.
    """

    stop_id: str
    corridor_id: str
    direction: str | None
    records: Mapping[str, SignalRecord]
    departures: Mapping[str, DepartureSnapshot] = field(default_factory=_empty_mapping)
    last_departure_at: datetime | None = None


def new_signal_book(stop_id: str, corridor_id: str, direction: str | None) -> SignalBook:
    """An empty book for ``stop_id`` on route ``corridor_id`` going ``direction``
    (``None``: direction unknown). No default: every caller says which book.

    Raises:
        ValueError: on a direction that is neither ``None`` nor one of
            :data:`~route_map.campus_graph.DIRECTIONS`.
    """
    if direction is not None and direction not in DIRECTIONS:
        raise ValueError(f"direction must be None or one of {', '.join(DIRECTIONS)}, got {direction!r}")
    return SignalBook(stop_id=stop_id, corridor_id=corridor_id, direction=direction,
                      records=MappingProxyType({}))


def _with_record(book: SignalBook, record: SignalRecord) -> SignalBook:
    records = dict(book.records)
    records[record.token] = record
    return replace(book, records=MappingProxyType(records))


def _last_full_departure_since(
    book: SignalBook, started_waiting_at: datetime
) -> DepartureSnapshot | None:
    """The most recent departure that left full at or after ``started_waiting_at``.

    The attach rule (01 "Who was left behind — the record"). A bus with room is
    never a candidate, and neither is a bus that left before the person started
    waiting. On equal times the later-recorded departure wins.
    """
    best: DepartureSnapshot | None = None
    for snapshot in book.departures.values():
        facts = snapshot.facts
        if not facts.left_full or facts.departed_at < started_waiting_at:
            continue
        if best is None or facts.departed_at >= best.facts.departed_at:
            best = snapshot
    return best


def apply_signal(
    book: SignalBook,
    token: str,
    signal_type: SignalType,
    now: datetime,
    destination: str | None = None,
) -> SignalBook:
    """Apply one app signal to the book. Implements Block 1 Tasks 4, 5 and 6.

    Who the person is afterwards (Task 5; 01 "One phone is one person"):

    - **Unknown token** (never seen, or expired): any signal type creates one
      ``WAITING`` record with both times = ``now`` (TC151).
    - **Known, ``ASSUMED_BOARDED``:** any signal type *restores* the person — "any
      tap from a person ORBIT has lost track of puts them back, as one person"
      (TC152, TC142). ``started_waiting_at`` is kept; ``last_heard_at`` = ``now``.
    - **Known, ``WAITING`` or ``LEFT_BEHIND``:** `initial` changes **nothing** — not
      the status, not either clock (TC103). `still_waiting` and `transfer` refresh
      ``last_heard_at``.

    Whether a bus left them (Task 6; the attach rule): a tap that says "I am still
    here after a bus" — every `still_waiting`, and an `initial` that restores an
    ``ASSUMED_BOARDED`` person ("exactly like a still waiting") — is recorded against
    the most recent departure that left **full** at or after ``started_waiting_at``.
    The person becomes ``LEFT_BEHIND`` by that departure and is added to that
    departure's tap history, once. If no departure qualifies the tap confirms
    nothing: they simply stay in the waiting count (TC143, TC154), and an existing
    attachment is left as it is. `transfer` and a first `initial` never attach.

    A ``destination`` given on a create or restore is stored; on a refresh it
    replaces the stored one if given. Never adds a second record for a token.

    Raises:
        ValueError: on an empty token.
    """
    if not token:
        raise ValueError("token must be a non-empty string")

    existing = book.records.get(token)

    if existing is None:
        record = SignalRecord(
            token=token, started_waiting_at=now, last_heard_at=now, destination=destination
        )
        says_still_here = signal_type is SignalType.STILL_WAITING
    elif existing.status is SignalStatus.ASSUMED_BOARDED:
        record = replace(
            existing,
            status=SignalStatus.WAITING,
            last_heard_at=now,
            left_by_departure=None,
            destination=destination if destination is not None else existing.destination,
        )
        says_still_here = signal_type is not SignalType.TRANSFER
    elif signal_type is SignalType.INITIAL:
        return book
    else:
        record = replace(
            existing,
            last_heard_at=now,
            destination=destination if destination is not None else existing.destination,
        )
        says_still_here = signal_type is SignalType.STILL_WAITING

    if says_still_here:
        snapshot = _last_full_departure_since(book, record.started_waiting_at)
        if snapshot is not None:
            departure_id = snapshot.facts.departure_id
            record = replace(
                record, status=SignalStatus.LEFT_BEHIND, left_by_departure=departure_id
            )
            departures = dict(book.departures)
            departures[departure_id] = replace(
                snapshot, still_waiting_tokens=snapshot.still_waiting_tokens | {token}
            )
            book = replace(book, departures=MappingProxyType(departures))

    return _with_record(book, record)


def add_initial_signal(
    book: SignalBook, token: str, now: datetime, destination: str | None = None
) -> SignalBook:
    """Record an ``initial`` ("I'm waiting") signal. Shorthand for :func:`apply_signal`."""
    return apply_signal(book, token, SignalType.INITIAL, now, destination)


def record_departure(
    book: SignalBook,
    facts: DepartureFacts,
    flagged: bool = False,
    *,
    expected: int | None = None,
) -> SignalBook:
    """A bus of this route has left this stop going one way. Implements Block 1 Task 6
    (TC110) and direction of travel (TC158).

    In this order:

    1. **Snapshot.** ``waiting_at_departure`` = everyone who hadn't boarded and was
       already waiting when the bus left (``started_waiting_at <= departed_at``),
       counted *before* anyone is marked. ``flagged_at_departure`` = the caller's
       ``flagged`` (another layer) **or** the rule layer applied to that same count
       against ``expected`` (:func:`is_strange_count`, after Rule 3). A flagged
       count is still recorded in full — the Coordinator just won't use it for the
       automatic check (N4). The tap history starts empty.
    2. **Who is assumed to have boarded** — only among those same people; someone
       who starts waiting after the bus has gone is untouched.
       - ``facts.boarded is None`` (no door counter): all of them. No answer = boarded.
       - ``facts.boarded`` given: only that many, the longest-waiting first (ties by
         token, so it is deterministic). The rest stay as they were. The counter
         also counts riders without the app, so this can only under-count who was
         left, never over-count.
       Marked at the departure, no grace period: a later tap restores anyone.

    A departure id already in the book is ignored (the book is returned unchanged),
    so a repeated departure message cannot mark more people as boarded.

    The facts must match the book: stop, route **and direction**. An E2 going home
    that leaves CP full is recorded in CP's ``return`` book, never in its ``outbound``
    one (TC158), and never in a direction-unknown book: ``facts.direction`` is always
    a direction, so the unknown book's ``None`` never matches (TC160).

    Raises:
        ValueError: if ``facts`` is for a different stop, route or direction than this
            book (a direction-unknown book refuses every departure).
    """
    if (facts.stop_id, facts.corridor_id, facts.direction) != book_key(book):
        raise ValueError(
            f"departure {facts.departure_id!r} is for "
            f"{facts.stop_id}/{facts.corridor_id}/{facts.direction}, not this book "
            f"({book.stop_id}/{book.corridor_id}/{book.direction or 'direction unknown'})"
        )
    if facts.departure_id in book.departures:
        return book

    present = sorted(
        (
            r
            for r in book.records.values()
            if r.status is not SignalStatus.ASSUMED_BOARDED
            and r.started_waiting_at <= facts.departed_at
        ),
        key=lambda r: (r.started_waiting_at, r.token),
    )
    boarding = present if facts.boarded is None else present[: facts.boarded]

    records = dict(book.records)
    for r in boarding:
        records[r.token] = replace(
            r, status=SignalStatus.ASSUMED_BOARDED, left_by_departure=None
        )

    departures = dict(book.departures)
    departures[facts.departure_id] = DepartureSnapshot(
        facts=facts,
        waiting_at_departure=len(present),
        flagged_at_departure=flagged or _rule_flag(book.stop_id, book.direction, len(present), expected),
    )

    last = book.last_departure_at
    return replace(
        book,
        records=MappingProxyType(records),
        departures=MappingProxyType(departures),
        last_departure_at=facts.departed_at if last is None else max(last, facts.departed_at),
    )


def expire_signals(
    book: SignalBook, now: datetime, expiry: timedelta = SIGNAL_EXPIRY
) -> SignalBook:
    """Drop every record last heard from ``expiry`` or more before ``now``.

    Implements 01 "When a signal stops counting — the signal gets too old". Runs on
    ``last_heard_at``, so a `still_waiting` keeps a person alive and a repeat
    `initial` does not (it never touches the clock). ``expiry`` defaults to the one
    30-minute placeholder in ``config/thresholds.py``, which is also the
    one-signal-per-token window: after it, a new `initial` is a fresh person. A
    record exactly ``expiry`` old is dropped. Applies to every status. The
    departure history is not touched — see :func:`prune_departures`.
    """
    kept = {t: r for t, r in book.records.items() if now - r.last_heard_at < expiry}
    if len(kept) == len(book.records):
        return book
    return replace(book, records=MappingProxyType(kept))


def prune_departures(
    book: SignalBook, now: datetime, keep: timedelta = SIGNAL_EXPIRY
) -> SignalBook:
    """Forget departures that left ``keep`` or more before ``now``.

    The history only has to reach back as far as a tap can still attach, and the
    30-minute placeholder is the natural bound. A person already attached to a
    forgotten departure keeps that attachment. ``last_departure_at`` is kept.
    """
    kept = {
        d: s for d, s in book.departures.items() if now - s.facts.departed_at < keep
    }
    if len(kept) == len(book.departures):
        return book
    return replace(book, departures=MappingProxyType(kept))


def waiting_count(book: SignalBook) -> int:
    """How many people the book holds who haven't boarded: every status except
    ``ASSUMED_BOARDED``. A left-behind person is still waiting. One per token."""
    return sum(1 for r in book.records.values() if r.status is not SignalStatus.ASSUMED_BOARDED)


def left_behind_by_departure(book: SignalBook) -> dict[str, int]:
    """The live map: people **currently** left behind, grouped by the bus that left them.

    Each person has at most one attachment (the last full bus that left them), so
    the sum of this map is a number of people and nobody is counted twice. The
    history — how many tapped against each departure, which only grows — is in the
    snapshots (``book.departures``), not here.
    """
    live: dict[str, int] = {}
    for r in book.records.values():
        if r.status is SignalStatus.LEFT_BEHIND and r.left_by_departure is not None:
            live[r.left_by_departure] = live.get(r.left_by_departure, 0) + 1
    return live


def waiting_app_from_book(
    book: SignalBook, now: datetime, expiry: timedelta = SIGNAL_EXPIRY
) -> int:
    """The ``waiting_app`` number for a report tick: expire stale signals, then count.

    It does not change the caller's book — call :func:`expire_signals` and keep the
    result if the stale records should go.
    """
    return waiting_count(expire_signals(book, now, expiry))


def state_from_book(
    book: SignalBook,
    now: datetime,
    *,
    expected: int | None = None,
    estimated_total: int | None = None,
    app_share: float | None = None,
    flagged: bool = False,
    expiry: timedelta = SIGNAL_EXPIRY,
) -> StopState:
    """The per-tick :class:`StopState` straight from a book (R1).

    ``waiting_app`` and ``left_behind_by_departure`` come from the records still
    alive at ``now``; ``last_bus_visit_time`` from the book. Like
    :func:`waiting_app_from_book`, it reads without changing the caller's book.
    """
    alive = expire_signals(book, now, expiry)
    return build_stop_state(
        book.stop_id,
        book.corridor_id,
        direction=book.direction,
        waiting_app=waiting_count(alive),
        left_behind_by_departure=left_behind_by_departure(alive),
        expected=expected,
        estimated_total=estimated_total,
        app_share=app_share,
        flagged=flagged,
        last_bus_visit_time=book.last_departure_at,
    )


# ---------------------------------------------------------------------------
# Task 8 — one person, one book at a time
# ---------------------------------------------------------------------------

#: A book's key in a collection: ``(stop_id, corridor_id, direction)``; ``direction`` is
#: ``None`` for the direction-unknown book.
BookKey = tuple[str, str, str | None]


def book_key(book: SignalBook) -> BookKey:
    """The key a book is filed under: ``(stop_id, corridor_id, direction)``."""
    return (book.stop_id, book.corridor_id, book.direction)


def remove_token(book: SignalBook, token: str) -> SignalBook:
    """The book without ``token``'s record. Unchanged (same object) if it has none.

    A new way out of a book besides expiry, used when a person moves. The departure
    snapshots are not touched: a left-behind already recorded against a bus stays in
    that bus's history. The live map loses the person, which is right — they are no
    longer at this stop for this route.
    """
    if token not in book.records:
        return book
    records = dict(book.records)
    del records[token]
    return replace(book, records=MappingProxyType(records))


def books_holding(books: Mapping[BookKey, SignalBook], token: str) -> list[BookKey]:
    """Which books hold a record for ``token``. With the Task 8 rule kept, at most one.

    A linear scan over the books. Fine at this size; a ``token -> book`` index is
    Block 5's choice if it is ever needed.
    """
    return [key for key, book in books.items() if token in book.records]


def _destination_here(
    books: Mapping[BookKey, SignalBook], stop_id: str, corridor_id: str, token: str
) -> str | None:
    """The destination ``token``'s record holds at this stop and route, in any direction
    book; ``None`` if they have no record here, or it has no destination."""
    for book in books.values():
        record = book.records.get(token)
        if record is not None and (book.stop_id, book.corridor_id) == (stop_id, corridor_id):
            return record.destination
    return None


def apply_signal_anywhere(
    books: Mapping[BookKey, SignalBook],
    stop_id: str,
    corridor_id: str,
    token: str,
    signal_type: SignalType,
    now: datetime,
    destination: str | None = None,
    *,
    direction_of: DirectionLookup,
) -> Mapping[BookKey, SignalBook]:
    """Apply one app signal where every book is visible. Implements Block 1 Task 8 and
    direction of travel (TC157, TC160).

    The rule (01 "One person, one book at a time"): a token is in at most one book at
    any moment — one stop, one route, one direction, direction unknown included — and a
    signal for a different book **moves** the person, in one step:

    - out of every other book that holds the token (:func:`remove_token`; that book's
      departure history is untouched), then
    - into the target book through :func:`apply_signal` — where, having no record
      there, they get one ``WAITING`` record with both times = ``now``. They started
      waiting *there* now, so no bus that left the new stop earlier can be blamed.

    The target book's direction comes from ``direction_of`` (the route map's lookup,
    :func:`route_map.campus_graph.direction_finder`), asked with the signal's
    ``destination`` — or, when the signal carries none, the destination the person's
    record at this stop and route already holds, so a "still waiting" without a
    destination keeps them where they are. A person who picks a new destination at the
    same stop moves to that direction's book with a fresh record (CP: T02 -> KDOJ is
    outbound -> return). Direction unknown is a book of its own; a later destination
    that gives a direction moves the person out of it (TC160).

    That covers a change of bus (`transfer` on reaching CP: out of Bus C at K9/10,
    into Bus E at CP — TC109) and a change of mind (an `initial` for another route at
    the same stop — TC156). For the same book this is exactly :func:`apply_signal`. A
    target book not yet in the collection is created.

    If the input already holds the token in more than one book, the result holds it
    in the target only — the rule is restored, not assumed.

    Pure: returns a new read-only mapping; the input mapping and its books are not
    changed, and books the signal doesn't touch are passed through as the same objects.

    Raises:
        ValueError: on an empty token, a book filed under a key that isn't its own
            ``(stop_id, corridor_id, direction)``, a direction from ``direction_of``
            that is neither ``None`` nor a direction, or one ``direction_of`` refuses
            (both directions fit: never picked silently).
    """
    if not token:
        raise ValueError("token must be a non-empty string")
    for key, book in books.items():
        if key != book_key(book):
            raise ValueError(f"book for {book_key(book)} is filed under {key}")
    if destination is None:
        destination = _destination_here(books, stop_id, corridor_id, token)
    target: BookKey = (stop_id, corridor_id, direction_of(corridor_id, stop_id, destination))

    result = {key: book if key == target else remove_token(book, token)
              for key, book in books.items()}
    target_book = result.get(target)
    if target_book is None:
        target_book = new_signal_book(*target)
    result[target] = apply_signal(target_book, token, signal_type, now, destination)
    return MappingProxyType(result)


# ---------------------------------------------------------------------------
# Direction of travel — the stop's numbers, direction unknown included (TC160)
# ---------------------------------------------------------------------------


class StopTotals(NamedTuple):
    """Everyone waiting at one stop, and how many of them are direction unknown: *"CP:
    12 waiting (1 direction unknown)"* is ``StopTotals(waiting=12, direction_unknown=1)``."""

    waiting: int
    direction_unknown: int


def stop_totals(
    books: Mapping[BookKey, SignalBook],
    stop_id: str,
    now: datetime,
    *,
    corridor_id: str | None = None,
    expiry: timedelta = SIGNAL_EXPIRY,
) -> StopTotals:
    """The stop's numbers across its books (TC160): everyone waiting at ``stop_id``, on
    ``corridor_id`` or on every route, every direction book and the unknown one; and how
    many of them are in an unknown book. A person whose direction is unknown is counted
    here, like anyone else. Reads without changing the books (stale signals don't count,
    as in :func:`waiting_app_from_book`)."""
    waiting = unknown = 0
    for book in books.values():
        if book.stop_id != stop_id or corridor_id not in (None, book.corridor_id):
            continue
        count = waiting_app_from_book(book, now, expiry)
        waiting += count
        if book.direction is None:
            unknown += count
    return StopTotals(waiting, unknown)
