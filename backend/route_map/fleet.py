"""The fleet and the spare pool, loaded from a data file. Implements Block 2 Task 6; R15, TC141.

The fleet is data, not code (module 02, "Data files"): ``config/fleet.json``. Adding a bus is
adding a record there (TC141). Every bus has a ``bus_id``, a ``role`` (``scheduled`` or
``spare``), its seats (``seats_default`` unless it gives its own ``seats``), its capacity, seats
plus standing room (``capacity_default`` unless it gives its own ``capacity``; "full" means this,
Samy, 23 Dec 2026) and ``has_door_counter``. A scheduled bus runs one route (``corridor_id``); the timetable file says
when. A spare runs no timetable and belongs to no route (module 01): it serves every route in
the routes file, unless its ``serves`` lists the routes it is limited to (Samy, 18 Dec 2026). It
has a waiting spot per named peak period. The file also holds the peak periods, the control points per route and the drive time
from each waiting spot to each stop where a route's legs start.

The loader reads the routes and timetable files too, and keeps the timetable's rule: data that
is **wrong** refuses the file (:class:`FleetError`, listing every problem, nothing half-loaded);
data that is only **missing or a guess** loads, and ``Fleet.warnings`` says so.

Refused: an unknown or misspelt section of the file (keys starting with ``_`` are for people),
or a file with no ``buses``; a name listed twice in one place (reported on its own, before the
rest is checked); an unknown or missing field in a bus record, a peak period or a
waiting spot; an unknown role, route, stop or peak period; a duplicate ``bus_id``, or one
with anything but letters, digits and hyphens in it; seats that
are not a whole number of at least 1; a capacity that is not a whole number or is below that
bus's seats; ``has_door_counter`` that is not true or false; a
negative drive time; a scheduled bus with spare fields or a spare with a ``corridor_id``; a
spare whose ``serves`` is empty or that has two spots for one period; a bus in the timetable that is not
a scheduled bus of the fleet on the same route (a spare has no legs).

Warned: a scheduled bus with no legs in the timetable; a spare with no drive time from one of
its waiting spots to a stop where legs of a route it serves start (every route, when it has no
``serves``) (the Coordinator can't send
it there from that spot until one is set).

Nothing here imports from ``simulation/``: the agents and the simulator both read it.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from route_map.campus_graph import ROUTES_FILE, load_paths, load_routes
from route_map.data_file import bus_id_ok, missing_names, read_data_file, whole
from route_map.timetable import (
    TIMETABLE_FILE,
    WEEK,
    Departure,
    TimetableError,
    load_timetable,
    parse_time,
)

#: The fleet (data, not code). Adding a bus is adding a record here.
FLEET_FILE: Path = Path(__file__).resolve().parent.parent / "config" / "fleet.json"

#: What a bus can be: on the timetable, or in the spare pool.
ROLES: tuple[str, ...] = ("scheduled", "spare")

_BUS_FIELDS = frozenset({"bus_id", "role", "corridor_id", "seats", "capacity", "has_door_counter",
                         "serves", "waiting_spots", "note"})
#: The sections a fleet file may have; ``buses`` must be there. A key starting with ``_``
#: (``_about``) is for people, as in the routes file.
_SECTIONS: tuple[str, ...] = ("seats_default", "capacity_default", "buses", "peak_periods",
                              "control_points", "drive_minutes", "notes")
_PEAK_FIELDS: tuple[str, ...] = ("days", "from", "to", "note")
_SPOT_FIELDS: tuple[str, ...] = ("period", "stop")


class FleetError(ValueError):
    """The fleet file breaks a rule. The message lists every problem found, one a line."""


@dataclass(frozen=True)
class WaitingSpot:
    """Where a spare waits (``stop``) during the peak period named ``period``."""

    period: str
    stop: str


@dataclass(frozen=True)
class PeakPeriod:
    """A peak, ``name``d, from ``start`` (inclusive) to ``end`` (exclusive), minutes after
    midnight, on each of ``days``."""

    name: str
    days: frozenset[str]
    start: int
    end: int


@dataclass(frozen=True)
class Bus:
    """One bus. ``corridor_id`` is the route a scheduled bus runs (``None`` for a spare);
    ``serves`` and ``waiting_spots`` are a spare's (empty for a scheduled bus). A spare's
    ``serves`` is every route in the routes file unless its record limits it. ``capacity`` is
    seats plus standing room: the bus is full when it is reached."""

    bus_id: str
    role: str
    corridor_id: str | None
    seats: int
    capacity: int
    has_door_counter: bool
    serves: frozenset[str]
    waiting_spots: tuple[WaitingSpot, ...]


@dataclass(frozen=True)
class Fleet:
    """A loaded, checked fleet, buses in file order. ``drive_minutes[spot][start]`` is the
    drive from a waiting spot to a stop where legs start. ``warnings`` lists data that is
    missing or a guess, one line each; empty when there is none."""

    buses: tuple[Bus, ...]
    peak_periods: tuple[PeakPeriod, ...]
    control_points: dict[str, tuple[str, ...]]
    drive_minutes: dict[str, dict[str, int]]
    warnings: tuple[str, ...]

    def bus(self, bus_id: str) -> Bus:
        """The bus called ``bus_id``. Raises ``KeyError`` if there is none."""
        return {b.bus_id: b for b in self.buses}[bus_id]

    def with_role(self, role: str) -> list[Bus]:
        """The buses with ``role`` (``"scheduled"`` or ``"spare"``), in file order."""
        return [b for b in self.buses if b.role == role]


def _unknown(record: dict, known: tuple[str, ...], kind: str = "field") -> list[str]:
    """A line for each key of ``record`` that is not in ``known``, naming the known ones."""
    return [f"{key!r} is not a {kind} ({', '.join(known)})" for key in sorted(set(record) - set(known))]


def _route_stops(routes_file: Path) -> dict[str, frozenset[str]]:
    """Each route (corridor) in the routes file, with every stop on its paths."""
    return {name: frozenset(s for path in load_paths(name, routes_file).values() for s in path)
            for name in load_routes(routes_file)}


def _peak_periods(data: dict, problems: list[str]) -> dict[str, PeakPeriod]:
    peaks = {}
    for name, peak in data.get("peak_periods", {}).items():
        where = f"peak_periods {name}"
        missing = missing_names(peak, _PEAK_FIELDS[:3])
        problems += [f"{where}: {why}" for why in _unknown(peak, _PEAK_FIELDS) + missing]
        if missing:
            continue
        unknown = sorted(set(peak["days"]) - set(WEEK))
        if unknown:
            problems.append(f"{where}: {unknown} are not days ({', '.join(WEEK)})")
        try:
            start, end = parse_time(peak["from"]), parse_time(peak["to"])
        except TimetableError as bad:
            problems.append(f"{where}: {bad}")
            continue
        if start >= end:
            problems.append(f"{where}: 'from' is not before 'to'")
        peaks[name] = PeakPeriod(name, frozenset(peak["days"]), start, end)
    return peaks


def _scheduled_fields(entry: dict, routes: dict[str, frozenset[str]], stops: frozenset[str],
                      peaks: dict[str, PeakPeriod]) -> list[str]:
    """What is wrong with a scheduled bus's ``corridor_id``; it has no spare's fields."""
    found = []
    if entry.get("corridor_id") not in routes:
        found.append(f"corridor_id {entry.get('corridor_id')!r} is not a route in the routes file")
    found += [f"a scheduled bus has no {f!r} (a spare's field)"
              for f in ("serves", "waiting_spots") if f in entry]
    return found


def _spare_fields(entry: dict, routes: dict[str, frozenset[str]], stops: frozenset[str],
                  peaks: dict[str, PeakPeriod]) -> list[str]:
    """What is wrong with a spare's ``serves`` and ``waiting_spots``; it has no corridor_id."""
    found = []
    if "corridor_id" in entry:
        found.append("a spare has no corridor_id; it runs the routes in 'serves'")
    if "serves" in entry and not entry["serves"]:
        found.append("a spare serves no route ('serves' is empty; leave it out to serve every route)")
    found += [f"serves {r!r}, which is not a route in the routes file"
              for r in entry.get("serves", []) if r not in routes]
    seen: set[str] = set()
    for k, spot in enumerate(entry.get("waiting_spots", []), 1):
        bad = _unknown(spot, _SPOT_FIELDS) + missing_names(spot, _SPOT_FIELDS)
        found += [f"waiting spot {k}: {why}" for why in bad]
        if bad:
            continue
        if spot["period"] in seen:
            found.append(f"has two waiting spots for {spot['period']}")
        seen.add(spot["period"])
        if spot["period"] not in peaks:
            found.append(f"waits during {spot['period']!r}, which is not in peak_periods")
        if spot["stop"] not in stops:
            found.append(f"waits at {spot['stop']!r}, which is not a stop in the routes file")
    return found


_ROLE_FIELDS = {"scheduled": _scheduled_fields, "spare": _spare_fields}


def _bus_problems(entry: dict, routes: dict[str, frozenset[str]], stops: frozenset[str],
                  peaks: dict[str, PeakPeriod], seats: object,
                  capacity: object) -> list[str]:
    """What is wrong with one bus record; empty if nothing is."""
    found = [f"{f!r} is not a bus field" for f in sorted(set(entry) - _BUS_FIELDS)]
    found += missing_names(entry, ("bus_id",))
    if "bus_id" in entry and not bus_id_ok(entry["bus_id"]):
        found.append("bus_id has something other than letters, digits and hyphens in it")
    seats_ok, capacity_ok = whole(seats, 1), whole(capacity, 1)
    if not seats_ok:
        found.append(f"seats {seats!r} is not a whole number of at least 1")
    if not capacity_ok:
        found.append(f"capacity {capacity!r} is not a whole number of at least 1")
    if seats_ok and capacity_ok and capacity < seats:
        found.append(f"capacity {capacity} is below its {seats} seats")
    if not isinstance(entry.get("has_door_counter"), bool):
        found.append("has_door_counter is not true or false")
    role = entry.get("role")
    if role in _ROLE_FIELDS:
        found += _ROLE_FIELDS[role](entry, routes, stops, peaks)
    else:
        found.append(f"role {role!r} is not one of {', '.join(ROLES)}")
    return found


def _buses(data: dict, entries: list[dict], routes: dict[str, frozenset[str]],
           stops: frozenset[str], peaks: dict[str, PeakPeriod], problems: list[str]) -> list[Bus]:
    buses = []
    for entry in entries:
        seats = entry.get("seats", data.get("seats_default"))
        capacity = entry.get("capacity", data.get("capacity_default"))
        found = _bus_problems(entry, routes, stops, peaks, seats, capacity)
        problems += [f"bus {entry.get('bus_id')!r}: {why}" for why in found]
        if not found:
            spots = tuple(WaitingSpot(s["period"], s["stop"]) for s in entry.get("waiting_spots", []))
            # A spare with no 'serves' serves every route; a scheduled bus serves none (it
            # can't have the field: refused above).
            serves = frozenset(entry.get("serves", {"spare": routes, "scheduled": ()}[entry["role"]]))
            buses.append(Bus(entry["bus_id"], entry["role"], entry.get("corridor_id"), seats,
                             capacity, entry["has_door_counter"], serves, spots))
    seen: set[object] = set()
    for entry in entries:
        if entry.get("bus_id") in seen:
            problems.append(f"bus_id {entry.get('bus_id')!r} is used twice")
        seen.add(entry.get("bus_id"))
    return buses


def _control_points(data: dict, routes: dict[str, frozenset[str]],
                    problems: list[str]) -> dict[str, tuple[str, ...]]:
    points = {}
    for route, at in data.get("control_points", {}).items():
        if route not in routes:
            problems.append(f"control_points: {route!r} is not a route in the routes file")
            continue
        off = [s for s in at if s not in routes[route]]
        if off:
            problems.append(f"control_points {route}: {off} are not stops on its paths")
        points[route] = tuple(at)
    return points


def _drive_minutes(data: dict, stops: frozenset[str], problems: list[str]) -> dict[str, dict[str, int]]:
    table = data.get("drive_minutes", {})
    for spot, row in table.items():
        for start, minutes in row.items():
            where = f"drive_minutes {spot} -> {start}"
            problems += [f"{where}: {s!r} is not a stop in the routes file"
                         for s in dict.fromkeys((spot, start)) if s not in stops]
            if not whole(minutes, 0):
                problems.append(f"{where}: {minutes!r} is not a whole number of minutes, 0 or more")
    return table


def _against_timetable(entries: list[dict], buses: list[Bus], legs: tuple[Departure, ...],
                       problems: list[str], warnings: list[str]) -> None:
    """Every bus in the timetable is a scheduled bus of the fleet on the same route; a spare
    has no legs (problems). A bus whose record is bad already has its problem listed. A
    scheduled bus with no legs is a warning."""
    listed = {entry.get("bus_id") for entry in entries}
    fleet = {b.bus_id: b for b in buses}
    route_of = {leg.bus_id: leg.corridor_id for leg in legs}
    count = Counter(leg.bus_id for leg in legs)
    for bus_id, route in route_of.items():
        if bus_id not in listed:
            problems.append(f"{bus_id} has {count[bus_id]} legs in the timetable but is not in the fleet")
        elif bus_id in fleet:
            bus = fleet[bus_id]
            if bus.corridor_id is None:   # a spare
                problems.append(f"{bus_id} is a spare but has {count[bus_id]} legs in the timetable")
            elif bus.corridor_id != route:
                problems.append(f"{bus_id} runs Bus {route} in the timetable but Bus {bus.corridor_id} in the fleet")
    warnings += [f"{b.bus_id} is scheduled on Bus {b.corridor_id} but has no legs in the timetable"
                 for b in buses if b.corridor_id is not None and b.bus_id not in route_of]


def _missing_drives(buses: list[Bus], legs: tuple[Departure, ...],
                    drive: dict[str, dict[str, int]]) -> list[str]:
    """A warning for each spare, waiting spot and route start it could serve with no drive time."""
    starts = {(leg.corridor_id, leg.start_stop) for leg in legs}
    return [f"{b.bus_id} waits at {spot.stop} ({spot.period}) and serves Bus {route}, but has "
            f"no drive time from there to {start}, where Bus {route} legs start"
            for b in buses for spot in b.waiting_spots
            for route, start in sorted(starts)
            if route in b.serves and start not in drive.get(spot.stop, {})]


def load_fleet(fleet_file: Path = FLEET_FILE, routes_file: Path = ROUTES_FILE,
               timetable_file: Path = TIMETABLE_FILE) -> Fleet:
    """Read and check a fleet file against the routes and timetable files. Block 2 Task 6;
    R15, TC141.

    Raises :class:`FleetError` listing every problem when the file has a real mistake (see
    the module docstring); nothing is half-loaded. Missing or guessed data is not a mistake:
    the fleet loads and ``Fleet.warnings`` lists it. A bad timetable or routes file raises
    its own error first (``TimetableError``).
    """
    data = read_data_file(fleet_file, FleetError)
    legs = load_timetable(timetable_file, routes_file).departures
    routes = _route_stops(routes_file)
    stops = frozenset().union(*routes.values())
    sections = {key: value for key, value in data.items() if not key.startswith("_")}
    problems = [f"fleet file: {why}"
                for why in _unknown(sections, _SECTIONS, "section") + missing_names(data, ("buses",))]
    warnings: list[str] = []
    entries = data.get("buses", [])
    peaks = _peak_periods(data, problems)
    buses = _buses(data, entries, routes, stops, peaks, problems)
    points = _control_points(data, routes, problems)
    drive = _drive_minutes(data, stops, problems)
    _against_timetable(entries, buses, legs, problems, warnings)
    warnings += _missing_drives(buses, legs, drive)
    if problems:
        raise FleetError("\n".join(problems))
    return Fleet(tuple(buses), tuple(peaks.values()), points, drive, tuple(warnings))
