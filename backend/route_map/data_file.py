"""Reading ORBIT's data files. Block 2's loader task (Samy, 22 Dec 2026); R15.

The timetable, routes, fleet and class-schedule files are data people edit by hand. A typing
mistake in one must stop the load, never change what ORBIT does without a word. Their loaders
share these small checks; each loader adds its own.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

_BUS_ID = re.compile(r"[A-Za-z0-9-]+")


class _Object(list):
    """A JSON object as its (name, value) pairs, so a name listed twice is still there twice."""


def read_data_file(path: Path, error: type[ValueError] = ValueError) -> dict:
    """A JSON data file as plain dicts and lists, refusing a name listed twice in one place. R15.

    Plain JSON keeps the last of two entries with the same name and drops the first: a bus
    typed twice in the timetable could lose every leg. Raises ``error`` with a line for every
    such name in the file, saying where it is (list entries are counted from 1). The rest of
    the file can't be checked until it is clear which entry is meant.
    """
    repeated: list[str] = []
    data = _plain(json.loads(path.read_text(), object_pairs_hook=_Object), (), repeated)
    if repeated:
        raise error("\n".join(f"{path.name}: {line}" for line in repeated))
    return data


def _plain(value: object, where: tuple[str, ...], repeated: list[str]) -> object:
    """``value`` with every :class:`_Object` in it as a dict; a line for each repeated name goes
    on ``repeated``."""
    if isinstance(value, _Object):
        names = [name for name, _ in value]
        repeated += [f"{' '.join((*where, repr(name)))} is listed more than once"
                     for name in Counter(names) - Counter(set(names))]   # what is left over
        return {name: _plain(inner, (*where, name), repeated) for name, inner in value}
    if isinstance(value, list):
        return [_plain(inner, (*where, str(k)), repeated) for k, inner in enumerate(value, 1)]
    return value


def unknown_names(record: dict, known: tuple[str, ...], kind: str = "field") -> list[str]:
    """A line for each name in ``record`` that is not in ``known``: a misspelt name would
    otherwise be ignored. Names starting with ``_`` are for people. R15."""
    return [f"{name!r} is not a {kind} ({', '.join(known)})"
            for name in sorted(record) if name not in known and not name.startswith("_")]


def missing_names(record: dict, required: tuple[str, ...]) -> list[str]:
    """A line for each of ``required`` that ``record`` does not have. R15."""
    return [f"no {name!r}" for name in required if name not in record]


def whole(value: object, least: int) -> bool:
    """``value`` is a whole number (not true / false) of at least ``least``."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= least


def bus_id_ok(value: object) -> bool:
    """``value`` can be a bus ID: letters, digits and hyphens only. It becomes part of every
    trip ID (``contracts.departure.make_departure_id``), which goes into message topics."""
    return isinstance(value, str) and _BUS_ID.fullmatch(value) is not None
