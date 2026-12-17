"""The bus timetable, loaded from a data file. Implements Block 2 Task 5; R15.

The timetable is data, not code (module 02, "Data files"): one file per semester,
``config/timetable.json``. Changing the timetable is swapping the file. Today's file holds
the October 2026 driver sheets as module 07 gives them; every gap and guess is listed in
its ``notes``.

Shape (the file's own ``_about`` says the same):

- ``service_days``: named sets of days (``weekday``, ``weekday_not_friday``, ``weekend``).
- ``no_service``: windows with no service on any route (Friday 12:40-14:00). ``to`` is the
  first minute service runs again.
- ``buses``: per bus, its corridor and its ``runs``. A run is a list of departure times
  that share their days, their ``path_variant`` (a path in ``config/routes.json``) and
  where on that path they start: ``start`` is an index on the path (KDOJ = 0; the
  Cluster return = 8, the second T02) and ``start_stop`` names the stop there, so a
  reader sees ``11`` is CP and a typo is caught. A departure drives from ``start`` to the
  end of its path (the cycle ends back at KDOJ).

The loader refuses a file that breaks a rule, listing every problem it finds:

- every ``path_variant`` is a path of the bus's corridor in the routes file, every
  ``start`` is a real position on it with road still ahead, ``start_stop`` is the stop
  there, and the bus calls at it (an E5 can't start at KLG);
- each run's times are in time order, and a bus never leaves before its previous
  departure on the same day is back at the end of its path (the cycle times come from
  the routes file: 52 / 54 min with today's placeholders);
- no departure falls inside a no-service window on a day it runs.

Nothing here imports from ``simulation/``: the Bus Agent and the simulator both read it.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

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

_TIME = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")


class TimetableError(ValueError):
    """The timetable file breaks a rule. The message lists every problem found, one a line."""


@dataclass(frozen=True)
class Departure:
    """One scheduled departure: a bus leaves ``start`` on ``path_variant`` at ``at``
    (minutes after midnight) on each of ``days``, and is back at the end of its path at
    ``back_at``."""

    bus_id: str
    corridor_id: str
    path_variant: str
    start: int
    at: int
    back_at: int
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
    """A loaded, checked timetable. Departures are sorted by time, then bus."""

    effective_from: str
    departures: tuple[Departure, ...]
    no_service: tuple[NoService, ...]

    def on(self, day: str) -> list[Departure]:
        """The departures that run on ``day`` (``"mon"`` … ``"sun"``), in time order."""
        return [d for d in self.departures if day in d.days]


def parse_time(text: str) -> int:
    """``"HH:MM"`` (24-hour, two digits each) as minutes after midnight."""
    if not _TIME.fullmatch(text):
        raise TimetableError(f"{text!r} is not a time (HH:MM, 00:00 to 23:59)")
    return int(text[:2]) * 60 + int(text[3:])


def format_time(minutes: int) -> str:
    """Minutes after midnight as ``"HH:MM"``."""
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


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


def _bus_departures(bus_id: str, bus: dict, service_days: dict[str, frozenset[str]],
                    routes_file: Path, problems: list[str]) -> list[Departure]:
    corridor = bus["corridor_id"]
    paths = load_paths(corridor, routes_file)
    calls = load_calls_at(corridor, routes_file)
    g = build_graph(corridor, routes_file)
    departures = []
    for run in bus["runs"]:
        variant, start = run["path_variant"], run["start"]
        where = f"{bus_id} {variant} from {start}"
        if run["days"] not in service_days:
            problems.append(f"{where}: days {run['days']!r} is not in service_days")
            continue
        if variant not in paths:
            problems.append(f"{where}: {variant} is not a Bus {corridor} path in the routes file")
            continue
        path = paths[variant]
        if not 0 <= start < len(path) - 1:
            problems.append(f"{where}: no road ahead of position {start} on a path of {len(path)} stops")
            continue
        if path[start] != run["start_stop"]:
            problems.append(f"{where}: position {start} is {path[start]}, not {run['start_stop']}")
            continue
        if path[start] not in calls[variant]:
            problems.append(f"{where}: the bus does not call at {path[start]}")
            continue
        times = [parse_time(t) for t in run["at"]]
        if any(a >= b for a, b in pairwise(times)):
            problems.append(f"{where}: times are not in time order: {run['at']}")
        drive = minutes_along(g, path, start, len(path) - 1)
        departures += [Departure(bus_id, corridor, variant, start, t, t + drive,
                                 service_days[run["days"]]) for t in times]
    return departures


def _cycle_clashes(departures: list[Departure]) -> list[str]:
    """A bus can't leave before any earlier departure of its that day is back (not only the
    one just before: a short trip between two long ones must not hide a clash). One line
    per clashing pair, naming the days it falls on."""
    by_bus: dict[str, list[Departure]] = {}
    for d in departures:
        by_bus.setdefault(d.bus_id, []).append(d)
    clashes: dict[tuple[str, int, int, int], list[str]] = {}
    for bus_id, mine in by_bus.items():
        for day in WEEK:
            runs = sorted((d for d in mine if day in d.days), key=lambda d: d.at)
            for k, after in enumerate(runs):
                for before in runs[:k]:
                    if after.at < before.back_at:
                        key = (bus_id, before.at, before.back_at, after.at)
                        clashes.setdefault(key, []).append(day)
    return [f"{bus} leaves at {format_time(after)} ({', '.join(days)}) before its "
            f"{format_time(before)} departure is back at {format_time(back)}"
            for (bus, before, back, after), days in clashes.items()]


def _in_no_service(departures: list[Departure], windows: tuple[NoService, ...]) -> list[str]:
    return [f"{d.bus_id} leaves at {format_time(d.at)} on {sorted(d.days & w.days)}, inside the "
            f"no-service window {format_time(w.start)}-{format_time(w.end)}"
            for w in windows for d in departures
            if d.days & w.days and w.start <= d.at < w.end]


def load_timetable(timetable_file: Path = TIMETABLE_FILE,
                   routes_file: Path = ROUTES_FILE) -> Timetable:
    """Read and check a timetable file against the routes file. Block 2 Task 5; R15.

    Raises :class:`TimetableError` listing every problem when the file breaks a rule (see
    the module docstring); nothing is half-loaded.
    """
    data = json.loads(timetable_file.read_text())
    problems: list[str] = []
    service_days = {name: _day_set(days, f"service_days {name}", problems)
                    for name, days in data["service_days"].items()}
    windows = _no_service(data, problems)
    departures = [d for bus_id, bus in data["buses"].items()
                  for d in _bus_departures(bus_id, bus, service_days, routes_file, problems)]
    problems += _cycle_clashes(departures) + _in_no_service(departures, windows)
    if problems:
        raise TimetableError("\n".join(problems))
    return Timetable(data["effective_from"],
                     tuple(sorted(departures, key=lambda d: (d.at, d.bus_id))), windows)
