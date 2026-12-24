"""The bus timetable, loaded from a data file. Implements Block 2 Tasks 5 and 5b; R15.

The timetable is data, not code (module 02, "Data files"): one file per semester,
``config/timetable.json``. Changing the timetable is swapping the file. Today's file holds
UTM Fleet's sheets of 5 Oct 2026 (effective 12/10/2026) as module 07 gives them, both
columns of every Bus E sheet; its ``notes`` list every reading and placeholder.

**A departure is one leg.** Each column on a sheet is one leg, not a full cycle: "leaves
KDOJ" drives KDOJ -> Cluster T08 (positions 0 -> 19 via N24), "leaves Cluster T02"
drives T02 -> KDOJ (20 -> 34). A leg has a start and an end on its bus's path and says which
way it runs (``outbound`` to the Cluster or K10, ``return`` to KDOJ). Its start is a
timing point: the bus is scheduled to leave ``start_stop`` at ``at``.

Shape (the file's own ``_about`` says the same):

- ``service_days``: named sets of days (``weekday``, ``weekday_not_friday``, ``weekend``).
- ``no_service``: windows with no service on any route (Friday 12:40-14:00). ``to`` is the
  first minute service runs again.
- ``buses``: per bus, its corridor and its ``runs``. A run is a list of leg start times
  that share their days, their ``path_variant`` (a path in ``config/routes.json``), their
  ``direction`` and their ``start`` and ``end`` positions on that path; ``start_stop`` and
  ``end_stop`` name the stops there, so a reader sees ``20`` is T02 and a typo is caught.

The loader refuses a file with a real mistake in it, listing every problem it finds:

- no name is listed twice in one place (a bus listed twice would lose the first list). This is
  reported on its own, before the rest is checked;
- every name is one it knows, in the file, a bus, a run and a no-service window, and none it
  needs is missing (a misspelt ``no_service`` would drop the Friday rule). Names starting with
  ``_`` are for people, and so is ``note``;
- every bus is on a route of the routes file, and every run has at least one time;
- every set of days names at least one (an empty one would drop the Friday rule, or every trip
  that uses it, without a word);
- every ``path_variant`` is a path of the bus's corridor in the routes file, ``start`` and
  ``end`` are real positions on it with ``start`` before ``end``, the stop names match the
  positions, the bus calls at both (an E5 can't start at KLG), ``direction`` is
  ``outbound`` or ``return``, and the leg's start and end both lie inside that direction's
  stretch of the path (the routes file's ``directions``): a leg that crosses the turn is a
  real mistake;
- every time is ``HH:MM``, each run's times are in time order, and a bus never has two legs starting at once (the
  same bus, the same day, the same minute: a typo, not a travel-time question);
- a bus can get, along its path, from where one leg ends to where its next leg starts;
- no leg starts inside a no-service window on a day it runs.

**The timetable wins over guessed travel times** (Samy, 17 Dec 2026). A leg that starts
before the bus's previous leg that day has ended **plus** the drive from where that leg
ended to where this one starts (T08 round to T02 is 2 minutes; KDOJ -> T02 is an empty
run, the outbound driving time; the first leg of a day has no earlier leg) is UTM's
official time against ORBIT's placeholder travel times. The file still loads, and
``Timetable.warnings`` says so: the bus, both legs, how many minutes short, and every
travel-time segment the drive used, so Samy can see which guess doesn't fit.

Nothing here imports from ``simulation/``: the Bus Agent and the simulator both read it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import combinations, pairwise
from pathlib import Path
from typing import NamedTuple

import networkx as nx

from route_map.campus_graph import (
    DIRECTIONS,
    ROUTES_FILE,
    Stretches,
    build_graph,
    load_calls_at,
    load_directions,
    load_paths,
    load_routes,
    minutes_along,
)
from route_map.data_file import missing_names, read_data_file, unknown_names

#: The current semester's timetable (data, not code). Swap the file to change it.
TIMETABLE_FILE: Path = Path(__file__).resolve().parent.parent / "config" / "timetable.json"

#: The days a service-day set or a no-service window may name.
WEEK: tuple[str, ...] = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

# The names each part of the file may have: the ones it needs, then the optional ones.
_SECTIONS: tuple[str, ...] = ("effective_from", "service_days", "buses", "no_service", "notes")
_BUS_FIELDS: tuple[str, ...] = ("corridor_id", "runs", "note")
_RUN_FIELDS: tuple[str, ...] = ("days", "path_variant", "direction", "start", "start_stop", "end",
                                "end_stop", "at", "note")
_WINDOW_FIELDS: tuple[str, ...] = ("days", "from", "to", "note")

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
    """A loaded, checked timetable. Legs are sorted by start time, then bus. ``warnings``
    are the legs ORBIT's travel times say a bus can't make in time, one line each (the
    timetable wins; see the module docstring); empty when every leg fits."""

    effective_from: str
    departures: tuple[Departure, ...]
    no_service: tuple[NoService, ...]
    warnings: tuple[str, ...]

    def on(self, day: str) -> list[Departure]:
        """The legs that run on ``day`` (``"mon"`` … ``"sun"``), in time order."""
        return [d for d in self.departures if day in d.days]

    def path_variant(self, bus_id: str, day: str) -> str | None:
        """The path ``bus_id`` runs on ``day``; ``None`` when it has no legs that day. Block 3
        Task 2: the only thing the timetable says about where a bus is; the rest is GPS.

        Raises ``ValueError`` when its legs that day are on more than one path: that is never
        picked silently. No bus's are in today's file.
        """
        variants = {d.path_variant for d in self.on(day) if d.bus_id == bus_id}
        if len(variants) > 1:
            raise ValueError(f"{bus_id} runs more than one path on {day}: {', '.join(sorted(variants))}")
        return next(iter(variants), None)


class _Corridor(NamedTuple):
    """One corridor's road, read from the routes file once per load."""

    graph: nx.DiGraph
    paths: dict[str, tuple[str, ...]]
    calls: dict[str, frozenset[str]]
    stretches: dict[str, Stretches]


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
    road = _cycle(path)
    j = _next_visit(road, end, stop)
    return None if j is None else minutes_along(g, road, end, j)


def _cycle(path: tuple[str, ...]) -> tuple[str, ...]:
    """The path, and on a cycle (first stop = last) the path again after it, so a drive
    can go round."""
    return path + path[1:] if path[0] == path[-1] else path


def _next_visit(road: tuple[str, ...], end: int, stop: str) -> int | None:
    """The first position at or after ``end`` where ``road`` is at ``stop``, if any."""
    for j in range(end, len(road)):
        if road[j] == stop:
            return j
    return None


def _day_set(days: list[str], where: str, problems: list[str]) -> frozenset[str]:
    if not days:
        problems.append(f"{where}: no days (the list is empty)")
        return frozenset()
    unknown = sorted(set(days) - set(WEEK))
    if unknown:
        problems.append(f"{where}: {unknown} are not days ({', '.join(WEEK)})")
    return frozenset(days)


def _times(texts: list[str], where: str, problems: list[str]) -> list[int]:
    """The times in ``texts``, minutes after midnight; a line on ``problems`` for each that is
    not one."""
    times = []
    for text in texts:
        try:
            times.append(parse_time(text))
        except TimetableError as wrong:
            problems.append(f"{where}: {wrong}")
    return times


def _no_service(data: dict, problems: list[str]) -> tuple[NoService, ...]:
    windows = []
    for k, window in enumerate(data.get("no_service", []), 1):
        where = f"no_service window {k}"
        missing = missing_names(window, _WINDOW_FIELDS[:3])
        problems += [f"{where}: {why}" for why in unknown_names(window, _WINDOW_FIELDS) + missing]
        days = _day_set(window["days"], where, problems) if "days" in window else frozenset()
        times = _times([window[name] for name in ("from", "to") if name in window], where, problems)
        for start, end in pairwise(times):   # one pair, or none when a time is missing or bad
            if start >= end:
                problems.append(f"{where}: 'from' is not before 'to'")
            windows.append(NoService(days, start, end))
    return tuple(windows)


def _leg_problems(run: dict, corridor_id: str, road: _Corridor) -> list[str]:
    """What is wrong with a run's path, positions and stops, and whether the leg lies inside
    its direction's stretch; empty if nothing is."""
    variant, start, end, direction = run["path_variant"], run["start"], run["end"], run["direction"]
    if variant not in road.paths:
        return [f"{variant} is not a Bus {corridor_id} path in the routes file"]
    path = road.paths[variant]
    if not 0 <= start < end < len(path):
        return [f"positions {start} -> {end} are not a stretch of road on a path of {len(path)} stops"]
    found = []
    for where, stop in ((start, run["start_stop"]), (end, run["end_stop"])):
        if path[where] != stop:
            found.append(f"position {where} is {path[where]}, not {stop}")
        elif stop not in road.calls[variant]:
            found.append(f"the bus does not call at {stop}")
    stretch = road.stretches[variant].get(direction)
    if stretch is None:
        if direction in DIRECTIONS:   # any other word is listed by _run_problems
            found.append(f"{variant} never runs {direction}")
    elif start < stretch[0] or end > stretch[1]:
        found.append(f"the leg crosses the turn: {variant} runs {direction} only from position "
                     f"{stretch[0]} to {stretch[1]}")
    return found


def _run_problems(run: dict, corridor_id: str | None, road: _Corridor | None,
                  service_days: dict[str, frozenset[str]] | None) -> list[str]:
    """What is wrong with a run, its times apart; empty if nothing is. ``road`` is ``None`` when
    the bus has no route, and ``service_days`` when the file has none: the check that needs it
    is skipped (what is missing is listed already)."""
    missing = missing_names(run, _RUN_FIELDS[:-1])
    found = unknown_names(run, _RUN_FIELDS) + missing
    if service_days is not None and "days" in run and run["days"] not in service_days:
        found.append(f"days {run['days']!r} is not in service_days")
    if "direction" in run and run["direction"] not in DIRECTIONS:
        found.append(f"direction {run['direction']!r} is not one of {', '.join(DIRECTIONS)}")
    if "at" in run and not run["at"]:
        found.append("no times ('at' is empty)")
    if road is not None and not missing:
        found += _leg_problems(run, corridor_id, road)
    return found


def _bus_legs(bus_id: str, bus: dict, roads: dict[str, _Corridor],
              service_days: dict[str, frozenset[str]] | None, problems: list[str]) -> list[Departure]:
    """One bus's legs, from its runs with nothing wrong in them; what is wrong goes on
    ``problems``."""
    corridor = bus.get("corridor_id")
    road = roads.get(corridor)
    problems += [f"{bus_id}: {why}"
                 for why in unknown_names(bus, _BUS_FIELDS) + missing_names(bus, _BUS_FIELDS[:2])]
    if road is None and "corridor_id" in bus:
        problems.append(f"{bus_id}: corridor_id {corridor!r} is not a route in the routes file")
    legs = []
    for k, run in enumerate(bus.get("runs", []), 1):
        where = f"{bus_id} run {k}"
        if "path_variant" in run and "start" in run and "end" in run:
            where += f" ({run['path_variant']} {run['start']}->{run['end']})"
        found = _run_problems(run, corridor, road, service_days)
        problems += [f"{where}: {why}" for why in found]
        times = _times(run.get("at") or [], where, problems)
        if any(a >= b for a, b in pairwise(times)):
            problems.append(f"{where}: times are not in time order: {run['at']}")
        if found or road is None or service_days is None:
            continue
        variant, start, end = run["path_variant"], run["start"], run["end"]
        path = road.paths[variant]
        drive = minutes_along(road.graph, path, start, end)
        legs += [Departure(bus_id, corridor, variant, run["direction"], start, path[start],
                           end, path[end], t, t + drive, service_days[run["days"]])
                 for t in times]
    return legs


def _follow(before: Departure, after: Departure, road: _Corridor) -> tuple[str, str] | None:
    """Whether ``after`` can follow ``before`` (the same bus's previous leg that day):
    ``None`` if it can; ``("problem", why)`` when the path never gets from ``before``'s end
    to ``after``'s start; ``("warning", why)`` when it starts before ``before`` ends plus
    the drive between them, naming the shortfall and every travel-time segment used."""
    cycle = _cycle(road.paths[before.path_variant])
    j = _next_visit(cycle, before.end, after.start_stop)
    leaves = f"{after.bus_id} leaves {after.start_stop} at {format_time(after.at)}"
    ended = (f"its {format_time(before.at)} leg from {before.start_stop} reaches "
             f"{before.end_stop} at {format_time(before.arrives_at)}")
    if j is None:
        return "problem", (f"{leaves}, but {ended} and {before.path_variant} never gets to "
                           f"{after.start_stop} from there")
    drive = minutes_along(road.graph, cycle, before.end, j)
    ready = before.arrives_at + drive
    if after.at >= ready:
        return None
    used = ", ".join(f"{cycle[k]}->{cycle[k + 1]} {road.graph.edges[cycle[k], cycle[k + 1]]['base_time']}"
                     for k in range(before.start, j))
    return "warning", (f"{leaves}, {ready - after.at} min short: {ended}, then {drive} min to "
                       f"{after.start_stop} ({format_time(ready)}); travel times used: {used}")


def _bus_days(legs: list[Departure], roads: dict[str, _Corridor]) -> tuple[list[str], list[str]]:
    """Each bus, each day: two legs starting at once is a problem; each leg is checked
    against the leg before it (:func:`_follow`). Returns (problems, warnings), one line per
    pair, naming the days it falls on."""
    by_bus: dict[str, list[Departure]] = {}
    for leg in legs:
        by_bus.setdefault(leg.bus_id, []).append(leg)
    found: dict[str, dict[str, list[str]]] = {"problem": {}, "warning": {}}
    for mine in by_bus.values():
        for day in WEEK:
            today = [leg for leg in mine if day in leg.days]
            for a, b in combinations(today, 2):
                if a.at == b.at:
                    why = (f"{a.bus_id} has two legs starting at {format_time(a.at)}: "
                           f"from {a.start_stop} and from {b.start_stop}")
                    found["problem"].setdefault(why, []).append(day)
            for before, after in pairwise(sorted(today, key=lambda leg: leg.at)):
                result = _follow(before, after, roads[after.corridor_id])
                if result:
                    found[result[0]].setdefault(result[1], []).append(day)
    problems, warnings = ([f"{why} ({', '.join(days)})" for why, days in found[kind].items()]
                          for kind in ("problem", "warning"))
    return problems, warnings


def _in_no_service(legs: list[Departure], windows: tuple[NoService, ...]) -> list[str]:
    return [f"{d.bus_id} leaves {d.start_stop} at {format_time(d.at)} on {sorted(d.days & w.days)}, "
            f"inside the no-service window {format_time(w.start)}-{format_time(w.end)}"
            for w in windows for d in legs
            if d.days & w.days and w.start <= d.at < w.end]


def _corridor(corridor_id: str, routes_file: Path) -> _Corridor:
    return _Corridor(build_graph(corridor_id, routes_file), load_paths(corridor_id, routes_file),
                     load_calls_at(corridor_id, routes_file),
                     load_directions(corridor_id, routes_file))


def load_timetable(timetable_file: Path = TIMETABLE_FILE,
                   routes_file: Path = ROUTES_FILE) -> Timetable:
    """Read and check a timetable file against the routes file. Block 2 Tasks 5 and 5b; R15.

    Raises :class:`TimetableError` listing every problem when the file has a real mistake
    (see the module docstring); nothing is half-loaded. A bad routes file raises its own error
    (``ValueError``). A leg ORBIT's travel times say the
    bus can't make in time is not a mistake: the file loads, and the returned
    ``Timetable.warnings`` lists it.
    """
    data = read_data_file(timetable_file, TimetableError)
    problems = unknown_names(data, _SECTIONS, "section") + missing_names(data, _SECTIONS[:3])
    service_days = None
    if "service_days" in data:
        service_days = {name: _day_set(days, f"service_days {name}", problems)
                        for name, days in data["service_days"].items()}
    windows = _no_service(data, problems)
    roads = {route: _corridor(route, routes_file) for route in load_routes(routes_file)}
    legs = [leg for bus_id, bus in data.get("buses", {}).items()
            for leg in _bus_legs(bus_id, bus, roads, service_days, problems)]
    clashes, warnings = _bus_days(legs, roads)
    problems += clashes + _in_no_service(legs, windows)
    if problems:
        raise TimetableError("\n".join(f"{timetable_file.name}: {why}" for why in problems))
    return Timetable(data["effective_from"],
                     tuple(sorted(legs, key=lambda d: (d.at, d.bus_id))), windows, tuple(warnings))
