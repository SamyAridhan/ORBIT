"""ORBIT's own schedule model: the ``expected`` number. Implements Block 2 Task 7; R1, R10, R15.

``expected`` is how many people normally wait at a stop for a route, in one direction, at a
time of day: "about 20 people normally wait at KDOJ for Bus E going to the Cluster at 7:45 on a
Tuesday". It is used for exactly two things (modules 01 and 02): the dashboard ("expected about
20" beside the real count, R1) and the strange-count rule (a count more than 3 x ``expected``
and at least 10 people is flagged, R10). **It never triggers anything, never sends a bus, and
it is not a prediction.**

The only way in is :meth:`ScheduleModel.expected`, ``(stop_id, corridor_id, direction, at) ->
int | None`` (the :data:`ExpectedLookup` shape). Today the class-schedule pattern stands behind
it; ORBIT's own anonymous history replaces it later (Blocks 7-8, not built), behind the same
lookup, so the Stop Agent never notices.

The answer is a whole number of people, 0 or more, or ``None``. ``0`` means "nobody is normally
here"; ``None`` means "ORBIT produces no number here", and the strange-count rule flags nothing
against it. ``None`` comes back:

- at CP and Jalan Amal (01 Stop Agent Rule 3; TC108): :func:`produces_expected`;
- when the direction is unknown (TC160), or names no direction;
- for a stop and direction where nobody can board (T08 going outbound: the outbound stretch ends
  there; KDOJ going home), and for a route or stop the model has no numbers for.

The pattern is data, not code (principle 14): ``config/class_schedule.json``. Per route and
direction it names the window that direction peaks in (going to the Cluster peaks **before**
lectures, at the colleges; going home peaks **after** lectures, at the Cluster and KTC), and per
stop a ``baseline``, a ``peak_multiplier`` and a flat ``weekend`` number. Each lecture day has
its own list of lecture slots (Friday has none at midday: Friday prayers). On a lecture day the
answer is the baseline, or baseline x peak_multiplier inside the window; on any other day, the
weekend number. The pattern takes no notice of when buses run (a proposal for Samy; the file's
notes say why).

The loader keeps the fleet and timetable loaders' rule: data that is **wrong** refuses the file
(:class:`ScheduleError`, every problem listed, nothing half-loaded); data that is only
**missing** loads, and ``ScheduleModel.warnings`` says so.

Refused: an unknown or misspelt section (keys starting with ``_`` are for people) or a missing
one; an unknown day; an unknown or missing field in a list of lecture slots; a lecture slot that
is not a time; a lecture day with no list of slots or an empty one, a day with two lists, or a list for a day that is
not in ``lecture_days``; a window length that is not a whole
number of minutes, 0 or more; an unknown route, direction or window; an unknown or missing field
in a direction or a stop; CP or Jalan Amal (TC108); a stop that is not on the route, or one
where nobody boards that way; a baseline or weekend number that is not a whole number, 0 or more; a
peak_multiplier that is not a whole number of at least 1.

Warned: a route in the routes file with no numbers here; a stop where people board that way
with no numbers (its ``expected`` is ``None`` until it gets some).

Which stops people board at, per direction, comes from the route map's own direction rule
(:func:`route_map.campus_graph.directions_between`): a stop where some destination lies ahead
inside that direction's stretch. Nothing here imports from ``simulation/``: ``expected`` must
exist with the simulator switched off. The simulator may read the same class-schedule file;
never the other way round.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from route_map.campus_graph import (
    DIRECTIONS,
    ROUTES_FILE,
    directions_between,
    load_directions,
    load_paths,
)
from route_map.timetable import WEEK, TimetableError, parse_time

#: The class-schedule pattern (data, not code). Every number in it is a placeholder Samy sets.
CLASS_SCHEDULE_FILE: Path = Path(__file__).resolve().parent.parent / "config" / "class_schedule.json"

#: Stops for which no schedule-based ``expected`` number is produced (01 Stop Agent Rule 3;
#: TC108). Seven routes pass through CP; with nobody using the app there ORBIT can't tell who
#: wants which bus, so it doesn't guess. App signals at these stops count exactly like anywhere
#: else (S6): this set silences nothing. It is NOT module 02's routing ``INTERCHANGE_NODES``
#: list (which adds n24 and ktc): that is a routing fact and says nothing about demand. The
#: Stop Agent uses :func:`produces_expected` too: one copy of the rule.
NO_EXPECTED_STOP_IDS = frozenset({"cp", "jalan_amal"})

#: The windows a direction may peak in.
WINDOWS: tuple[str, ...] = ("before_lectures", "after_lectures")

#: The one way in: ``(stop_id, corridor_id, direction, at) -> expected``, ``None`` where ORBIT
#: produces no number. :meth:`ScheduleModel.expected` has this shape.
ExpectedLookup = Callable[[str, str, str | None, datetime], int | None]

_SECTIONS: tuple[str, ...] = ("lecture_days", "lecture_slots", "lecture_minutes",
                              "before_lecture_minutes", "after_lecture_minutes", "routes", "notes")
_MINUTES: tuple[str, ...] = _SECTIONS[2:5]
_SLOT_FIELDS: tuple[str, ...] = ("days", "at", "note")
_DIRECTION_FIELDS: tuple[str, ...] = ("peaks", "stops", "note")
_STOP_FIELDS: tuple[str, ...] = ("baseline", "peak_multiplier", "weekend", "note")


def produces_expected(stop_id: str) -> bool:
    """Whether a schedule-based ``expected`` number is produced for ``stop_id``.

    Implements 01 Stop Agent Rule 3 (TC108). Keys off the canonical stop id,
    case-insensitively, so the set stays in one place.
    """
    return stop_id.lower() not in NO_EXPECTED_STOP_IDS


class ScheduleError(ValueError):
    """The class-schedule file breaks a rule. The message lists every problem found, one a line."""


@dataclass(frozen=True)
class StopPattern:
    """One stop, route and direction: ``baseline`` people normally wait on a lecture day,
    ``baseline * peak_multiplier`` inside one of that day's ``windows`` (start inclusive, end
    exclusive, minutes after midnight), and ``weekend`` on a day with no lectures.
    ``windows`` has a key for every lecture day and for no other day."""

    baseline: int
    peak_multiplier: int
    weekend: int
    windows: Mapping[str, tuple[tuple[int, int], ...]]


@dataclass(frozen=True)
class ScheduleModel:
    """A loaded, checked class-schedule pattern. ``patterns`` is keyed like the Stop Agent's
    books, ``(stop_id, corridor_id, direction)``. ``warnings`` lists data that is only missing,
    one line each; empty when there is none."""

    patterns: Mapping[tuple[str, str, str], StopPattern]
    warnings: tuple[str, ...]

    def expected(self, stop_id: str, corridor_id: str, direction: str | None,
                 at: datetime) -> int | None:
        """How many people normally wait at ``stop_id`` for ``corridor_id`` going
        ``direction`` at ``at`` (local time; its day and minute are read). Block 2 Task 7;
        R1, R10.

        ``None`` at CP and Jalan Amal (TC108), when the direction is unknown (TC160), and
        where nobody boards that way or the model has no numbers. Otherwise a whole number,
        0 or more: the weekend number on a day with no lectures; on a lecture day the
        baseline, times the peak multiplier inside a peak window.
        """
        pattern = self.patterns.get((stop_id, corridor_id, direction))
        if pattern is None:
            return None
        windows = pattern.windows.get(WEEK[at.weekday()])
        if windows is None:   # not a lecture day
            return pattern.weekend
        minute = at.hour * 60 + at.minute
        if any(start <= minute < end for start, end in windows):
            return pattern.baseline * pattern.peak_multiplier
        return pattern.baseline


def _whole(value: object, least: int) -> bool:
    """``value`` is a whole number (not true / false) of at least ``least``."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= least


def _fields(record: dict, known: tuple[str, ...], kind: str = "field") -> list[str]:
    """A line for each key of ``record`` that is not in ``known``, and for each of ``known``
    but the last (``note`` or ``notes``, which are optional) that ``record`` does not have."""
    return ([f"{key!r} is not a {kind} ({', '.join(known)})" for key in sorted(set(record) - set(known))]
            + [f"no {key!r}" for key in known[:-1] if key not in record])


def boarding_stops(routes_file: Path = ROUTES_FILE) -> dict[str, dict[str, frozenset[str]]]:
    """Per route in the routes file, per direction, every stop where someone can board going
    that way: a stop from which some destination lies ahead inside that direction's stretch
    on a path of the route (the route map's direction rule). CP and Jalan Amal are in it:
    people board there; they just get no ``expected``."""
    names = [name for name in json.loads(routes_file.read_text()) if not name.startswith("_")]
    found = {}
    for name in names:
        paths, stretches = load_paths(name, routes_file), load_directions(name, routes_file)
        stops = {stop for path in paths.values() for stop in path}
        found[name] = {d: frozenset(a for a in stops for b in stops
                                    if d in directions_between(paths, stretches, a, b))
                       for d in DIRECTIONS}
    return found


def _slots(data: dict, problems: list[str]) -> dict[str, list[int]]:
    """Each lecture day's lecture start times, minutes after midnight. Every day in
    ``lecture_days`` has exactly one list; a list for any other day is a problem."""
    if "lecture_days" not in data or "lecture_slots" not in data:
        return {}   # already listed as a missing section
    lecture_days = data["lecture_days"]
    by_day: dict[str, list[int]] = {}
    for k, entry in enumerate(data["lecture_slots"], 1):
        where = f"lecture_slots {k}"
        bad = _fields(entry, _SLOT_FIELDS)
        problems += [f"{where}: {why}" for why in bad]
        if bad:
            continue
        if not entry["at"]:
            problems.append(f"{where}: 'at' has no times; a day with no lectures is not in lecture_days")
        times = []
        for text in entry["at"]:
            try:
                times.append(parse_time(text))
            except TimetableError as wrong:
                problems.append(f"{where}: {wrong}")
        for day in entry["days"]:
            if day not in lecture_days:
                problems.append(f"{where}: {day!r} is not in lecture_days")
            elif day in by_day:
                problems.append(f"{where}: {day} already has a list of lecture slots")
            else:
                by_day[day] = times
    problems += [f"lecture_slots: {day} is in lecture_days but has no list of lecture slots"
                 for day in WEEK if day in lecture_days and day not in by_day]
    return by_day


def _windows(data: dict, problems: list[str]) -> dict[str, dict[str, tuple[tuple[int, int], ...]]]:
    """Each peak window by name, then by lecture day, as (start, end) minutes, one per slot."""
    slots = _slots(data, problems)
    wrong = [key for key in _MINUTES if not _whole(data.get(key), 0)]
    problems += [f"{key}: {data[key]!r} is not a whole number of minutes, 0 or more"
                 for key in wrong if key in data]   # a missing one is listed as a missing section
    if wrong:
        return {}   # no window can be built
    before, length, after = (data[key] for key in ("before_lecture_minutes", "lecture_minutes",
                                                   "after_lecture_minutes"))
    return {"before_lectures": {day: tuple((s - before, s) for s in at) for day, at in slots.items()},
            "after_lectures": {day: tuple((s + length, s + length + after) for s in at)
                               for day, at in slots.items()}}


def _stop_problems(stop: str, numbers: dict, corridor: str, direction: str,
                   boards: dict[str, frozenset[str]]) -> list[str]:
    """What is wrong with one stop's entry; empty if nothing is. ``boards`` is the route's
    :func:`boarding_stops`."""
    if not produces_expected(stop):
        return ["no expected is produced at CP or Jalan Amal (TC108); leave it out"]
    if stop not in frozenset().union(*boards.values()):
        return [f"{stop!r} is not a stop on Bus {corridor}"]
    if stop not in boards[direction]:
        return [f"nobody boards Bus {corridor} at {stop} going {direction}"]
    found = _fields(numbers, _STOP_FIELDS)
    found += [f"{key} {numbers[key]!r} is not a whole number, 0 or more"
              for key in ("baseline", "weekend") if key in numbers and not _whole(numbers[key], 0)]
    if "peak_multiplier" in numbers and not _whole(numbers["peak_multiplier"], 1):
        found.append(f"peak_multiplier {numbers['peak_multiplier']!r} is not a whole number of at least 1")
    return found


def _direction(corridor: str, direction: str, entry: dict, boards: dict[str, frozenset[str]],
               windows: dict[str, dict[str, tuple[tuple[int, int], ...]]],
               problems: list[str]) -> dict[tuple[str, str, str], StopPattern]:
    """The patterns of one route and direction; their problems go on ``problems``."""
    where = f"routes {corridor} {direction}"
    found = _fields(entry, _DIRECTION_FIELDS)
    if "peaks" in entry and entry["peaks"] not in WINDOWS:
        found.append(f"peaks {entry['peaks']!r} is not one of {', '.join(WINDOWS)}")
    problems += [f"{where}: {why}" for why in found]
    patterns = {}
    for stop, numbers in entry.get("stops", {}).items():
        bad = _stop_problems(stop, numbers, corridor, direction, boards)
        problems += [f"{where} {stop}: {why}" for why in bad]
        if not (bad or found):
            patterns[(stop, corridor, direction)] = StopPattern(
                numbers["baseline"], numbers["peak_multiplier"], numbers["weekend"],
                windows.get(entry["peaks"], {}))
    return patterns


def _missing_numbers(boards: dict[str, dict[str, frozenset[str]]],
                     patterns: Mapping[tuple[str, str, str], StopPattern]) -> list[str]:
    """A warning for each stop, route and direction where people board, ORBIT produces an
    ``expected`` (not CP, not Jalan Amal), and the file gives no numbers."""
    return [f"no numbers for {stop} on Bus {corridor} going {direction}: expected is None there"
            for corridor, by_direction in boards.items()
            for direction, stops in by_direction.items()
            for stop in sorted(stops)
            if produces_expected(stop) and (stop, corridor, direction) not in patterns]


def load_schedule_model(schedule_file: Path = CLASS_SCHEDULE_FILE,
                        routes_file: Path = ROUTES_FILE) -> ScheduleModel:
    """Read and check the class-schedule file against the routes file. Block 2 Task 7; R15.

    Raises :class:`ScheduleError` listing every problem when the file has a real mistake (see
    the module docstring); nothing is half-loaded. Missing numbers are not a mistake: the model
    loads and ``ScheduleModel.warnings`` lists them. A bad routes file raises its own error.
    """
    data = json.loads(schedule_file.read_text())
    boards = boarding_stops(routes_file)
    sections = {key: value for key, value in data.items() if not key.startswith("_")}
    problems = [f"class schedule: {why}" for why in _fields(sections, _SECTIONS, "section")]
    days = data.get("lecture_days", [])
    unknown_days = sorted(set(days) - set(WEEK))
    if unknown_days:
        problems.append(f"lecture_days: {unknown_days} are not days ({', '.join(WEEK)})")
    windows = _windows(data, problems)
    patterns: dict[tuple[str, str, str], StopPattern] = {}
    for corridor, by_direction in data.get("routes", {}).items():
        if corridor not in boards:
            problems.append(f"routes: {corridor!r} is not a route in the routes file")
            continue
        for direction, entry in by_direction.items():
            if direction not in DIRECTIONS:
                problems.append(f"routes {corridor}: {direction!r} is not one of {', '.join(DIRECTIONS)}")
                continue
            patterns.update(_direction(corridor, direction, entry, boards[corridor],
                                       windows, problems))
    if problems:
        raise ScheduleError("\n".join(problems))
    return ScheduleModel(patterns, tuple(_missing_numbers(boards, patterns)))
