"""Unit tests for the Corridor E graph and ETA. Covers Block 0 Task 3 and Task 4, Block 2
Task 2 (the ETA rule: plain travel times, never shortened by a queue; R13, TC136) and
Block 2 Task 3 (Bus E's second path; the ETA follows the bus's own stop list; TC137) and
Block 2 Task 4 (the return leg: each path is one full cycle; travel times in
config/routes.json, R15) and
Block 2 Task 5 (E5 / E6 call at fewer stops than they drive past; E1's weekend path; S2).

Unified suite: the trunk's structural/ETA tests plus the parallel rebuild's extra
coverage (absent-node ETA, direct T02->T08 edge).
"""

import json
from itertools import pairwise
from pathlib import Path

import networkx as nx
import pytest
from hypothesis import given
from hypothesis import strategies as st

from route_map.campus_graph import (
    build_corridor_e_graph,
    build_graph,
    get_eta,
    load_calls_at,
    load_edges,
    load_paths,
    minutes_along,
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
    # Block 2 task 4: the return leg (working assumption, Chatty 15 Dec; placeholders)
    ("cluster_t08", "cluster_t02"): 3,   # closes the one-way loop
    ("cluster_t02", "ktc"): 4,
    ("ktc", "n24"): 3,
    ("n24", "cp"): 4,
    ("ktc", "jalan_amal"): 4,
    ("jalan_amal", "cp"): 4,
    ("cp", "kdse"): 6,
    ("kdse", "klg"): 3,
    ("klg", "kdoj"): 3,
    # Block 2 task 5: E1's weekend path to K9/10 (KTC <-> K9/10 a placeholder Samy sets)
    ("ktc", "kolej_9_10"): 4,
    ("kolej_9_10", "ktc"): 4,
}

# The two Bus E paths, written out here independently of config/routes.json. Each is one
# full cycle (Block 2 task 4): outbound, the one-way Cluster loop, the return leg.
OUTBOUND = {
    "via_n24": ("kdoj", "klg", "kdse", "cp", "n24", "ktc", "cluster_t02", "cluster_t08"),
    "via_jalan_amal": ("kdoj", "klg", "kdse", "cp", "jalan_amal", "ktc", "cluster_t02",
                       "cluster_t08"),
}
RETURN = {
    "via_n24": ("cluster_t02", "ktc", "n24", "cp", "kdse", "klg", "kdoj"),
    "via_jalan_amal": ("cluster_t02", "ktc", "jalan_amal", "cp", "kdse", "klg", "kdoj"),
}
# Block 2 task 5: E5 / E6 drive the same road as E1 / E2 (Samy, 16 Dec 2026: past KLG and
# KDSE without stopping), so their variants are the same cycles with fewer calls.
CLUSTER_PATHS = {v: OUTBOUND[v] + RETURN[v] for v in OUTBOUND}
CLUSTER_PATHS |= {f"{v}_kdoj_only": CLUSTER_PATHS[v] for v in OUTBOUND}
# E1's weekend path to K9/10 (07), back by the same stops (Samy's way-back assumption).
WEEKEND = ("kdoj", "klg", "kdse", "cp", "n24", "ktc", "kolej_9_10",
           "ktc", "n24", "cp", "kdse", "klg", "kdoj")
EXPECTED_PATHS = CLUSTER_PATHS | {"weekend_k9_10_via_n24": WEEKEND}
KDOJ_ONLY_CALLS = {
    "via_n24_kdoj_only": {"kdoj", "cp", "n24", "ktc", "cluster_t02", "cluster_t08"},
    "via_jalan_amal_kdoj_only": {"kdoj", "cp", "jalan_amal", "ktc", "cluster_t02", "cluster_t08"},
}
ROUTES_FILE_TEXT = (Path(__file__).resolve().parent.parent / "config" / "routes.json").read_text()
VIA_N24 = EXPECTED_PATHS["via_n24"]
VIA_JALAN_AMAL = EXPECTED_PATHS["via_jalan_amal"]
CYCLE_MINUTES = {"via_n24": 52, "via_jalan_amal": 54,   # with these placeholders
                 "via_n24_kdoj_only": 52, "via_jalan_amal_kdoj_only": 54,
                 "weekend_k9_10_via_n24": 46}
RETURN_T02 = len(OUTBOUND["via_n24"])   # index of the second T02 visit: the return leaves here


def test_graph_is_directed():
    assert isinstance(build_corridor_e_graph(), nx.DiGraph)


def test_edge_and_node_counts():
    G = build_corridor_e_graph()
    assert G.number_of_edges() == 20  # 9 outbound, T08 -> T02, 8 return, KTC <-> K9/10
    assert G.number_of_nodes() == 10  # both Bus E cycles' 9 stops, and K9/10 (weekend)


def test_exact_nodes():
    G = build_corridor_e_graph()
    expected_nodes = {
        "kdoj", "klg", "kdse", "cp",
        "n24", "jalan_amal", "ktc", "cluster_t02", "cluster_t08", "kolej_9_10",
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


# R15: the segments come from config/routes.json, one record each, no duplicates.
def test_r15_edge_list_is_read_from_the_routes_file():
    edges = load_edges("E")
    assert len(edges) == 20
    assert {(u, v): t for u, v, t in edges} == EXPECTED_EDGES


def test_get_eta_full_corridor():
    # KDOJ -> Cluster T08 via N24 traverses all 7 of its edges: 3+3+6+4+3+4+3 = 26
    G = build_corridor_e_graph()
    assert get_eta(G, VIA_N24, 0, "cluster_t08") == 26


def test_get_eta_partial_corridor():
    # KDOJ -> Cluster T02 via N24 is its first 6 edges: 3+3+6+4+3+4 = 23
    G = build_corridor_e_graph()
    assert get_eta(G, VIA_N24, 0, "cluster_t02") == 23


# R13, TC137: a stop only behind the bus on this cycle has no ETA (None, so an API can
# send null): T08 once the bus has left the loop, anything but KDOJ at the cycle's end.
def test_get_eta_behind_the_bus_is_none():
    G = build_corridor_e_graph()
    assert get_eta(G, VIA_N24, RETURN_T02, "cluster_t08") is None
    assert get_eta(G, VIA_N24, len(VIA_N24) - 1, "klg") is None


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

def _next_visit(path: tuple[str, ...], i: int, j: int) -> int:
    """From position i, the index of the next visit of the stop at j (a full cycle visits
    most stops twice, so that may be before j)."""
    return next(k for k in range(i, j + 1) if path[k] == path[j])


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
# stop's queue. On any path, for every pair of stops in travel order and any queues,
# it equals the plain sum of base times.
@given(
    variant=st.sampled_from(sorted(EXPECTED_PATHS)),
    data=st.data(),
    queues=st.dictionaries(st.sampled_from(sorted({n for e in EXPECTED_EDGES for n in e})),
                           st.integers(0, 500)),
)
def test_r13_eta_never_depends_on_any_queue(variant, data, queues):
    path = EXPECTED_PATHS[variant]
    i = data.draw(st.integers(0, len(path) - 1), label="at")
    j = data.draw(st.integers(i, len(path) - 1), label="target index")
    G = build_corridor_e_graph()
    _put_queues_on(G, queues)
    assert get_eta(G, path, i, path[j]) == _plain_travel_time(path, i, _next_visit(path, i, j))


# --- Block 2 Task 3: Bus E's second path; the ETA follows the bus's own stop list (TC137) ---

# TC137: the paths are data (config/routes.json), exactly the Bus E cycles (the two roads,
# the two KDOJ-only variants on them, the weekend K9/10 cycle from task 5), and every hop
# on them is a segment of the route map.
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
    assert get_eta(G, path, i, path[j]) == _plain_travel_time(path, i, _next_visit(path, i, j))


# TC137: the stop the bus is at is 0 minutes away.
def test_tc137_eta_to_the_stop_the_bus_is_at_is_zero():
    G = build_corridor_e_graph()
    assert get_eta(G, VIA_JALAN_AMAL, VIA_JALAN_AMAL.index("jalan_amal"), "jalan_amal") == 0


# TC137: a position that is not on the path is a caller's mistake, not "no ETA".
@pytest.mark.parametrize("at", [-1, 15, 16])
def test_tc137_position_must_be_on_the_path(at):
    with pytest.raises(IndexError):
        get_eta(build_corridor_e_graph(), VIA_N24, at, "cp")


# TC137: a path with a hop the route map does not have is rejected, not timed.
def test_tc137_a_hop_off_the_route_map_raises():
    with pytest.raises(ValueError, match="kdoj -> cp"):
        get_eta(build_corridor_e_graph(), ("kdoj", "cp", "n24"), 0, "n24")


# TC137, ready for the return leg (task 4; full-cycle tests below): a path can visit a stop twice; the ETA is to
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


# --- Block 2 Task 4: the return leg; each path is one full cycle ---

# TC137 (R13): a bus at KDOJ at the start of its cycle is timed to KDOJ at the end of it —
# the return visit, never 0. 52 min via N24, 54 via Jalan Amal, 46 to K9/10 (placeholders).
@pytest.mark.parametrize("variant", sorted(EXPECTED_PATHS))
def test_tc137_kdoj_again_is_the_end_of_the_cycle(variant):
    path = EXPECTED_PATHS[variant]
    G = build_corridor_e_graph()
    assert path[0] == path[-1] == "kdoj"
    assert get_eta(G, path, 0, "kdoj") == 0                       # at it now
    assert get_eta(G, path, 1, "kdoj") == CYCLE_MINUTES[variant] - 3
    assert get_eta(G, path, 0, "klg") == 3                         # outbound KLG, not return
    assert _plain_travel_time(path, 0, len(path) - 1) == CYCLE_MINUTES[variant]


# TC137 (R13): T02 is visited twice. From the return's T02 it is 0; from outbound KTC it is
# the first visit (4 min), not the second (4 + 3 + 3 = 10). Every path to the Cluster.
@pytest.mark.parametrize("variant", sorted(CLUSTER_PATHS))
def test_tc137_t02_is_timed_to_the_visit_ahead(variant):
    path = CLUSTER_PATHS[variant]
    G = build_corridor_e_graph()
    assert path[RETURN_T02] == "cluster_t02" and path[RETURN_T02 - 1] == "cluster_t08"
    assert get_eta(G, path, RETURN_T02, "cluster_t02") == 0
    assert get_eta(G, path, path.index("ktc"), "cluster_t02") == 4
    assert get_eta(G, path, path.index("cluster_t08"), "cluster_t02") == 3   # loop closes
    assert get_eta(G, path, RETURN_T02, "ktc") == 4                           # return KTC


# TC137: an E2 bus (via Jalan Amal) calls at Jalan Amal, not N24, both ways; on the return
# T02 -> KTC -> Jalan Amal -> CP is 4 + 4 + 4 = 12, not the 11 of the N24 return.
def test_tc137_an_e2_bus_returns_via_jalan_amal():
    e2_path = load_paths("E")["via_jalan_amal"]
    assert "n24" not in e2_path
    assert [k for k, stop in enumerate(e2_path) if stop == "jalan_amal"] == [4, 10]
    G = build_corridor_e_graph()
    assert get_eta(G, e2_path, RETURN_T02, "jalan_amal") == 8
    assert get_eta(G, e2_path, RETURN_T02, "cp") == 12
    assert get_eta(G, VIA_N24, RETURN_T02, "cp") == 11
    assert get_eta(G, e2_path, RETURN_T02, "n24") is None


# R15, TC137: the travel times come from the routes file — swap the file and the graph and
# every arrival time follow it, with no code change.
def test_r15_travel_times_follow_the_routes_file(tmp_path):
    data = json.loads(ROUTES_FILE_TEXT)
    for edge in data["E"]["edges"]:
        edge["minutes"] *= 10
    routes = tmp_path / "routes.json"
    routes.write_text(json.dumps(data))
    G = build_corridor_e_graph(routes)
    assert G.edges["kdse", "cp"]["base_time"] == 60
    path = load_paths("E", routes)["via_n24"]
    assert get_eta(G, path, 0, "cluster_t08") == 260
    assert get_eta(G, path, 1, "kdoj") == 490


# TC137: every hop on every path in the shipped file is a segment of the route map, every
# segment is used by some path, and every cycle starts and ends at KDOJ.
def test_tc137_every_hop_is_a_segment_and_every_segment_is_driven():
    G = build_corridor_e_graph()
    hops = {hop for path in load_paths("E").values() for hop in pairwise(path)}
    assert hops == set(G.edges())
    assert all(p[0] == p[-1] == "kdoj" for p in load_paths("E").values())


# --- Block 2 Task 5: E5 / E6 drive past KLG and KDSE; E1's weekend path to K9/10 ---

# S2, R15: the stops each variant calls at are data. E5 / E6 (KDOJ-only, Samy 16 Dec 2026)
# call at everything on their road except KLG and KDSE; every other variant calls at all.
def test_s2_calls_at_is_data_and_kdoj_only_buses_skip_klg_and_kdse():
    calls = load_calls_at("E")
    assert set(calls) == set(EXPECTED_PATHS)
    for variant, path in EXPECTED_PATHS.items():
        expected = KDOJ_ONLY_CALLS.get(variant, set(path))
        assert calls[variant] == frozenset(expected)
    assert {"klg", "kdse"}.isdisjoint(calls["via_n24_kdoj_only"])
    assert load_paths("E")["via_n24_kdoj_only"] == load_paths("E")["via_n24"]   # same road


# S2: an E5 is never offered to someone waiting at KLG or KDSE, going either way: no
# arrival time there, from any position on its cycle. Every other stop it reaches has one.
@pytest.mark.parametrize("variant", sorted(KDOJ_ONLY_CALLS))
def test_s2_a_kdoj_only_bus_has_no_eta_at_klg_or_kdse(variant):
    path = EXPECTED_PATHS[variant]
    calls = load_calls_at("E")[variant]
    G = build_corridor_e_graph()
    for at in range(len(path)):
        assert get_eta(G, path, at, "klg", calls) is None
        assert get_eta(G, path, at, "kdse", calls) is None
    assert get_eta(G, path, 0, "cp", calls) == 12          # 3 + 3 + 6: the road past KLG, KDSE
    assert get_eta(G, path, path.index("cp"), "kdoj", calls) == CYCLE_MINUTES[variant] - 12
    assert get_eta(G, path, 0, "klg") == 3                 # the road is there; no call


# R13, S2 (property): for a stop a bus calls at, calls_at never changes the time — it is the
# plain sum along the road, past any stop it doesn't call at; for any other stop it is None.
@given(variant=st.sampled_from(sorted(EXPECTED_PATHS)), data=st.data())
def test_r13_calls_at_only_hides_stops_never_changes_a_time(variant, data):
    path = EXPECTED_PATHS[variant]
    i = data.draw(st.integers(0, len(path) - 1), label="at")
    j = data.draw(st.integers(i, len(path) - 1), label="target index")
    calls = load_calls_at("E")[variant]
    G = build_corridor_e_graph()
    expected = _plain_travel_time(path, i, _next_visit(path, i, j)) if path[j] in calls else None
    assert get_eta(G, path, i, path[j], calls) == expected


# S2: calls_at is read from whichever file is given; without a calls_at entry, a path calls
# at every stop on it.
def test_s2_load_calls_at_reads_the_given_file(tmp_path):
    routes = tmp_path / "routes.json"
    routes.write_text(json.dumps({"E": {"paths": {"x": ["a", "b", "c"], "y": ["a", "c"]},
                                        "calls_at": {"x": ["a", "c"]}}}))
    assert load_calls_at("E", routes) == {"x": frozenset({"a", "c"}), "y": frozenset({"a", "c"})}
    routes.write_text(json.dumps({"E": {"paths": {"x": ["a", "b"]}}}))
    assert load_calls_at("E", routes) == {"x": frozenset({"a", "b"})}


# R15: a calls_at entry for a variant that is not a path, or naming a stop off its road, is
# refused — a bus can't stop where it doesn't drive.
@pytest.mark.parametrize(("calls_at", "message"), [
    ({"z": ["a"]}, "calls_at names z, which is not a path"),
    ({"x": ["a", "q"]}, r"x calls at \['q'\], which are not on its path"),
])
def test_r15_calls_at_must_match_a_path(tmp_path, calls_at, message):
    routes = tmp_path / "routes.json"
    routes.write_text(json.dumps({"E": {"paths": {"x": ["a", "b"]}, "calls_at": calls_at}}))
    with pytest.raises(ValueError, match=message):
        load_calls_at("E", routes)


# R15: E1's weekend path is KDOJ / KLG / KDSE -> K9/10 via CP - N24 - KTC (07) and back by
# the same stops; K9/10 is 23 min from KDOJ with the KTC <-> K9/10 placeholder (4 min).
def test_r15_the_weekend_path_runs_to_k9_10_and_back():
    path = load_paths("E")["weekend_k9_10_via_n24"]
    assert path == WEEKEND and path.count("kolej_9_10") == 1
    G = build_corridor_e_graph()
    assert get_eta(G, path, 0, "kolej_9_10") == 23
    assert get_eta(G, path, path.index("kolej_9_10"), "kdoj") == 23
    assert get_eta(G, path, 0, "cluster_t02") is None


# R15: minutes_along sums the base times between two positions on a path (the timetable
# uses it for how long a departure's cycle takes), and refuses a hop the map doesn't have.
def test_r15_minutes_along_sums_between_two_positions():
    G = build_corridor_e_graph()
    assert minutes_along(G, VIA_N24, 0, len(VIA_N24) - 1) == 52
    assert minutes_along(G, VIA_N24, 11, 14) == 12          # return CP -> KDOJ
    assert minutes_along(G, VIA_N24, 4, 4) == 0
    with pytest.raises(ValueError, match="klg -> cp"):
        minutes_along(G, ("klg", "cp"), 0, 1)


# R15: build_graph builds any corridor from the routes file; build_corridor_e_graph is "E".
def test_r15_build_graph_reads_the_named_corridor(tmp_path):
    routes = tmp_path / "routes.json"
    routes.write_text(json.dumps({"B": {"edges": [{"from": "kp", "to": "kolej_9_10", "minutes": 5}]}}))
    G = build_graph("B", routes)
    assert dict(G.edges) == {("kp", "kolej_9_10"): {"base_time": 5}}
    assert set(build_graph("E").edges) == set(build_corridor_e_graph().edges)
