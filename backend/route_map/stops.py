"""Where the stops are, loaded from a data file. Block 3 Task 2; R3, R15.

``config/stops.json`` gives each stop's name, coordinates and geofence radius. Every number in
it is a placeholder Samy sets. The loader refuses a file with a mistake in it, listing every
problem it finds, as the other loaders do.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from config.thresholds import CAMPUS_LAT, CAMPUS_LNG
from route_map.campus_graph import ROUTES_FILE, load_paths, load_routes
from route_map.data_file import missing_names, read_data_file, unknown_names

#: Where the stops are (data, not code).
STOPS_FILE: Path = Path(__file__).resolve().parent.parent / "config" / "stops.json"

#: What a stop's entry holds, all of it needed.
_STOP_FIELDS: tuple[str, ...] = ("name", "lat", "lng", "geofence_radius_m")

_EARTH_RADIUS_M = 6_371_000


class StopsError(ValueError):
    """The stops file breaks a rule. The message lists every problem found, one a line."""


@dataclass(frozen=True)
class Stop:
    """One stop: its ID in the routes file, the name people see, where it is, and how close
    (in metres) a position must be to count as at it."""

    stop_id: str
    name: str
    lat: float
    lng: float
    geofence_radius_m: float


def on_campus(lat: float, lng: float) -> bool:
    """Whether a coordinate is inside the box around the campus. (0, 0), what a GPS device
    sends when it has no fix, is not."""
    return CAMPUS_LAT[0] <= lat <= CAMPUS_LAT[1] and CAMPUS_LNG[0] <= lng <= CAMPUS_LNG[1]


def distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Metres between two coordinates, on a flat map: right to well under a metre at campus size."""
    north = math.radians(lat2 - lat1)
    east = math.radians(lng2 - lng1) * math.cos(math.radians(lat1))
    return _EARTH_RADIUS_M * math.hypot(north, east)


def stop_at(stops: Iterable[Stop], lat: float, lng: float) -> str | None:
    """The stop a coordinate is at: the nearest of ``stops``, if it is inside that stop's
    radius. ``None`` when it is not. R3."""
    away, nearest = min(((distance_m(lat, lng, s.lat, s.lng), s) for s in stops),
                        key=lambda found: found[0])
    return nearest.stop_id if away <= nearest.geofence_radius_m else None


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _stop_problems(entry: dict) -> list[str]:
    """What is wrong with one stop's entry; empty if nothing is."""
    found = unknown_names(entry, _STOP_FIELDS) + missing_names(entry, _STOP_FIELDS)
    if "name" in entry and not (isinstance(entry["name"], str) and entry["name"].strip()):
        found.append(f"name {entry['name']!r} is not a name")
    if "lat" in entry and "lng" in entry:
        lat, lng = entry["lat"], entry["lng"]
        if not (_is_number(lat) and _is_number(lng) and on_campus(lat, lng)):
            found.append(f"lat {lat!r}, lng {lng!r} is not on campus (lat {CAMPUS_LAT[0]} to "
                         f"{CAMPUS_LAT[1]}, lng {CAMPUS_LNG[0]} to {CAMPUS_LNG[1]})")
    if "geofence_radius_m" in entry:
        radius = entry["geofence_radius_m"]
        if not (_is_number(radius) and math.isfinite(radius) and radius > 0):
            found.append(f"geofence_radius_m {radius!r} is not a number above 0")
    return found


def load_stops(stops_file: Path = STOPS_FILE, routes_file: Path = ROUTES_FILE) -> dict[str, Stop]:
    """Every stop by its ID, checked against the routes file. Block 3 Task 2; R3, R15.

    Raises :class:`StopsError`, listing every problem in the file:

    - a name listed twice in one place (reported on its own: :func:`read_data_file`);
    - an unknown or missing field;
    - coordinates outside the box around the campus (``lat`` and ``lng`` swapped, say), or a
      radius that is not above 0;
    - a stop on a path in the routes file with no entry, or an entry for a stop on no path:
      a misspelt stop is both.

    A bad routes file raises its own error (``ValueError``).
    """
    data = read_data_file(stops_file, StopsError)
    entries = {stop_id: entry for stop_id, entry in data.items() if not stop_id.startswith("_")}
    used = {stop for route in load_routes(routes_file)
            for path in load_paths(route, routes_file).values() for stop in path}
    problems = [f"{stop_id}: {why}" for stop_id, entry in entries.items()
                for why in _stop_problems(entry)]
    problems += [f"{stop_id} is on a path in the routes file but has no location here"
                 for stop_id in sorted(used - set(entries))]
    problems += [f"{stop_id} is on no path in the routes file" for stop_id in sorted(set(entries) - used)]
    if problems:
        raise StopsError("\n".join(f"{stops_file.name}: {why}" for why in problems))
    return {stop_id: Stop(stop_id, **{field: entry[field] for field in _STOP_FIELDS})
            for stop_id, entry in entries.items()}
