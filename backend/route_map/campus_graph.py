"""Corridor E campus graph for the ORBIT MAS backend.

Implements the Block 0 Corridor E subgraph (Task 3 graph + Task 4 get_eta), per
`BLOCK_0_GUIDE.md` and `docs_modules/02_GRAPH_AND_SIMULATION.md`, with the
September-2026 Corridor E correction applied:

- PKU is removed from Corridor E. PKU is a Bus D stop (`D_STOPS` in module 02); it must
  never appear on Corridor E. Its presence here would be a correctness bug.
- The old two-hop ``kdse -> pku -> cp`` is replaced by a single direct ``kdse -> cp`` edge.
- ``cluster_t06`` is deferred/provisional and is modelled absent — the cluster loop runs
  ``cluster_t02 -> cluster_t08`` directly.

Bus E has two paths (Block 2 Task 3, TC137), which differ only between CP and KTC:
``via_n24`` (E1/E3/E5) ``... cp -> n24 -> ktc ...`` and ``via_jalan_amal`` (E2/E4)
``... cp -> jalan_amal -> ktc ...``. Each path is one full cycle (Block 2 Task 4), KDOJ to
KDOJ: outbound to the Cluster, the one-way loop ``cluster_t02 -> cluster_t08 ->
cluster_t02``, then the return leg on the bus's own variant. The return leg's stop order
is an assumption Samy set on 16 Dec 2026 (module 00, "Deployment assumptions"). Via N24 the
cycle is 52 min; via Jalan Amal, 54.

Block 2 Task 5 (the timetable file) adds two path variants: the KDOJ-only E5
(``via_n24_kdoj_only``) drives the same road as E1 but does not stop at KLG or KDSE (Samy's assumption, 16 Dec 2026), so a path is the road the bus
drives and :func:`load_calls_at` gives the stops it calls at; and E1's weekend path to
K9/10 (``weekend_k9_10_via_n24``). The graph holds every path both ways: 10 stops, 20
directed segments.

The data lives in ``config/routes.json`` (data, not code; R15): the segments and their
travel times, read by :func:`load_edges`, and the stop lists, read by :func:`load_paths`.
Every number there is a placeholder Samy sets. Everything that reads
the file goes through :func:`load_routes`, which refuses a file with a mistake in it (Samy,
22 Dec 2026).

Where this lives (Block 2 Task 1): ``route_map/``, not ``simulation/``. The route map
is real data that the Coordinator and the ETA code need, and agent code must never
import from ``simulation/``. Nothing here imports from ``simulation/`` either.

Arrival times (Block 2 Tasks 2 and 3; R13, TC136, TC137): an edge carries one number,
its ``base_time``. ``get_eta`` adds those up along the bus's own path and reads nothing
else, so a queue at a stop can never make that stop look closer, and a bus is never
timed along the other path (module 02: never a shortest path across the shared graph).

Direction of travel (Samy's decision of 17 Dec 2026; module 02 "Direction of travel"): one
stop ID per place, and the direction comes from the destination the student picked. The
words are the timetable's own, :data:`DIRECTIONS`: ``outbound`` (to the Cluster, or K9/10 at
weekends) and ``return`` (home to KDOJ). Where each path changes direction is data: the
routes file's ``directions`` gives each path's stretch of positions per direction, read and
checked by :func:`load_directions`. :func:`direction_of` works out a student's direction
from their stop and destination: the direction in which, on a path of the route, the
destination comes after the stop inside that direction's stretch. Neither fits → ``None``,
direction unknown. Both fit → never picked silently: it raises, and
:func:`both_ways_pairs` lists every such pair (none on today's Bus E data).
:func:`direction_finder` is the lookup the Stop Agent's caller passes in. ``get_eta`` takes an
optional direction: only a visit of the target inside that direction's stretch counts.

Words: "interchange node" means a stop that sits on more than one route's path
(module 02's ``INTERCHANGE_NODES``: cp, jalan_amal, n24, ktc). It is a routing word
only. It says nothing about demand — never reuse it for counting people (the schedule
model's ``NO_EXPECTED_STOP_IDS``, in ``demand/``, is a different set, for a different reason).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from itertools import pairwise
from pathlib import Path

import networkx as nx

from route_map.data_file import missing_names, read_data_file, unknown_names, whole

#: Where the route data lives: segments, travel times and stop lists (data, not code).
ROUTES_FILE: Path = Path(__file__).resolve().parent.parent / "config" / "routes.json"

#: The ways a bus runs along a path: towards the Cluster (or K9/10 at weekends), or home to
#: KDOJ. The timetable's own words; ``route_map/timetable.py`` and the departure contract use
#: this tuple. A student whose direction can't be worked out has none (``None``): direction
#: unknown is not a third word.
DIRECTIONS: tuple[str, ...] = ("outbound", "return")

#: One path's stretches: direction -> (first position, last position), both included.
Stretches = dict[str, tuple[int, int]]

#: The lookup the Stop Agent's caller passes in: (corridor_id, stop_id, destination) ->
#: direction, or ``None`` when it is unknown.
DirectionLookup = Callable[[str, str, str | None], str | None]

#: What a route's entry in the routes file holds; the last two are optional.
_SECTIONS: tuple[str, ...] = ("edges", "paths", "directions", "calls_at", "note")
#: What a segment (an entry in ``edges``) holds; ``note`` is optional.
_SEGMENT_FIELDS: tuple[str, ...] = ("from", "to", "minutes", "note")


def load_routes(routes_file: Path = ROUTES_FILE) -> dict[str, dict]:
    """Every route's entry in the routes file, checked. The only way in: every other function
    here, and the timetable, fleet and class-schedule loaders, read the file through this one,
    so a bad file is refused whichever of them is called first. R15.

    Raises ``ValueError``, listing every problem in the file, each with its route and its
    segment or path:

    - a name listed twice in one place (reported on its own: :func:`read_data_file`);
    - a misspelt or missing section or segment field (a misspelt ``calls_at`` would make a bus
      call at every stop on its road; names starting with ``_`` are for people);
    - a travel time that is not a whole number of minutes above 0 (R13: a bus never arrives
      before it leaves, and two different stops are never 0 minutes apart);
    - a segment listed twice;
    - a ``calls_at`` that does not fit the paths (:func:`load_calls_at`), or ``directions`` that
      do not (:func:`load_directions`).
    """
    data = read_data_file(routes_file)
    routes = {name: route for name, route in data.items() if not name.startswith("_")}
    problems = [f"{routes_file.name}: route {name}: {why}"
                for name, route in routes.items() for why in _route_problems(route)]
    if problems:
        raise ValueError("\n".join(problems))
    return routes


def _route_problems(route: dict) -> list[str]:
    """What is wrong with one route's entry; empty if nothing is."""
    found = unknown_names(route, _SECTIONS, "section") + missing_names(route, _SECTIONS[:3])
    found += _segment_problems(route.get("edges", []))
    if "paths" in route:   # else there is nothing to check these two against
        found += _calls_at_problems(route["paths"], route.get("calls_at", {}))
        if "directions" in route:
            found += _direction_problems(route["paths"], route["directions"])
    return found


def _segment_problems(edges: list[dict]) -> list[str]:
    found = []
    seen: dict[tuple[str, str], int] = {}
    for k, edge in enumerate(edges, 1):
        where = f"segment {k}"
        missing = missing_names(edge, _SEGMENT_FIELDS[:3])
        if "from" in edge and "to" in edge:
            hop = (edge["from"], edge["to"])
            where += f" ({hop[0]} -> {hop[1]})"
            if hop in seen:
                found.append(f"{where}: already listed as segment {seen[hop]}")
            seen.setdefault(hop, k)
        found += [f"{where}: {why}" for why in unknown_names(edge, _SEGMENT_FIELDS) + missing]
        if "minutes" in edge and not whole(edge["minutes"], 1):
            found.append(f"{where}: minutes {edge['minutes']!r} is not a whole number above 0")
    return found


def _calls_at_problems(paths: dict[str, list[str]], calls_at: dict[str, list[str]]) -> list[str]:
    found = []
    for name, stops in calls_at.items():
        if name not in paths:
            found.append(f"calls_at names {name}, which is not a path")
            continue
        off_road = sorted(set(stops) - set(paths[name]))
        if off_road:
            found.append(f"{name} calls at {off_road}, which are not on its path")
    return found


def _direction_problems(paths: dict[str, list[str]], given: dict[str, dict[str, list[int]]]) -> list[str]:
    found = [f"directions names {name}, which is not a path" for name in given if name not in paths]
    found += [f"{name} has no directions" for name in paths if name not in given]
    for name, spans in given.items():
        problem = name in paths and _stretch_problem(spans, len(paths[name]))
        if problem:
            found.append(f"{name}: {problem}")
    return found


def load_edges(corridor_id: str, routes_file: Path = ROUTES_FILE) -> list[tuple[str, str, int]]:
    """The segments of a corridor as ``(source, destination, minutes)``. Block 2 Task 4; R15.

    Read from ``config/routes.json`` (data, not code): every travel time is a placeholder
    that lives in ``config/``, never in this file.

    Raises ``ValueError`` when the file has a mistake in it (:func:`load_routes`), as every
    loader here does.
    """
    edges = load_routes(routes_file)[corridor_id]["edges"]
    return [(e["from"], e["to"], e["minutes"]) for e in edges]


def build_graph(corridor_id: str, routes_file: Path = ROUTES_FILE) -> nx.DiGraph:
    """Build a corridor's directed graph from the routes file. Implements Block 0 Task 3,
    Block 2 Tasks 4 and 5; R15.

    Each edge carries one number, ``base_time``: the segment's plain travel time in
    minutes (Block 2 Task 2, R13). There is no second, queue-adjusted weight.
    """
    g = nx.DiGraph()
    for source, dest, base_time in load_edges(corridor_id, routes_file):
        g.add_edge(source, dest, base_time=base_time)
    return g


def build_corridor_e_graph(routes_file: Path = ROUTES_FILE) -> nx.DiGraph:
    """The Corridor E graph (:func:`build_graph` for ``"E"``). Block 0 Task 3."""
    return build_graph("E", routes_file)


def load_paths(corridor_id: str, routes_file: Path = ROUTES_FILE) -> dict[str, tuple[str, ...]]:
    """The named paths of a corridor, each an ordered stop list. Block 2 Task 3, TC137.

    Read from ``config/routes.json`` (data, not code). A bus's ``path_variant`` (timetable
    file, task 5) names one of these.
    """
    paths = load_routes(routes_file)[corridor_id]["paths"]
    return {name: tuple(stops) for name, stops in paths.items()}


def load_calls_at(corridor_id: str, routes_file: Path = ROUTES_FILE) -> dict[str, frozenset[str]]:
    """The stops each path variant calls at. Block 2 Task 5; S2, R15.

    A path is the road the bus drives, and arrival times follow it. A bus may drive past a
    stop on its road without stopping: E5 passes KLG and KDSE both ways (Samy's
    assumption, 16 Dec 2026). The routes file's ``calls_at`` lists the stops of such a
    variant; a variant it does not name calls at every stop on its path.

    Raises ``ValueError`` when ``calls_at`` names a variant that is not a path, or a stop
    that is not on that variant's road.
    """
    corridor = load_routes(routes_file)[corridor_id]
    return {name: frozenset(stops)
            for name, stops in (corridor["paths"] | corridor.get("calls_at", {})).items()}


def load_directions(corridor_id: str, routes_file: Path = ROUTES_FILE) -> dict[str, Stretches]:
    """Where each path of a corridor changes direction. Direction of travel (module 02); R15.

    Read from the routes file's ``directions``: per path, the stretch of positions (first and
    last, both included) for each direction it runs. On a weekday Bus E path ``outbound`` is
    0-7 (KDOJ -> T08) and ``return`` 7-14 (T08 -> KDOJ): both hold T08, where the bus turns
    and picks people up going home before the loop to T02 (Samy, 19 Dec 2026); at weekends
    both hold K9/10 (position 6) in the same way.

    Raises ``ValueError``, listing every problem, when a path has no ``directions``, an entry
    names a path that does not exist, a direction is not one of :data:`DIRECTIONS`, or the
    stretches do not cover the whole path in order (each runs forward and starts where the
    one before it ends, or one position after).
    """
    given = load_routes(routes_file)[corridor_id]["directions"]
    return {name: {direction: (lo, hi) for direction, (lo, hi) in spans.items()}
            for name, spans in given.items()}


def _stretch_problem(spans: dict[str, list[int]], length: int) -> str | None:
    """What is wrong with one path's stretches; ``None`` if nothing is."""
    if not spans or not set(spans) <= set(DIRECTIONS):
        return f"directions {sorted(spans)} are not some of {', '.join(DIRECTIONS)}"
    ordered = sorted(tuple(span) for span in spans.values())
    if (ordered[0][0] != 0 or ordered[-1][1] != length - 1
            or any(lo >= hi for lo, hi in ordered)
            or any(after[0] not in (before[1], before[1] + 1) for before, after in pairwise(ordered))):
        return f"stretches {dict(spans)} do not cover positions 0 to {length - 1} in order"
    return None


def directions_between(
    paths: Mapping[str, tuple[str, ...]],
    stretches: Mapping[str, Stretches],
    stop: str,
    destination: str | None,
) -> frozenset[str]:
    """Every direction in which, on some path, ``destination`` comes after ``stop`` inside
    that direction's stretch. Direction of travel (module 02).

    Empty when there is none: no destination, or one that lies ahead on no path from this
    stop (N24 and Jalan Amal are never on one Bus E path, so neither lies ahead of the other).
    """
    found = set()
    for name, path in paths.items():
        for direction, (lo, hi) in stretches[name].items():
            stretch = path[lo : hi + 1]
            if stop in stretch and destination in stretch[stretch.index(stop) + 1 :]:
                found.add(direction)
    return frozenset(found)


def direction_of(
    paths: Mapping[str, tuple[str, ...]],
    stretches: Mapping[str, Stretches],
    stop: str,
    destination: str | None,
) -> str | None:
    """A student's direction from their stop and destination (Samy, 17 Dec 2026; S4).

    *CP -> T02 is outbound; CP -> KDOJ is return; KTC -> N24 is return.* ``None`` —
    direction unknown — when no direction fits (see :func:`directions_between`).

    Raises ``ValueError`` when both directions fit: that is never picked silently; Samy
    decides. :func:`both_ways_pairs` lists every such pair (today's Bus E data has none).
    """
    found = directions_between(paths, stretches, stop, destination)
    if len(found) > 1:
        raise ValueError(f"{stop} -> {destination} lies ahead in both directions; "
                         "not picked silently (Samy decides)")
    return next(iter(found), None)


def both_ways_pairs(
    paths: Mapping[str, tuple[str, ...]], stretches: Mapping[str, Stretches]
) -> list[tuple[str, str]]:
    """Every (stop, destination) pair on these paths for which both directions fit, sorted.
    Direction of travel, point 3: listed for Samy, never picked."""
    stops = sorted({stop for path in paths.values() for stop in path})
    return [(a, b) for a in stops for b in stops
            if len(directions_between(paths, stretches, a, b)) > 1]


def direction_finder(routes_file: Path = ROUTES_FILE) -> DirectionLookup:
    """The direction lookup for every route in the routes file, read once.

    The result answers ``(corridor_id, stop_id, destination)`` with :func:`direction_of` on
    that route's paths; a route the file does not have (no route data yet) is direction
    unknown. Raises ``ValueError`` as :func:`load_routes` does.
    """
    routes = {name: (load_paths(name, routes_file), load_directions(name, routes_file))
              for name in load_routes(routes_file)}

    def find(corridor_id: str, stop_id: str, destination: str | None) -> str | None:
        if corridor_id not in routes:
            return None
        return direction_of(*routes[corridor_id], stop_id, destination)

    return find


def minutes_along(g: nx.DiGraph, path: tuple[str, ...], start: int, end: int) -> int:
    """Plain travel time from position ``start`` to position ``end`` of ``path``: the sum
    of ``base_time`` over the hops between them. Block 2 Tasks 3 and 5; R13.

    Raises ``ValueError`` when two consecutive stops of ``path`` are not joined on the
    route map.
    """
    minutes = 0
    for k in range(start, end):
        hop = (path[k], path[k + 1])
        if not g.has_edge(*hop):
            raise ValueError(f"{hop[0]} -> {hop[1]} is not on the route map")
        minutes += g.edges[hop]["base_time"]
    return minutes


def get_eta(
    g: nx.DiGraph,
    path: tuple[str, ...],
    at: int,
    target: str,
    calls_at: frozenset[str] | None = None,
    *,
    direction: str | None = None,
    stretches: Stretches | None = None,
) -> float | None:
    """Minutes of plain travel time for a bus to reach ``target`` along its own path.
    Implements Block 0 Task 4 and Block 2 Tasks 2, 3 and 5; R13, TC136, TC137, S2, TC159.

    ``path`` is the bus's stop list (its ``path_variant``, see :func:`load_paths`) and
    ``at`` is the bus's position on it: the index of the stop it is at. The result is the
    sum of ``base_time`` from there to the next time the path reaches ``target``, so a
    path that visits a stop twice (a full cycle, task 4) is timed to the visit still
    ahead. Nothing else on the graph is read: no queue can change the result (R13), and
    the bus is never timed along another path, even a shorter one (module 02). Any hold
    is added by the caller.

    ``calls_at`` (Block 2 Task 5; S2) is the set of stops the bus stops at, from
    :func:`load_calls_at`; ``None`` means every stop on its path. The time to a stop it
    calls at still follows the road, past the stops it doesn't.

    ``direction`` (direction of travel, TC159) with this path's ``stretches`` (from
    :func:`load_directions`): only a visit of ``target`` inside that direction's stretch
    counts. An E2 on its way home asked for KLG outbound has no ETA: its next KLG visit is
    going home. With no ``direction`` the result is exactly as without one.

    Returns ``None`` — no ETA — when ``target`` is not on this path, or only behind the
    bus, or a stop the bus drives past without calling (an E5 is never offered to someone
    waiting at KLG), or ahead only in the other direction. Raises ``IndexError`` when
    ``at`` is not a position on ``path``, and ``ValueError`` when two consecutive stops of
    ``path`` are not joined on the route map, or a ``direction`` is given that
    ``stretches`` does not have.
    """
    if not 0 <= at < len(path):
        raise IndexError(f"position {at} is not on a path of {len(path)} stops")
    lo, hi = at, len(path) - 1
    if direction is not None:
        if stretches is None or direction not in stretches:
            raise ValueError(f"no {direction} stretch given for this path")
        lo, hi = stretches[direction]
    if calls_at is not None and target not in calls_at:
        return None
    for j in range(max(at, lo), hi + 1):
        if path[j] == target:
            return minutes_along(g, path, at, j)
    return None
