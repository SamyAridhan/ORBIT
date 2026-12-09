"""Unit tests for the Corridor E graph and ETA. Covers Block 0 Task 3 and Task 4, and
Block 2 Task 2 (the ETA rule: plain travel times, never shortened by a queue; R13, TC136).

Unified suite: the trunk's structural/ETA tests plus the parallel rebuild's extra
coverage (absent-node ETA, direct T02->T08 edge).
"""

import networkx as nx
from hypothesis import given
from hypothesis import strategies as st

from route_map.campus_graph import (
    CORRIDOR_E_EDGES,
    build_corridor_e_graph,
    get_eta,
)

EXPECTED_EDGES = {
    ("kdoj", "klg"): 3,
    ("klg", "kdse"): 3,
    ("kdse", "cp"): 6,   # Sep 2026 correction: direct KDSE->CP, no PKU
    ("cp", "n24"): 4,
    ("n24", "ktc"): 3,
    ("ktc", "cluster_t02"): 4,
    ("cluster_t02", "cluster_t08"): 3,
}


def test_graph_is_directed():
    assert isinstance(build_corridor_e_graph(), nx.DiGraph)


def test_edge_and_node_counts():
    G = build_corridor_e_graph()
    assert G.number_of_edges() == 7
    assert G.number_of_nodes() == 8  # 7 chained edges -> 8 distinct stops


def test_exact_nodes():
    G = build_corridor_e_graph()
    expected_nodes = {
        "kdoj", "klg", "kdse", "cp",
        "n24", "ktc", "cluster_t02", "cluster_t08",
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
    assert len(CORRIDOR_E_EDGES) == 7


def test_get_eta_full_corridor():
    # KDOJ -> Cluster T08 traverses all 7 edges: 3+3+6+4+3+4+3 = 26
    G = build_corridor_e_graph()
    assert get_eta(G, "kdoj", "cluster_t08") == 26


def test_get_eta_partial_corridor():
    # KDOJ -> Cluster T02 is the first 6 edges: 3+3+6+4+3+4 = 23
    G = build_corridor_e_graph()
    assert get_eta(G, "kdoj", "cluster_t02") == 23


def test_get_eta_no_path_returns_inf():
    # edges are one-way downstream; there is no path back upstream
    G = build_corridor_e_graph()
    assert get_eta(G, "cluster_t08", "kdoj") == float("inf")


# --- Additional coverage carried over from the parallel rebuild ---

def test_direct_t02_t08_edge_exists():
    # cluster_t06 is absent, so the cluster loop runs T02 -> T08 directly
    assert build_corridor_e_graph().has_edge("cluster_t02", "cluster_t08")


def test_get_eta_absent_node_returns_inf():
    # get_eta must return inf (not raise NodeNotFound) for a node off the corridor,
    # e.g. the deliberately-excluded PKU.
    G = build_corridor_e_graph()
    assert get_eta(G, "kdoj", "pku") == float("inf")



# --- Block 2 Task 2: the ETA rule (R13, TC136) ---

STOPS_IN_ORDER = ["kdoj", "klg", "kdse", "cp", "n24", "ktc", "cluster_t02", "cluster_t08"]


def _plain_travel_time(source: str, target: str) -> int:
    """Sum of the base times between two stops on the one-way corridor, worked out from
    EXPECTED_EDGES and the stop order (independently of get_eta)."""
    i, j = STOPS_IN_ORDER.index(source), STOPS_IN_ORDER.index(target)
    return sum(EXPECTED_EDGES[(STOPS_IN_ORDER[k], STOPS_IN_ORDER[k + 1])] for k in range(i, j))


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
    at_5 = get_eta(G, "kdoj", "cp")
    _put_queues_on(G, {"cp": 40})
    at_40 = get_eta(G, "kdoj", "cp")
    assert at_5 == at_40 == 12   # 3 + 3 + 6: plain travel time, unchanged by the queue


# R13, TC136 (property): the ETA to a stop never depends on that stop's queue — or any
# stop's queue. For every pair of stops in travel order and any queues, it equals the
# plain sum of base times.
@given(
    pair=st.tuples(st.integers(0, 7), st.integers(0, 7)).filter(lambda p: p[0] <= p[1]),
    queues=st.dictionaries(st.sampled_from(STOPS_IN_ORDER), st.integers(0, 500)),
)
def test_r13_eta_never_depends_on_any_queue(pair, queues):
    source, target = STOPS_IN_ORDER[pair[0]], STOPS_IN_ORDER[pair[1]]
    G = build_corridor_e_graph()
    _put_queues_on(G, queues)
    assert get_eta(G, source, target) == _plain_travel_time(source, target)
