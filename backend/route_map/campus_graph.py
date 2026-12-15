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
``via_n24`` (E1/E3/E5) ``... cp -> n24 -> ktc ...`` and ``via_jalan_amal`` (E2/E4/E6)
``... cp -> jalan_amal -> ktc ...``. The graph holds both: 9 nodes, 9 directed edges,
outbound only. The stop lists are data, in ``config/routes.json``; :func:`load_paths`
reads them. Via N24: ``kdoj -> cluster_t02 = 23`` min, ``-> cluster_t08 = 26``. Via Jalan
Amal: 24 and 27.

Where this lives (Block 2 Task 1): ``route_map/``, not ``simulation/``. The route map
is real data that the Coordinator and the ETA code need, and agent code must never
import from ``simulation/``. Nothing here imports from ``simulation/`` either.

Arrival times (Block 2 Tasks 2 and 3; R13, TC136, TC137): an edge carries one number,
its ``base_time``. ``get_eta`` adds those up along the bus's own path and reads nothing
else, so a queue at a stop can never make that stop look closer, and a bus is never
timed along the other path (module 02: never a shortest path across the shared graph).

Words: "interchange node" means a stop that sits on more than one route's path
(module 02's ``INTERCHANGE_NODES``: cp, jalan_amal, n24, ktc). It is a routing word
only. It says nothing about demand — never reuse it for counting people (the Stop
Agent's ``NO_EXPECTED_STOP_IDS`` is a different set, for a different reason).
"""

from __future__ import annotations

import json
from pathlib import Path

import networkx as nx

#: Where the route paths live (data, not code).
ROUTES_FILE: Path = Path(__file__).resolve().parent.parent / "config" / "routes.json"

#: Corridor E edges as ``(source, destination, base_travel_minutes)``.
#: Base travel minutes are the estimates from module 02's Corridor E travel-time table,
#: except ``kdse -> cp`` (see placeholder note below). Directed, outbound only.
CORRIDOR_E_EDGES: list[tuple[str, str, int]] = [
    ("kdoj", "klg", 3),           # KDOJ -> KLG
    ("klg", "kdse", 3),           # KLG -> KDSE
    # PLACEHOLDER (not derived): single direct edge replacing the retired two-hop
    # kdse -> pku -> cp (4 + 5). 6 min is a stand-in until the real KDSE->CP segment
    # time is confirmed with Dr Sim / UTM Fleet. Do not present as a measured value.
    ("kdse", "cp", 6),            # KDSE -> CP (placeholder)
    ("cp", "n24", 4),             # CP -> N24 (via N24)
    ("n24", "ktc", 3),            # N24 -> KTC (via N24)
    ("cp", "jalan_amal", 4),      # CP -> Jalan Amal (via Jalan Amal; module 02 estimate)
    ("jalan_amal", "ktc", 4),     # Jalan Amal -> KTC (via Jalan Amal; module 02 estimate)
    ("ktc", "cluster_t02", 4),    # KTC -> Cluster T02
    ("cluster_t02", "cluster_t08", 3),  # Cluster T02 -> T08 (one-way loop; T06 absent)
]


def build_corridor_e_graph() -> nx.DiGraph:
    """Build the directed Corridor E graph. Implements Block 0 Task 3.

    Each edge carries one number, ``base_time``: the fixed segment estimate in minutes
    (Block 2 Task 2, R13). There is no second, queue-adjusted weight.
    """
    g = nx.DiGraph()
    for source, dest, base_time in CORRIDOR_E_EDGES:
        g.add_edge(source, dest, base_time=base_time)
    return g


def load_paths(corridor_id: str, routes_file: Path = ROUTES_FILE) -> dict[str, tuple[str, ...]]:
    """The named paths of a corridor, each an ordered stop list. Block 2 Task 3, TC137.

    Read from ``config/routes.json`` (data, not code). A bus's ``path_variant`` (timetable
    file, task 5) names one of these.
    """
    paths = json.loads(routes_file.read_text())[corridor_id]["paths"]
    return {name: tuple(stops) for name, stops in paths.items()}


def get_eta(g: nx.DiGraph, path: tuple[str, ...], at: int, target: str) -> float | None:
    """Minutes of plain travel time for a bus to reach ``target`` along its own path.
    Implements Block 0 Task 4 and Block 2 Tasks 2 and 3; R13, TC136, TC137.

    ``path`` is the bus's stop list (its ``path_variant``, see :func:`load_paths`) and
    ``at`` is the bus's position on it: the index of the stop it is at. The result is the
    sum of ``base_time`` from there to the next time the path reaches ``target``, so a
    path that visits a stop twice (the return leg, task 4) is timed to the visit still
    ahead. Nothing else on the graph is read: no queue can change the result (R13), and
    the bus is never timed along another path, even a shorter one (module 02). Any hold
    is added by the caller.

    Returns ``None`` — no ETA — when ``target`` is not on this path, or only behind the
    bus. Raises ``IndexError`` when ``at`` is not a position on ``path``, and
    ``ValueError`` when two consecutive stops of ``path`` are not joined on the route map.
    """
    if not 0 <= at < len(path):
        raise IndexError(f"position {at} is not on a path of {len(path)} stops")
    if target not in path[at:]:
        return None
    end = path.index(target, at)
    minutes = 0
    for k in range(at, end):
        hop = (path[k], path[k + 1])
        if not g.has_edge(*hop):
            raise ValueError(f"{hop[0]} -> {hop[1]} is not on the route map")
        minutes += g.edges[hop]["base_time"]
    return minutes
