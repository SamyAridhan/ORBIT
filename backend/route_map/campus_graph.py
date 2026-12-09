"""Corridor E campus graph for the ORBIT MAS backend.

Implements the Block 0 Corridor E subgraph (Task 3 graph + Task 4 get_eta), per
`BLOCK_0_GUIDE.md` and `docs_modules/02_GRAPH_AND_SIMULATION.md`, with the
September-2026 Corridor E correction applied:

- PKU is removed from Corridor E. PKU is a Bus D stop (`D_STOPS` in module 02); it must
  never appear on Corridor E. Its presence here would be a correctness bug.
- The old two-hop ``kdse -> pku -> cp`` is replaced by a single direct ``kdse -> cp`` edge.
- ``cluster_t06`` is deferred/provisional and is modelled absent — the cluster loop runs
  ``cluster_t02 -> cluster_t08`` directly.

Result: 8 nodes, 7 directed edges, forming the single outbound path
``kdoj -> klg -> kdse -> cp -> n24 -> ktc -> cluster_t02 -> cluster_t08``.
Verified: ``kdoj -> cluster_t02 = 23`` min, ``kdoj -> cluster_t08 = 26`` min.

Where this lives (Block 2 Task 1): ``route_map/``, not ``simulation/``. The route map
is real data that the Coordinator and the ETA code need, and agent code must never
import from ``simulation/``. Nothing here imports from ``simulation/`` either.

Arrival times (Block 2 Task 2; R13, TC136): an edge carries one number, its
``base_time``. ``get_eta`` adds those up and nothing else, so a queue at a stop can never
make that stop look closer. The old queue-adjusted edge weight (module 02, removed) and
``update_edge_weights()`` are gone.

Words: "interchange node" means a stop that sits on more than one route's path
(module 02's ``INTERCHANGE_NODES``: cp, jalan_amal, n24, ktc). It is a routing word
only. It says nothing about demand — never reuse it for counting people (the Stop
Agent's ``NO_EXPECTED_STOP_IDS`` is a different set, for a different reason).
"""

from __future__ import annotations

import networkx as nx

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
    ("cp", "n24", 4),             # CP -> N24
    ("n24", "ktc", 3),            # N24 -> KTC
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


def get_eta(g: nx.DiGraph, source: str, target: str) -> float:
    """Return the plain travel time (minutes) from ``source`` to ``target``.
    Implements Block 0 Task 4 and Block 2 Task 2; R13, TC136.

    The sum of ``base_time`` along the shortest path (Dijkstra). Nothing else on the
    graph is read, so no queue, count or other edge attribute can change the result: a
    busy stop never gets a shorter time because it is busy. Any hold is added by the
    caller on top of this (R13: travel time plus any hold). Returns ``float("inf")`` when
    no directed path exists (e.g. a reverse traversal on this one-way corridor) or when
    either node is absent. See `docs_modules/02_GRAPH_AND_SIMULATION.md`.
    """
    try:
        return nx.dijkstra_path_length(g, source, target, weight="base_time")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return float("inf")
