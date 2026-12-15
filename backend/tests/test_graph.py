"""Unit tests for the Corridor E graph and ETA. Covers Block 0 Task 3 and Task 4, Block 2
Task 2 (the ETA rule: plain travel times, never shortened by a queue; R13, TC136) and
Block 2 Task 3 (Bus E's second path; the ETA follows the bus's own stop list; TC137).

Unified suite: the trunk's structural/ETA tests plus the parallel rebuild's extra
coverage (absent-node ETA, direct T02->T08 edge).
"""

import json
from itertools import pairwise

import networkx as nx
import pytest
from hypothesis import given
from hypothesis import strategies as st

from route_map.campus_graph import (
    CORRIDOR_E_EDGES,
    build_corridor_e_graph,
    get_eta,
    load_paths,
)

EXPECTED_EDGES = {
    ("kdoj", "klg"): 3,
    ("klg", "kdse"): 3,
    ("kdse", "cp"): 6,   # Sep 2026 correction: direct KDSE->CP, no PKU
    ("cp", "n24"): 4,
    ("n24", "ktc"): 3,
    ("cp", "jalan_amal"): 4,   # Block 2 task 3: the via-Jalan-Amal path (module 02 estimates)
    ("jalan_amal", "ktc"): 4,
    ("ktc", "cluster_t02"): 4,
    ("cluster_t02", "cluster_t08"): 3,
}

# The two Bus E paths, written out here independently of config/routes.json.
EXPECTED_PATHS = {
    "via_n24": ("kdoj", "klg", "kdse", "cp", "n24", "ktc", "cluster_t02", "cluster_t08"),
    "via_jalan_amal": ("kdoj", "klg", "kdse", "cp", "jalan_amal", "ktc", "cluster_t02",
                       "cluster_t08"),
}
VIA_N24 = EXPECTED_PATHS["via_n24"]
VIA_JALAN_AMAL = EXPECTED_PATHS["via_jalan_amal"]


def test_graph_is_directed():
    assert isinstance(build_corridor_e_graph(), nx.DiGraph)


def test_edge_and_node_counts():
    G = build_corridor_e_graph()
    assert G.number_of_edges() == 9
    assert G.number_of_nodes() == 9  # both Bus E paths: 8 stops each, 7 shared


def test_exact_nodes():
    G = build_corridor_e_graph()
    expected_nodes = {
        "kdoj", "klg", "kdse", "cp",
        "n24", "jalan_amal", "ktc", "cluster_t02", "cluster_t08",
    }
    assert set(G.nodes()) == expected_nodes


def test_no_pku_node():
    # PKU was a Bus D stop mistakenly copied into Corridor E; must be absent.
    assert "pku" not in build_corridor_e_graph().nodes()


def test_no_cluster_t06_node():
    # cluster_t06 is provisional / deferred for Block 0.
    assert "cluster_t06" not in build_corridor_e_graph().nodes()


# R13: one number per edge, its base travel time; no queue-adjusted weight beside it.
def test_edges_carry_only_their_base_time():
    G = build_corridor_e_graph()
    assert set(G.edges()) == set(EXPECTED_EDGES)
    for (u, v), base_time in EXPECTED_EDGES.items():
        assert G.get_edge_data(u, v) == {"base_time": base_time}


def test_edge_list_matches_module_source():
    # guard against drift between the module constant and the built graph
    assert len(CORRIDOR_E_EDGES) == 9


def test_get_eta_full_corridor():
    # KDOJ -> Cluster T08 via N24 traverses all 7 of its edges: 3+3+6+4+3+4+3 = 26
    G = build_corridor_e_graph()
    assert get_eta(G, VIA_N24, 0, "cluster_t08") == 26


def test_get_eta_partial_corridor():
    # KDOJ -> Cluster T02 via N24 is its first 6 edges: 3+3+6+4+3+4 = 23
    G = build_corridor_e_graph()
    assert get_eta(G, VIA_N24, 0, "cluster_t02") == 23


# R13, TC137: a stop behind the bus on this leg has no ETA (None, so an API can send null).
def test_get_eta_behind_the_bus_is_none():
    G = build_corridor_e_graph()
    assert get_eta(G, VIA_N24, VIA_N24.index("cluster_t08"), "kdoj") is None
    assert get_eta(G, VIA_N24, VIA_N24.index("cp"), "klg") is None


# --- Additional coverage carried over from the parallel rebuild ---

def test_direct_t02_t08_edge_exists():
    # cluster_t06 is absent, so the cluster loop runs T02 -> T08 directly
    assert build_corridor_e_graph().has_edge("cluster_t02", "cluster_t08")


# R13, TC137: a stop the bus does not call at has no ETA, whether it is off the corridor
# (PKU, deliberately excluded) or on the other path (N24 for a via-Jalan-Amal bus).
def test_get_eta_stop_off_the_path_is_none():
    G = build_corridor_e_graph()
    assert get_eta(G, VIA_N24, 0, "pku") is None
    assert get_eta(G, VIA_JALAN_AMAL, 0, "n24") is None
    assert get_eta(G, VIA_N24, 0, "jalan_amal") is None


# --- Block 2 Task 2: the ETA rule (R13, TC136) ---

def _plain_travel_time(path: tuple[str, ...], i: int, j: int) -> int:
    """Sum of the base times from stop i to stop j of ``path``, worked out from
    EXPECTED_EDGES (independently of get_eta)."""
    return sum(EXPECTED_EDGES[(path[k], path[k + 1])] for k in range(i, j))


def _put_queues_on(G: nx.DiGraph, queues: dict[str, int]) -> None:
    """Write queue data onto the graph every way a regression might read it: a count on
    each stop, and the old queue-adjusted ``weight`` (module 02's removed formula) on each
    edge into a stop."""
    for stop, queue in queues.items():
        G.nodes[stop]["queue"] = queue
    for _u, v, data in G.edges(data=True):
        data["weight"] = data["base_time"] * (1 + 1 / (queues.get(v, 0) + 1))


# TC136 (R13): the queue at a stop grows from 5 to 40; its arrival time does not get shorter.
def test_tc136_a_growing_queue_never_shortens_the_arrival_time():
    G = build_corridor_e_graph()
    _put_queues_on(G, {"cp": 5})
    at_5 = get_eta(G, VIA_N24, 0, "cp")
    _put_queues_on(G, {"cp": 40})
    at_40 = get_eta(G, VIA_N24, 0, "cp")
    assert at_5 == at_40 == 12   # 3 + 3 + 6: plain travel time, unchanged by the queue


# R13, TC136 (property): the ETA to a stop never depends on that stop's queue — or any
# stop's queue. On either path, for every pair of stops in travel order and any queues,
# it equals the plain sum of base times.
@given(
    variant=st.sampled_from(sorted(EXPECTED_PATHS)),
    pair=st.tuples(st.integers(0, 7), st.integers(0, 7)).filter(lambda p: p[0] <= p[1]),
    queues=st.dictionaries(st.sampled_from(sorted({n for e in EXPECTED_EDGES for n in e})),
                           st.integers(0, 500)),
)
def test_r13_eta_never_depends_on_any_queue(variant, pair, queues):
    path = EXPECTED_PATHS[variant]
    G = build_corridor_e_graph()
    _put_queues_on(G, queues)
    assert get_eta(G, path, pair[0], path[pair[1]]) == _plain_travel_time(path, *pair)


# --- Block 2 Task 3: Bus E's second path; the ETA follows the bus's own stop list (TC137) ---

# TC137: the paths are data (config/routes.json), exactly the two Bus E stop lists, and
# every hop on them is a segment of the route map.
def test_tc137_the_two_bus_e_paths_are_data():
    paths = load_paths("E")
    assert paths == EXPECTED_PATHS
    G = build_corridor_e_graph()
    for path in paths.values():
        assert all(G.has_edge(a, b) for a, b in pairwise(path))


# TC137: load_paths reads whichever routes file it is given (the timetable work in task 5
# swaps files, not code).
def test_tc137_load_paths_reads_the_given_file(tmp_path):
    routes = tmp_path / "routes.json"
    routes.write_text(json.dumps({"E": {"paths": {"x": ["kdoj", "klg"]}}}))
    assert load_paths("E", routes) == {"x": ("kdoj", "klg")}


# TC137: Bus E2 (via Jalan Amal): its stop list shows Jalan Amal, not N24, and its arrival
# times follow it — CP -> KTC is 4 + 4 = 8, not the 7 of the N24 path.
def test_tc137_an_e2_bus_calls_at_jalan_amal_not_n24():
    e2_path = load_paths("E")["via_jalan_amal"]
    assert "jalan_amal" in e2_path and "n24" not in e2_path
    G = build_corridor_e_graph()
    cp = e2_path.index("cp")
    assert get_eta(G, e2_path, cp, "jalan_amal") == 4
    assert get_eta(G, e2_path, cp, "ktc") == 8
    assert get_eta(G, VIA_N24, VIA_N24.index("cp"), "ktc") == 7
    assert get_eta(G, e2_path, 0, "cluster_t02") == 24
    assert get_eta(G, e2_path, 0, "cluster_t08") == 27


# TC137, module 02 "Arrival times": where the shortest path across the shared graph and the
# bus's own path disagree, the bus's path wins. (Goes red if get_eta uses Dijkstra again.)
def test_tc137_the_bus_path_wins_over_a_shorter_path():
    G = build_corridor_e_graph()
    shortest = nx.dijkstra_path_length(G, "cp", "ktc", weight="base_time")
    assert shortest == 7                                     # via N24
    assert get_eta(G, VIA_JALAN_AMAL, VIA_JALAN_AMAL.index("cp"), "ktc") == 8
    assert nx.dijkstra_path_length(G, "kdoj", "cluster_t08", weight="base_time") == 26
    assert get_eta(G, VIA_JALAN_AMAL, 0, "cluster_t08") == 27


# TC137 (property): for any path and any pair of stops on it in travel order, the ETA is the
# sum of the base times between them along that path.
@given(variant=st.sampled_from(sorted(EXPECTED_PATHS)), data=st.data())
def test_tc137_eta_is_the_sum_along_the_bus_path(variant, data):
    path = EXPECTED_PATHS[variant]
    i = data.draw(st.integers(0, len(path) - 1), label="at")
    j = data.draw(st.integers(i, len(path) - 1), label="target index")
    G = build_corridor_e_graph()
    assert get_eta(G, path, i, path[j]) == _plain_travel_time(path, i, j)


# TC137: the stop the bus is at is 0 minutes away.
def test_tc137_eta_to_the_stop_the_bus_is_at_is_zero():
    G = build_corridor_e_graph()
    assert get_eta(G, VIA_JALAN_AMAL, VIA_JALAN_AMAL.index("jalan_amal"), "jalan_amal") == 0


# TC137: a position that is not on the path is a caller's mistake, not "no ETA".
@pytest.mark.parametrize("at", [-1, 8, 9])
def test_tc137_position_must_be_on_the_path(at):
    with pytest.raises(IndexError):
        get_eta(build_corridor_e_graph(), VIA_N24, at, "cp")


# TC137: a path with a hop the route map does not have is rejected, not timed.
def test_tc137_a_hop_off_the_route_map_raises():
    with pytest.raises(ValueError, match="kdoj -> cp"):
        get_eta(build_corridor_e_graph(), ("kdoj", "cp", "n24"), 0, "n24")


# TC137, ready for the return leg (task 4): a path can visit a stop twice; the ETA is to
# the visit still ahead of the bus, never the one behind it.
def test_tc137_a_stop_visited_twice_is_timed_to_the_visit_ahead():
    G = nx.DiGraph()
    G.add_edge("a", "b", base_time=2)
    G.add_edge("b", "a", base_time=5)
    round_trip = ("a", "b", "a", "b")
    assert get_eta(G, round_trip, 0, "b") == 2      # first visit of b
    assert get_eta(G, round_trip, 1, "a") == 5      # back to a
    assert get_eta(G, round_trip, 2, "b") == 2      # from the second a, the second b
    assert get_eta(G, round_trip, 1, "b") == 0      # at b
    assert get_eta(G, round_trip, 3, "a") is None   # a only behind the bus now
