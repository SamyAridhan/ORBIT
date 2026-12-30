"""What the Bus Agent needs to know about the campus, read once: where the stops are, and each
path with everything that belongs to it. Block 3 Task 2; R3, R13.

**One lookup by variant name.** A path's stop list, its stretches and the stops it calls at are
three tables in the routes file. Read apart, weekend stretches can end up with a weekday path
and give a wrong arrival time (found in gate Stage 4). A :class:`Road` holds the three together,
and :meth:`Campus.road` is the only way to get one.

**Places on a path.** A path is one full cycle: it starts and ends at KDOJ. A bus that reaches
the last position is at the start of its next cycle, so its place is index 0, never the last
one (TC177).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import networkx as nx

from route_map.campus_graph import (
    ROUTES_FILE,
    Stretches,
    build_graph,
    get_eta,
    load_calls_at,
    load_directions,
    load_paths,
    load_routes,
    minutes_along,
)
from route_map.stops import STOPS_FILE, Stop, load_stops

#: Round the Cluster, a bus is back at T02 after three positions; round K10, at K9 after two; and through
#: KDOJ, at KLG after two.
BACK_WITHIN: int = 3


@dataclass(frozen=True)
class Road:
    """One path variant, with everything that belongs to it.

    Attributes:
        path: its stop list, one full cycle.
        stretches: which positions run ``outbound`` and which ``return``.
        calls_at: the stops a bus on it stops at; it drives past the others.
        graph: its route's map, for the travel times.
    """

    path: tuple[str, ...]
    stretches: Stretches
    calls_at: frozenset[str]
    graph: nx.DiGraph

    def visits(self, stop: str) -> list[int]:
        """Every position at which the path reaches ``stop``."""
        return [k for k, s in enumerate(self.path) if s == stop]

    def place(self, position: int) -> int:
        """A position as a bus's place: the end of the cycle is the start of the next (TC177)."""
        return position % (len(self.path) - 1)

    def closest_visit(self, stop: str, index: int) -> int:
        """The visit of ``stop`` closest to ``index``; of two equally far, the one ahead: T02
        after T08 is the visit after the loop, not the one before it."""
        return min(reversed(self.visits(stop)), key=lambda k: abs(k - index))

    def place_after(self, before: str | None, stop: str) -> int | None:
        """The place of a bus at ``stop`` that came from ``before``, with nothing else known.
        TC175.

        A stop the path reaches once a cycle settles it alone. Otherwise it is the visit with
        the shortest way from ``before`` to it: KTC A then KTC B is going home, KTC B then
        KTC A is going out. ``None`` when that does not settle it: no ``before``, the same stop, two visits
        equally far on, or a stop that is not on this path.
        """
        places = {self.place(k) for k in self.visits(stop)}
        if len(places) > 1:
            if before is None:
                return None
            ways: dict[int, set[int]] = {}      # how far round -> the places that far on
            for b in self.visits(before):
                for k in places:
                    ways.setdefault(self.place(k - b), set()).add(k)
            places = ways[min(ways)]
        return places.pop() if len(places) == 1 else None

    def visit_before(self, stop: str, index: int) -> int:
        """The place of the last visit of ``stop`` before ``index``, round the end of the cycle if need be."""
        return max((self.place(k) for k in self.visits(stop)), key=lambda k: (k < index, k))

    def round_again(self, index: int) -> tuple[int, ...]:
        """The place, if any, where the road is back at the same stop within :data:`BACK_WITHIN` positions.
        T02 on the way out: T02 on the way home, after T06 and T08."""
        _, *ahead = range(index, index + BACK_WITHIN + 1)
        return tuple(self.place(k) for k in ahead if self.path[self.place(k)] == self.path[index])

    def direction(self, index: int) -> str:
        """The direction of a bus that has reached ``index``. The stops where a bus on
        its way out picks people up to go home (T06 and T08; K10 at weekends) are in both
        stretches, and a bus there is going home (Samy, 19 Dec 2026; TC192)."""
        return max((lo, name) for name, (lo, _) in self.stretches.items() if lo <= index)[1]

    def next_call(self, index: int) -> str | None:
        """The next stop after ``index`` that the bus calls at; ``None`` when there is none."""
        return next((s for s in self.path[index + 1 :] if s in self.calls_at), None)

    def minutes(self, index: int) -> int:
        """Travel time from ``index`` to the position after it."""
        return self.drive(index, index + 1)

    def drive(self, start: int, end: int) -> int:
        """Travel time from position ``start`` on to position ``end``."""
        return minutes_along(self.graph, self.path, start, end)

    def eta(self, index: int, target: str, direction: str | None = None) -> float | None:
        """:func:`~route_map.campus_graph.get_eta` on this path, from a bus **at** ``index``."""
        return get_eta(self.graph, self.path, index, target, self.calls_at,
                       direction=direction, stretches=self.stretches)


@dataclass(frozen=True)
class Campus:
    """The stops by ID, and every path by its route and variant name."""

    stops: dict[str, Stop]
    roads: dict[tuple[str, str], Road]

    def road(self, corridor_id: str | None, path_variant: str | None) -> Road | None:
        """The path called ``path_variant`` on a route; ``None`` for a bus that has none (a
        spare on standby). Raises ``KeyError`` when the route has no path by that name."""
        return None if path_variant is None else self.roads[corridor_id, path_variant]


def load_campus(stops_file: Path = STOPS_FILE, routes_file: Path = ROUTES_FILE) -> Campus:
    """Read and check the stops and routes files. R15.

    Raises what their loaders raise, and ``ValueError``, listing every one, for a path that does
    not end where it starts: a bus's place starts again at 0 there.
    """
    stops = load_stops(stops_file, routes_file)
    open_ended = [f"{routes_file.name}: route {route}: {variant} starts at {path[0]} but ends at {path[-1]}"
                  for route in load_routes(routes_file)
                  for variant, path in load_paths(route, routes_file).items() if path[0] != path[-1]]
    if open_ended:
        raise ValueError("\n".join(open_ended))
    roads = {}
    for route in load_routes(routes_file):
        graph = build_graph(route, routes_file)
        stretches, calls_at = load_directions(route, routes_file), load_calls_at(route, routes_file)
        for variant, path in load_paths(route, routes_file).items():
            roads[route, variant] = Road(path, stretches[variant], calls_at[variant], graph)
    return Campus(stops, roads)
