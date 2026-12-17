"""The bus timetable, loaded from a data file. Implements Block 2 Tasks 5 and 5b; R15.

The timetable is data, not code (module 02, "Data files"): one file per semester,
``config/timetable.json``. Changing the timetable is swapping the file. Today's file holds
UTM Fleet's sheets of 5 Oct 2026 (effective 12/10/2026) as module 07 gives them, both
columns of every Bus E sheet; its ``notes`` list every reading and placeholder.

**A departure is one leg.** Each column on a sheet is one leg, not a full cycle: "leaves
KDOJ" drives KDOJ -> Cluster T08 (positions 0 -> 7 on a weekday path), "leaves Cluster T02"
drives T02 -> KDOJ (8 -> 14). A leg has a start and an end on its bus's path and says which
way it runs (``outbound`` to the Cluster or K9/10, ``return`` to KDOJ). Its start is a
timing point: the bus is scheduled to leave ``start_stop`` at ``at``.

Shape (the file's own ``_about`` says the same):

- ``service_days``: named sets of days (``weekday``, ``weekday_not_friday``, ``weekend``).
- ``no_service``: windows with no service on any route (Friday 12:40-14:00). ``to`` is the
  first minute service runs again.
- ``buses``: per bus, its corridor and its ``runs``. A run is a list of leg start times
  that share their days, their ``path_variant`` (a path in ``config/routes.json``), their
  ``direction`` and their ``start`` and ``end`` positions on that path; ``start_stop`` and
  ``end_stop`` name the stops there, so a reader sees ``8`` is T02 and a typo is caught.

The loader refuses a file that breaks a rule, listing every problem it finds:

- every ``path_variant`` is a path of the bus's corridor in the routes file, ``start`` and
  ``end`` are real positions on it with ``start`` before ``end``, the stop names match the
  positions, the bus calls at both (an E5 can't start at KLG), and ``direction`` is
  ``outbound`` or ``return``;
- each run's times are in time order, and a leg never starts before the bus's previous
  leg that day has ended **plus** the drive from where that leg ended to where this one
  starts, along the path round the cycle (T08 -> T02 is the 3-minute loop; KDOJ -> T02 is
  an empty run, the outbound driving time; the first leg of a day has no earlier leg);
- no leg starts inside a no-service window on a day it runs.

Nothing here imports from ``simulation/``: the Bus Agent and the simulator both read it.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import NamedTuple

import networkx as nx

from route_map.campus_graph import (
    ROUTES_FILE,
    build_graph,
    load_calls_at,
    load_paths,
    minutes_along,
)

#: The current semester's timetable (data, not code). Swap the file to change it.
TIMETABLE_FILE: Path = Path(__file__).resolve().parent.parent / "config" / "timetable.json"

#: The days a service-day set or a no-service window may name.
WEEK: tuple[str, ...] = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

#: The ways a leg can run: towards the Cluster (or K9/10 at weekends), or home to KDOJ.
DIRECTIONS: tuple[str, ...] = ("outbound", "return")

_TIME = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")


class TimetableError(ValueError):
    """The timetable file breaks a rule. The message lists every problem found, one a line."""


@dataclass(frozen=True)
class Departure:
    """One scheduled leg: on each of ``days``, the bus is scheduled to leave ``start_stop``
    (position ``start`` on ``path_variant``) at ``at`` (minutes after midnight), runs
    ``direction``, and reaches ``end_stop`` (position ``end``) at ``arrives_at``."""

    bus_id: str
    corridor_id: str
    path_variant: str
    direction: str
    start: int
    start_stop: str
    end: int
    end_stop: str
    at: int
    arrives_at: int
    days: frozenset[str]


@dataclass(frozen=True)
class NoService:
    """No service on any route from ``start`` (inclusive) to ``end`` (exclusive), minutes
    after midnight, on each of ``days``."""

    days: frozenset[str]
    start: int
    end: int


@dataclass(frozen=True)
class Timetable:
    """A loaded, checked timetable. Legs are sorted by start time, then bus."""

    effective_from: str
    departures: tuple[Departure, ...]
    no_service: tuple[NoService, ...]

    def on(self, day: str) -> list[Departure]:
        """The legs that run on ``day`` (``"mon"`` … ``"sun"``), in time order."""
        return [d for d in self.departures if day in d.days]


class _Corridor(NamedTuple):
    """One corridor's road, read from the routes file once per load."""

    graph: nx.DiGraph
    paths: dict[str, tuple[str, ...]]
    calls: dict[str, frozenset[str]]


def parse_time(text: str) -> int:
    """``"HH:MM"`` (24-hour, two digits each) as minutes after midnight."""
    if not _TIME.fullmatch(text):
        raise TimetableError(f"{text!r} is not a time (HH:MM, 00:00 to 23:59)")
    return int(text[:2]) * 60 + int(text[3:])


def format_time(minutes: int) -> str:
    """Minutes after midnight as ``"HH:MM"``."""
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def empty_run(g: nx.DiGraph, path: tuple[str, ...], end: int, stop: str) -> int | None:
    """Minutes a bus drives from position ``end`` of ``path`` to its next visit to ``stop``,
    along the path and, on a cycle (first stop = last), round it. ``None`` when the path
    never gets there. 0 when the bus is already there. Block 2 Task 5b; R13 (plain travel
    time, ``base_time``)."""
    road = path + path[1:] if path[0] == path[-1] else path
    for j in range(end, len(road)):
        if road[j] == stop:
            return minutes_along(g, road, end, j)
    return None


def _day_set(days: list[str], where: str, problems: list[str]) -> frozenset[str]:
    unknown = sorted(set(days) - set(WEEK))
    if unknown:
        problems.append(f"{where}: {unknown} are not days ({', '.join(WEEK)})")
    return frozenset(days)


def _no_service(data: dict, problems: list[str]) -> tuple[NoService, ...]:
    windows = []
    for window in data.get("no_service", []):
        where = f"no_service {window['from']}-{window['to']}"
        days = _day_set(window["days"], where, problems)
        start, end = parse_time(window["from"]), parse_time(window["to"])
        if start >= end:
            problems.append(f"{where}: 'from' is not before 'to'")
        windows.append(NoService(days, start, end))
    return tuple(windows)


def _run_problem(run: dict, corridor_id: str, road: _Corridor,
                 service_days: dict[str, frozenset[str]]) -> str | None:
    """What is wrong with a run's days, path, positions, stops or direction; ``None`` if
    nothing is."""
    variant, start, end = run["path_variant"], run["start"], run["end"]
    if run["days"] not in service_days:
        return f"days {run['days']!r} is not in service_days"
    if variant not in road.paths:
        return f"{variant} is not a Bus {corridor_id} path in the routes file"
    path = road.paths[variant]
    if not 0 <= start < end < len(path):
        return f"positions {start} -> {end} are not a stretch of road on a path of {len(path)} stops"
    for where, stop in ((start, run["start_stop"]), (end, run["end_stop"])):
        if path[where] != stop:
            return f"position {where} is {path[where]}, not {stop}"
        if stop not in road.calls[variant]:
            return f"the bus does not call at {stop}"
    if run["direction"] not in DIRECTIONS:
        return f"direction {run['direction']!r} is not one of {', '.join(DIRECTIONS)}"
    return None


def _bus_legs(bus_id: str, bus: dict, road: _Corridor,
              service_days: dict[str, frozenset[str]], problems: list[str]) -> list[Departure]:
    corridor = bus["corridor_id"]
    legs = []
    for run in bus["runs"]:
        variant, start, end = run["path_variant"], run["start"], run["end"]
        where = f"{bus_id} {variant} {start}->{end}"
        problem = _run_problem(run, corridor, road, service_days)
        if problem:
            problems.append(f"{where}: {problem}")
            continue
        times = [parse_time(t) for t in run["at"]]
        if any(a >= b for a, b in pairwise(times)):
            problems.append(f"{where}: times are not in time order: {run['at']}")
        path = road.paths[variant]
        drive = minutes_along(road.graph, path, start, end)
        legs += [Departure(bus_id, corridor, variant, run["direction"], start, path[start],
                           end, path[end], t, t + drive, service_days[run["days"]])
                 for t in times]
    return legs


def _overlap(before: Departure, after: Departure, road: _Corridor) -> str | None:
    """Why ``after`` can't follow ``before`` (the same bus's previous leg that day), or
    ``None`` if it can: it must start no sooner than ``before`` ends plus the drive from
    ``before``'s end to ``after``'s start."""
    drive = empty_run(road.graph, road.paths[before.path_variant], before.end, after.start_stop)
    leaves = f"{after.bus_id} leaves {after.start_stop} at {format_time(after.at)}"
    ended = (f"its {format_time(before.at)} leg from {before.start_stop} reaches "
             f"{before.end_stop} at {format_time(before.arrives_at)}")
    if drive is None:
        return f"{leaves}, but {ended} and {before.path_variant} never gets to {after.start_stop} from there"
    if after.at < before.arrives_at + drive:
        return (f"{leaves}, but {ended}, then {drive} min to {after.start_stop} "
                f"({format_time(before.arrives_at + drive)})")
    return None


def _overlaps(legs: list[Departure], roads: dict[str, _Corridor]) -> list[str]:
    """A leg can't start before the bus's previous leg that day has ended plus the drive
    between them. One line per clashing pair, naming the days it falls on."""
    by_bus: dict[str, list[Departure]] = {}
    for leg in legs:
        by_bus.setdefault(leg.bus_id, []).append(leg)
    clashes: dict[str, list[str]] = {}
    for mine in by_bus.values():
        for day in WEEK:
            today = sorted((leg for leg in mine if day in leg.days), key=lambda leg: leg.at)
            for before, after in pairwise(today):
                clash = _overlap(before, after, roads[after.corridor_id])
                if clash:
                    clashes.setdefault(clash, []).append(day)
    return [f"{clash} ({', '.join(days)})" for clash, days in clashes.items()]


def _in_no_service(legs: list[Departure], windows: tuple[NoService, ...]) -> list[str]:
    return [f"{d.bus_id} leaves {d.start_stop} at {format_time(d.at)} on {sorted(d.days & w.days)}, "
            f"inside the no-service window {format_time(w.start)}-{format_time(w.end)}"
            for w in windows for d in legs
            if d.days & w.days and w.start <= d.at < w.end]


def _corridor(corridor_id: str, routes_file: Path) -> _Corridor:
    return _Corridor(build_graph(corridor_id, routes_file), load_paths(corridor_id, routes_file),
                     load_calls_at(corridor_id, routes_file))


def load_timetable(timetable_file: Path = TIMETABLE_FILE,
                   routes_file: Path = ROUTES_FILE) -> Timetable:
    """Read and check a timetable file against the routes file. Block 2 Tasks 5 and 5b; R15.

    Raises :class:`TimetableError` listing every problem when the file breaks a rule (see
    the module docstring); nothing is half-loaded.
    """
    data = json.loads(timetable_file.read_text())
    problems: list[str] = []
    service_days = {name: _day_set(days, f"service_days {name}", problems)
                    for name, days in data["service_days"].items()}
    windows = _no_service(data, problems)
    roads = {bus["corridor_id"]: _corridor(bus["corridor_id"], routes_file)
             for bus in data["buses"].values()}
    legs = [leg for bus_id, bus in data["buses"].items()
            for leg in _bus_legs(bus_id, bus, roads[bus["corridor_id"]], service_days, problems)]
    problems += _overlaps(legs, roads) + _in_no_service(legs, windows)
    if problems:
        raise TimetableError("\n".join(problems))
    return Timetable(data["effective_from"],
                     tuple(sorted(legs, key=lambda d: (d.at, d.bus_id))), windows)
