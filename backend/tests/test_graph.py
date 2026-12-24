"""Unit tests for the Corridor E graph and ETA. Covers Block 0 Task 3 and Task 4, Block 2
Task 2 (the ETA rule: plain travel times, never shortened by a queue; R13, TC136) and
Block 2 Task 3 (Bus E's second path; the ETA follows the bus's own stop list; TC137) and
Block 2 Task 4 (the return leg: each path is one full cycle; travel times in
config/routes.json, R15) and
Block 2 Task 5 (E5 calls at fewer stops than they drive past; E1's weekend path; S2) and
direction of travel (Samy, 17 Dec 2026: where each path changes direction is data, R15; a
student's direction from their stop and destination, TC157, TC160; ETA within a direction,
TC159).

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
    DIRECTIONS,
    both_ways_pairs,
    build_corridor_e_graph,
    build_graph,
    direction_finder,
    direction_of,
    directions_between,
    get_eta,
    load_calls_at,
    load_directions,
    load_edges,
    load_paths,
    load_routes,
    minutes_along,
)
from small_network import ROUTES_FILE, small

# The small, frozen network in place of config/ (tests/small_network.py).
(build_corridor_e_graph, build_graph, direction_finder, load_calls_at, load_directions, load_edges,
 load_paths, load_routes) = map(small, (
    build_corridor_e_graph, build_graph, direction_finder, load_calls_at, load_directions, load_edges,
    load_paths, load_routes))

EXPECTED_EDGES = {
    ("kdoj", "klg"): 3,
    ("klg", "kdse"): 3,
    ("kdse", "cp"): 6,   # Sep 2026 correction: direct KDSE->CP, no PKU
    ("cp", "n24"): 4,
    ("n24", "ktc"): 3,
    ("cp", "jalan_amal_1"): 4,   # Block 2 task 3: the via-Jalan-Amal path (module 02 estimates)
    ("jalan_amal_1", "ktc"): 4,
    ("ktc", "cluster_t02"): 4,
    ("cluster_t02", "cluster_t08"): 3,
    # Block 2 task 4: the return leg (working assumption, Chatty 15 Dec; placeholders)
    ("cluster_t08", "cluster_t02"): 3,   # closes the one-way loop
    ("cluster_t02", "ktc"): 4,
    ("ktc", "n24"): 3,
    ("n24", "cp"): 4,
    ("ktc", "jalan_amal_1"): 4,
    ("jalan_amal_1", "cp"): 4,
    ("cp", "kdse"): 6,
    ("kdse", "klg"): 3,
    ("klg", "kdoj"): 3,
    # Block 2 task 5: E1's weekend path to K9/10 (KTC <-> K9/10 a placeholder Samy sets)
    ("ktc", "kolej_9_10"): 4,
    ("kolej_9_10", "ktc"): 4,
}

# The two Bus E paths, written out here independently of the routes file. Each is one
# full cycle (Block 2 task 4): outbound, the one-way Cluster loop, the return leg.
OUTBOUND = {
    "via_n24": ("kdoj", "klg", "kdse", "cp", "n24", "ktc", "cluster_t02", "cluster_t08"),
    "via_jalan_amal": ("kdoj", "klg", "kdse", "cp", "jalan_amal_1", "ktc", "cluster_t02",
                       "cluster_t08"),
}
RETURN = {
    "via_n24": ("cluster_t02", "ktc", "n24", "cp", "kdse", "klg", "kdoj"),
    "via_jalan_amal": ("cluster_t02", "ktc", "jalan_amal_1", "cp", "kdse", "klg", "kdoj"),
}
# Block 2 task 5: E5 drives the same road as E1 (Samy, 16 Dec 2026: past KLG and KDSE
# without stopping), so its variant is the same cycle with fewer calls. E6's Jalan Amal
# variant is gone (E6 doesn't run this semester; Samy, 17 Dec 2026).
CLUSTER_PATHS = {v: OUTBOUND[v] + RETURN[v] for v in OUTBOUND}
CLUSTER_PATHS |= {"via_n24_kdoj_only": CLUSTER_PATHS["via_n24"]}
# E1's weekend path to K9/10 (07), back by the same stops (Samy's way-back assumption).
WEEKEND = ("kdoj", "klg", "kdse", "cp", "n24", "ktc", "kolej_9_10",
           "ktc", "n24", "cp", "kdse", "klg", "kdoj")
EXPECTED_PATHS = CLUSTER_PATHS | {"weekend_k9_10_via_n24": WEEKEND}
KDOJ_ONLY_CALLS = {
    "via_n24_kdoj_only": {"kdoj", "cp", "n24", "ktc", "cluster_t02", "cluster_t08"},
}
ROUTES_FILE_TEXT = ROUTES_FILE.read_text()


def _routes(tmp_path, paths, directions=None, edges=(), **sections):
    """A small routes file for route E: ``paths``, each outbound all the way unless
    ``directions`` says otherwise, ``edges`` and any other section given."""
    if directions is None:
        directions = {name: {"outbound": [0, len(stops) - 1]} for name, stops in paths.items()}
    routes = tmp_path / "routes.json"
    routes.write_text(json.dumps({"_about": "test", "E": {
        "edges": list(edges), "paths": paths, "directions": directions, **sections}}))
    return routes


def _refused(load, *args):
    """The problems a loader lists for a bad routes file, one a line; every line starts with
    the file and the route, left out here."""
    with pytest.raises(ValueError) as caught:
        load(*args)
    lines = str(caught.value).splitlines()
    assert all(line.startswith("routes.json: route E: ") for line in lines)
    return [line.removeprefix("routes.json: route E: ") for line in lines]

VIA_N24 = EXPECTED_PATHS["via_n24"]
VIA_JALAN_AMAL = EXPECTED_PATHS["via_jalan_amal"]
CYCLE_MINUTES = {"via_n24": 52, "via_jalan_amal": 54,   # with these placeholders
                 "via_n24_kdoj_only": 52,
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
        "n24", "jalan_amal_1", "ktc", "cluster_t02", "cluster_t08", "kolej_9_10",
    }
    assert set(G.nodes()) == expected_nodes


# R13: one number per edge, its base travel time; no queue-adjusted weight beside it.
def test_edges_carry_only_their_base_time():
    G = build_corridor_e_graph()
    assert set(G.edges()) == set(EXPECTED_EDGES)
    for (u, v), base_time in EXPECTED_EDGES.items():
        assert G.get_edge_data(u, v) == {"base_time": base_time}


# R15: the segments come from the routes file, one record each, no duplicates.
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
    assert get_eta(G, VIA_N24, 0, "jalan_amal_1") is None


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

# TC137: the paths are data (the routes file), exactly the Bus E cycles (the two roads,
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
    routes = _routes(tmp_path, {"x": ["kdoj", "klg"]})
    assert load_paths("E", routes) == {"x": ("kdoj", "klg")}


# TC137: Bus E2 (via Jalan Amal): its stop list shows Jalan Amal, not N24, and its arrival
# times follow it — CP -> KTC is 4 + 4 = 8, not the 7 of the N24 path.
def test_tc137_an_e2_bus_calls_at_jalan_amal_not_n24():
    e2_path = load_paths("E")["via_jalan_amal"]
    assert "jalan_amal_1" in e2_path and "n24" not in e2_path
    G = build_corridor_e_graph()
    cp = e2_path.index("cp")
    assert get_eta(G, e2_path, cp, "jalan_amal_1") == 4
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
    assert get_eta(G, VIA_JALAN_AMAL, VIA_JALAN_AMAL.index("jalan_amal_1"), "jalan_amal_1") == 0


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
    assert [k for k, stop in enumerate(e2_path) if stop == "jalan_amal_1"] == [4, 10]
    G = build_corridor_e_graph()
    assert get_eta(G, e2_path, RETURN_T02, "jalan_amal_1") == 8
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


# --- Block 2 Task 5: E5 drives past KLG and KDSE; E1's weekend path to K9/10 ---

# S2, R15: the stops each variant calls at are data. E5 (KDOJ-only, Samy 16 Dec 2026)
# calls at everything on its road except KLG and KDSE; every other variant calls at all.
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
    routes = _routes(tmp_path, {"x": ["a", "b", "c"], "y": ["a", "c"]}, calls_at={"x": ["a", "c"]})
    assert load_calls_at("E", routes) == {"x": frozenset({"a", "c"}), "y": frozenset({"a", "c"})}
    routes = _routes(tmp_path, {"x": ["a", "b"]})
    assert load_calls_at("E", routes) == {"x": frozenset({"a", "b"})}


# R15: a calls_at entry for a variant that is not a path, or naming a stop off its road, is
# refused — a bus can't stop where it doesn't drive.
@pytest.mark.parametrize(("calls_at", "message"), [
    ({"z": ["a"]}, "calls_at names z, which is not a path"),
    ({"x": ["a", "q"]}, "x calls at ['q'], which are not on its path"),
])
def test_r15_calls_at_must_match_a_path(tmp_path, calls_at, message):
    routes = _routes(tmp_path, {"x": ["a", "b"]}, calls_at=calls_at)
    assert _refused(load_calls_at, "E", routes) == [message]


# --- Mistakes that used to load without a word (Stage 4, decision 8; Samy, 22 Dec 2026) ---

ROUTE_SECTIONS = "edges, paths, directions, calls_at, note"
LOADERS = [load_routes, lambda f: load_edges("E", f), lambda f: build_graph("E", f),
           lambda f: load_paths("E", f), lambda f: load_calls_at("E", f),
           lambda f: load_directions("E", f), direction_finder]


def _small_with(tmp_path, change):
    """The small routes file after ``change`` (a function given Bus E's entry)."""
    data = json.loads(ROUTES_FILE_TEXT)
    change(data["E"])
    routes = tmp_path / "routes.json"
    routes.write_text(json.dumps(data))
    return routes


# R13, R15, S2: every function that reads the routes file refuses a bad one, wherever the
# mistake is, not only the one that would use it. Stage 4's cases: a misspelt calls_at gave an
# E5 an arrival time at KLG, where it never stops; minutes of -3 gave a time of -3 min; the
# same segment twice, and the last one won.
@pytest.mark.parametrize("load", LOADERS)
@pytest.mark.parametrize(("change", "problem"), [
    (lambda e: e.update(call_at=e.pop("calls_at")), f"'call_at' is not a section ({ROUTE_SECTIONS})"),
    (lambda e: e["edges"][0].update(minutes=-3),
     "segment 1 (kdoj -> klg): minutes -3 is not a whole number above 0"),
    (lambda e: e["edges"][5].update(minuets=4),
     "segment 6 (cp -> jalan_amal_1): 'minuets' is not a field (from, to, minutes, note)"),
    (lambda e: e["edges"].append({"from": "kdoj", "to": "klg", "minutes": 30}),
     "segment 21 (kdoj -> klg): already listed as segment 1"),
    (lambda e: e["calls_at"].update(via_n42=["kdoj"]), "calls_at names via_n42, which is not a path"),
    (lambda e: e["directions"].pop("via_n24"), "via_n24 has no directions"),
])
def test_r15_every_loader_refuses_a_bad_routes_file(tmp_path, load, change, problem):
    assert _refused(load, _small_with(tmp_path, change)) == [problem]


# R13: a travel time is a whole number of minutes above 0 (two different stops are never 0
# minutes apart). Every bad one is listed, by segment.
def test_r13_a_travel_time_is_a_whole_number_above_0(tmp_path):
    minutes = [1, 0, -3, 3.5, 3.0, "3", None, True]
    edges = [{"from": "a", "to": f"b{i}", "minutes": m} for i, m in enumerate(minutes, 1)]
    assert _refused(load_edges, "E", _routes(tmp_path, {}, edges=edges)) == [
        f"segment {i} (a -> b{i}): minutes {minutes[i - 1]!r} is not a whole number above 0"
        for i in range(2, 9)]
    assert load_edges("E", _routes(tmp_path, {}, edges=edges[:1])) == [("a", "b1", 1)]


# R15: every problem in the file is listed at once, in every route, each saying where.
def test_r15_every_problem_in_the_routes_file_is_listed(tmp_path):
    data = json.loads(ROUTES_FILE_TEXT)
    data["B"] = {"edges": [{"from": "kp", "too": "cp", "minutes": 0}, {"to": "kp", "minutes": 2},
                           {"from": "kp", "to": "cp"}], "paths": {"x": ["kp", "cp"]}, "direction": {}}
    data["E"]["Paths"] = data["E"].pop("paths")
    data["E"]["edges"][1]["minutes"] = "3"
    data["E"]["edges"] += [data["E"]["edges"][0]] * 2
    routes = tmp_path / "routes.json"
    routes.write_text(json.dumps(data))
    with pytest.raises(ValueError) as caught:
        load_paths("E", routes)
    fields = "(from, to, minutes, note)"
    assert str(caught.value).splitlines() == [f"routes.json: route {line}" for line in [
        f"E: 'Paths' is not a section ({ROUTE_SECTIONS})",
        "E: no 'paths'",
        "E: segment 2 (klg -> kdse): minutes '3' is not a whole number above 0",
        "E: segment 21 (kdoj -> klg): already listed as segment 1",
        "E: segment 22 (kdoj -> klg): already listed as segment 1",
        f"B: 'direction' is not a section ({ROUTE_SECTIONS})",
        "B: no 'directions'",
        f"B: segment 1: 'too' is not a field {fields}",
        "B: segment 1: no 'to'",
        "B: segment 1: minutes 0 is not a whole number above 0",
        "B: segment 2: no 'from'",
        "B: segment 3 (kp -> cp): no 'minutes'"]]


# R15: every calls_at problem is listed, not only the first.
def test_r15_every_calls_at_problem_is_listed(tmp_path):
    routes = _routes(tmp_path, {"x": ["a", "b"]}, calls_at={"z": ["a"], "x": ["r", "a", "q"]})
    assert _refused(load_calls_at, "E", routes) == [
        "calls_at names z, which is not a path", "x calls at ['q', 'r'], which are not on its path"]


# R15: names starting with _ are for people and 'note' is allowed, in a route and in a segment.
def test_r15_notes_and_names_for_people_are_allowed_in_a_route(tmp_path):
    def add_notes(route):
        for part in (route, route["edges"][0]):
            part["note"] = part["_todo"] = "for people"
    routes = _small_with(tmp_path, add_notes)
    assert load_edges("E", routes) == load_edges("E")
    assert load_directions("E", routes) == load_directions("E")
    assert list(load_routes(routes)) == ["E"]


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
    routes.write_text(json.dumps({"B": {"edges": [{"from": "kp", "to": "kolej_9_10", "minutes": 5}],
                                        "paths": {}, "directions": {}}}))
    G = build_graph("B", routes)
    assert dict(G.edges) == {("kp", "kolej_9_10"): {"base_time": 5}}
    assert set(build_graph("E").edges) == set(build_corridor_e_graph().edges)



# ---------------------------------------------------------------------------
# Direction of travel (Samy, 17 Dec 2026): one stop ID per place; the direction comes from
# the destination the student picked. Words: the timetable's, outbound / return.
# ---------------------------------------------------------------------------

# Written out here independently of the routes file: on a weekday path KDOJ -> T08 (0-7)
# is outbound and T08 -> KDOJ (7-14) return: both hold T08, where the bus picks people up
# going home before the loop to T02 (Samy, 19 Dec 2026); at weekends both hold K9/10 (6).
WEEKDAY_STRETCHES = {"outbound": (0, 7), "return": (7, 14)}
EXPECTED_STRETCHES = {v: WEEKDAY_STRETCHES for v in CLUSTER_PATHS} | {
    "weekend_k9_10_via_n24": {"outbound": (0, 6), "return": (6, 12)}}
OUT, RET = "outbound", "return"


# R15: where each path changes direction is data, read from the routes file, and the stretch
# of each direction holds the stops its timetable legs run (outbound to T08, return from T02),
# and the stop where the bus turns (T08, K9/10) is in both.
def test_r15_where_each_path_changes_direction_is_read_from_the_routes_file():
    stretches = load_directions("E")
    assert stretches == EXPECTED_STRETCHES
    assert DIRECTIONS == (OUT, RET)
    for variant, path in EXPECTED_PATHS.items():
        (o_lo, o_hi), (r_lo, r_hi) = stretches[variant][OUT], stretches[variant][RET]
        assert path[o_lo] == path[r_hi] == "kdoj"
        assert path[o_hi] == path[r_lo] in {"cluster_t08", "kolej_9_10"}


# R15: the loader reads whichever routes file it is given; a path may run one way only.
def test_r15_load_directions_reads_the_given_file(tmp_path):
    routes = _routes(tmp_path, {"x": ["a", "b", "c"]}, {"x": {"return": [0, 2]}})
    assert load_directions("E", routes) == {"x": {"return": (0, 2)}}


# R15: a routes file whose directions are wrong is refused, every problem listed: a path with
# none, an entry for no path, a word that is not a direction, stretches that leave a gap,
# start or end at the same place, lie one inside the other, miss either end, or run backwards.
@pytest.mark.parametrize(("directions", "problem"), [
    ({}, "p has no directions"),
    ({"p": {"outbound": [0, 3]}, "zz": {"outbound": [0, 1]}}, "directions names zz, which is not a path"),
    ({"p": {}}, "p: directions [] are not some of outbound, return"),
    ({"p": {"outbound": [0, 1], "inbound": [2, 3]}},
     "p: directions ['inbound', 'outbound'] are not some of outbound, return"),
    ({"p": {"outbound": [0, 1], "return": [3, 3]}},
     "p: stretches {'outbound': [0, 1], 'return': [3, 3]} do not cover positions 0 to 3 in order"),
    ({"p": {"outbound": [0, 1], "return": [3, 4]}},
     "p: stretches {'outbound': [0, 1], 'return': [3, 4]} do not cover positions 0 to 3 in order"),
    ({"p": {"outbound": [0, 2], "return": [0, 3]}},
     "p: stretches {'outbound': [0, 2], 'return': [0, 3]} do not cover positions 0 to 3 in order"),
    ({"p": {"outbound": [0, 3], "return": [1, 3]}},
     "p: stretches {'outbound': [0, 3], 'return': [1, 3]} do not cover positions 0 to 3 in order"),
    ({"p": {"outbound": [0, 3], "return": [0, 3]}},
     "p: stretches {'outbound': [0, 3], 'return': [0, 3]} do not cover positions 0 to 3 in order"),
    ({"p": {"outbound": [0, 3], "return": [1, 2]}},
     "p: stretches {'outbound': [0, 3], 'return': [1, 2]} do not cover positions 0 to 3 in order"),
    ({"p": {"outbound": [1, 2], "return": [2, 3]}},
     "p: stretches {'outbound': [1, 2], 'return': [2, 3]} do not cover positions 0 to 3 in order"),
    ({"p": {"outbound": [0, 1], "return": [1, 2]}},
     "p: stretches {'outbound': [0, 1], 'return': [1, 2]} do not cover positions 0 to 3 in order"),
    ({"p": {"outbound": [0, 0], "return": [0, 3]}},
     "p: stretches {'outbound': [0, 0], 'return': [0, 3]} do not cover positions 0 to 3 in order"),
    ({"p": {"outbound": [0, 3], "return": [3, 3]}},
     "p: stretches {'outbound': [0, 3], 'return': [3, 3]} do not cover positions 0 to 3 in order"),
    # Gate try 1 survivors (campus_graph.py:179-180): a stretch before the first position, past
    # the last, and one that runs backwards but otherwise tiles the path.
    ({"p": {"outbound": [-1, 1], "return": [2, 3]}},
     "p: stretches {'outbound': [-1, 1], 'return': [2, 3]} do not cover positions 0 to 3 in order"),
    ({"p": {"outbound": [0, 1], "return": [2, 4]}},
     "p: stretches {'outbound': [0, 1], 'return': [2, 4]} do not cover positions 0 to 3 in order"),
    ({"p": {"outbound": [0, -1], "return": [0, 3]}},
     "p: stretches {'outbound': [0, -1], 'return': [0, 3]} do not cover positions 0 to 3 in order"),
])
def test_r15_wrong_directions_are_refused(tmp_path, directions, problem):
    routes = _routes(tmp_path, {"p": ["a", "b", "c", "d"]}, directions)
    assert _refused(load_directions, "E", routes) == [problem]


# R15: every problem is listed at once, not just the first.
def test_r15_every_direction_problem_is_listed(tmp_path):
    routes = _routes(tmp_path, {"p": ["a", "b"], "q": ["a", "b", "c"]},
                     {"q": {"outbound": [0, 1], "return": [2, 2]}, "zz": {}})
    assert _refused(load_directions, "E", routes) == [
        "directions names zz, which is not a path", "p has no directions",
        "q: stretches {'outbound': [0, 1], 'return': [2, 2]} do not cover positions 0 to 2 in order"]


# R15, TC192: the stretches may meet at the turning stop, start one position apart (a turn where
# the bus picks nobody up), or share the stops before the turn where people going home already
# get on (T06 and T08): all cover the path. One position left out between them is a gap.
@pytest.mark.parametrize(("out", "ret"), [
    ([0, 1], [1, 5]), ([0, 1], [2, 5]), ([0, 3], [2, 5]), ([0, 3], [1, 5]), ([0, 4], [1, 5])])
def test_r15_stretches_meet_share_stops_or_follow_on(tmp_path, out, ret):
    routes = _routes(tmp_path, {"p": list("abcdef")}, {"p": {"outbound": out, "return": ret}})
    assert load_directions("E", routes)["p"] == {OUT: tuple(out), RET: tuple(ret)}
    routes = _routes(tmp_path, {"p": list("abcdef")}, {"p": {"outbound": [0, 1], "return": [3, 5]}})
    assert _refused(load_directions, "E", routes) == [
        "p: stretches {'outbound': [0, 1], 'return': [3, 5]} do not cover positions 0 to 5 in order"]


# R15: a long path's last position is compared by value (gate try 1 survivor,
# campus_graph.py:179 `!=` -> `is not`: CPython shares small whole numbers, so only a path
# past 256 stops tells them apart).
def test_r15_a_long_path_ending_at_its_last_position_loads(tmp_path):
    stops = [f"s{i}" for i in range(300)]
    routes = _routes(tmp_path, {"p": stops}, {"p": {"outbound": [0, 150], "return": [151, 299]}})
    assert load_directions("E", routes)["p"] == {"outbound": (0, 150), "return": (151, 299)}


P, S = load_paths("E"), load_directions("E")


# TC157: the direction comes from the destination the student picked, on the stop's own
# route: CP -> T02 is outbound, CP -> KDOJ is return, KTC -> N24 is return (module 02).
@pytest.mark.parametrize(("stop", "destination", "direction"), [
    ("cp", "cluster_t02", OUT), ("cp", "kdoj", RET), ("ktc", "n24", RET),
    ("kdoj", "klg", OUT), ("klg", "kdoj", RET), ("cp", "jalan_amal_1", OUT), ("jalan_amal_1", "cp", RET),
    ("cluster_t02", "cluster_t08", OUT), ("cluster_t02", "ktc", RET),          # T02 is in both legs
    ("cp", "kolej_9_10", OUT), ("kolej_9_10", "kdoj", RET), ("kolej_9_10", "ktc", RET),  # weekend
    ("kdse", "cluster_t08", OUT),
    # Samy, 19 Dec 2026: the bus picks people up at T08 going home, so T08 is in both legs.
    ("cluster_t08", "kdoj", RET), ("cluster_t08", "cluster_t02", RET), ("kdoj", "cluster_t08", OUT),
    ("cluster_t02", "cluster_t08", OUT), ("cluster_t08", "ktc", RET),
])
def test_tc157_direction_from_stop_and_destination(stop, destination, direction):
    assert direction_of(P, S, stop, destination) == direction
    assert directions_between(P, S, stop, destination) == {direction}


# TC160: no destination, or one that lies ahead on no path of the route from this stop, is
# direction unknown: N24 and Jalan Amal are never on one path together, nor the Cluster and
# K9/10; a stop off the route; the stop itself.
@pytest.mark.parametrize(("stop", "destination"), [
    ("cp", None), ("cluster_t08", "kolej_9_10"), ("n24", "jalan_amal_1"),
    ("cluster_t02", "kolej_9_10"), ("cp", "pku"), ("pku", "cp"), ("cp", "cp"), ("kdoj", "kdoj"),
])
def test_tc160_direction_unknown(stop, destination):
    assert direction_of(P, S, stop, destination) is None
    assert directions_between(P, S, stop, destination) == frozenset()


# TC157, point 3: on the small network no stop and destination fit both directions; and the
# full list of pairs with no direction, for Samy: the 8 that no one Bus E path serves (N24
# and Jalan Amal, or the Cluster or Jalan Amal and K9/10, on one path). Round 2 (Samy, 19 Dec
# 2026): T08 is in the return stretch too, so the 9 pairs from T08 but T08 -> K9/10 now have
# a direction. N24 -> K9/10 has one too: the weekend path runs N24, KTC, K9/10.
def test_tc157_no_pair_fits_both_ways_and_the_unknown_pairs():
    assert both_ways_pairs(P, S) == []
    stops = sorted({s for path in P.values() for s in path})
    unknown = [(a, b) for a in stops for b in stops if a != b and direction_of(P, S, a, b) is None]
    assert unknown == [
        ("cluster_t02", "kolej_9_10"), ("cluster_t08", "kolej_9_10"),
        ("jalan_amal_1", "kolej_9_10"), ("jalan_amal_1", "n24"),
        ("kolej_9_10", "cluster_t02"), ("kolej_9_10", "cluster_t08"), ("kolej_9_10", "jalan_amal_1"),
        ("n24", "jalan_amal_1"),
    ]
    assert len(stops) * (len(stops) - 1) - len(unknown) == 82
    assert direction_of(P, S, "n24", "kolej_9_10") == OUT


# TC157, point 3: where both directions fit, nothing is picked silently: the lookup refuses
# and both_ways_pairs lists the pair (here a path that passes b twice, once each way).
def test_tc157_both_directions_fitting_is_never_picked_silently(tmp_path):
    paths = {"p": ("a", "b", "c", "b", "a")}
    stretches = {"p": {OUT: (0, 2), RET: (2, 4)}}
    assert directions_between(paths, stretches, "b", "c") == {OUT}
    assert directions_between(paths, stretches, "c", "a") == {RET}
    two_paths = {"p": ("a", "b", "c"), "q": ("a", "b", "c")}
    both = {"p": {OUT: (0, 2)}, "q": {RET: (0, 2)}}
    assert both_ways_pairs(two_paths, both) == [("a", "b"), ("a", "c"), ("b", "c")]
    with pytest.raises(ValueError, match="a -> c lies ahead in both directions"):
        direction_of(two_paths, both, "a", "c")
    assert direction_of(two_paths, both, "c", "a") is None


# TC192, TC157: the stretches share c and d, the last stops on the way out, as T06 and T08 on Bus
# E. c -> d is one visit of one bus, so it is not two directions: it is `return`, the way a bus at c
# already has. b -> d starts before the shared stops, so it is only `outbound`.
def test_tc192_one_visit_in_both_stretches_is_going_home():
    paths, stretches = {"p": tuple("abcdba")}, {"p": {OUT: (0, 3), RET: (2, 5)}}
    ways = {pair: directions_between(paths, stretches, *pair) for pair in ("cd", "bd", "bc", "cb", "ab", "ba")}
    assert ways == {"cd": {RET}, "bd": {OUT}, "bc": {OUT}, "cb": {RET}, "ab": {OUT}, "ba": {RET}}
    assert direction_of(paths, stretches, "c", "d") == RET
    assert both_ways_pairs(paths, stretches) == []


# TC192, TC157 point 3: the same two stops the same way round on two different visits is a real
# choice of two buses, shared stops or not: it still raises.
def test_tc192_two_different_visits_still_raise():
    paths, stretches = {"p": tuple("abcdxabk")}, {"p": {OUT: (0, 3), RET: (2, 7)}}
    assert directions_between(paths, stretches, "a", "b") == {OUT, RET}
    assert both_ways_pairs(paths, stretches) == [("a", "b")]
    with pytest.raises(ValueError, match="a -> b lies ahead in both directions"):
        direction_of(paths, stretches, "a", "b")
    assert direction_of(paths, stretches, "c", "d") == RET


# TC157: a stop visited twice inside one stretch: any later visit of the destination counts.
def test_tc157_a_stop_twice_in_a_stretch_uses_its_first_visit():
    paths = {"p": ("a", "b", "a", "c")}
    assert direction_of(paths, {"p": {OUT: (0, 3)}}, "a", "b") == OUT
    assert direction_of(paths, {"p": {OUT: (1, 3)}}, "a", "b") is None      # b is before this a
    assert direction_of(paths, {"p": {OUT: (0, 2)}}, "a", "c") is None      # c is past the stretch


# TC157: the lookup the Stop Agent's caller passes in, built once from the routes file. A
# route the file does not have (no route data yet) is direction unknown.
def test_tc157_direction_finder_reads_the_routes_file(tmp_path):
    find = direction_finder()
    assert find("E", "cp", "cluster_t02") == OUT and find("E", "cp", "kdoj") == RET
    assert find("E", "cp", None) is None and find("B", "cp", "kdoj") is None
    routes = _routes(tmp_path, {"x": ["a", "b", "c"]}, {"x": {"return": [0, 2]}})
    assert direction_finder(routes)("E", "a", "c") == RET
    assert direction_finder(routes)("_about", "a", "c") is None


# TC159: get_eta takes an optional direction: only a visit of the target inside that
# direction's stretch counts. An E2 on its way home asked for KLG outbound has no ETA: its
# next KLG visit is going home. Asked for KLG going home, or with no direction, it is 9 min
# (CP -> KDSE 6 + KDSE -> KLG 3), exactly as before.
def test_tc159_an_e2_going_home_has_no_eta_for_klg_outbound():
    G, path = build_corridor_e_graph(), VIA_JALAN_AMAL
    cp_home = 11
    assert path[cp_home] == "cp"
    stretches = load_directions("E")["via_jalan_amal"]
    assert get_eta(G, path, cp_home, "klg", direction=OUT, stretches=stretches) is None
    assert get_eta(G, path, cp_home, "klg", direction=RET, stretches=stretches) == 9
    assert get_eta(G, path, cp_home, "klg") == 9


# TC159: a bus on its way out asked for a stop going home is timed to the return visit, past
# the one still ahead outbound; asked outbound, to the outbound one. From KDOJ: T02 outbound
# is 23 min, T02 going home 29 (via T08 and the loop); KTC outbound 19, going home 33.
def test_tc159_eta_to_the_visit_in_the_asked_direction():
    G = build_corridor_e_graph()
    s = WEEKDAY_STRETCHES
    assert get_eta(G, VIA_N24, 0, "cluster_t02", direction=OUT, stretches=s) == 23
    assert get_eta(G, VIA_N24, 0, "cluster_t02", direction=RET, stretches=s) == 29
    assert get_eta(G, VIA_N24, 0, "ktc", direction=OUT, stretches=s) == 19
    assert get_eta(G, VIA_N24, 0, "ktc", direction=RET, stretches=s) == 33
    assert get_eta(G, VIA_N24, 5, "klg", direction=OUT, stretches=s) is None   # behind the bus
    assert get_eta(G, VIA_N24, 7, "cluster_t08", direction=OUT, stretches=s) == 0   # at it, last stop
    assert get_eta(G, VIA_N24, 14, "kdoj", direction=RET, stretches=s) == 0
    weekend = load_directions("E")["weekend_k9_10_via_n24"]
    for direction in (OUT, RET):                                     # K9/10 is in both legs
        assert get_eta(G, WEEKEND, 6, "kolej_9_10", direction=direction, stretches=weekend) == 0


# TC159 (Samy, 19 Dec 2026): the bus picks people up at T08 going home. A bus on its way out,
# before T08, gives an arrival time at T08 for someone going home; a bus already past T08 (on
# the return, from T02 on) gives none. Via N24 from KDOJ T08 is 26 min, from KTC 7, from
# T02 outbound 3; at T08 itself 0, either way.
def test_tc159_t08_going_home_is_ahead_of_a_bus_still_on_its_way_out():
    G = build_corridor_e_graph()
    for variant in CLUSTER_PATHS:
        path, s = EXPECTED_PATHS[variant], EXPECTED_STRETCHES[variant]
        t08 = path.index("cluster_t08")
        for at in range(t08 + 1):
            going_home = get_eta(G, path, at, "cluster_t08", direction=RET, stretches=s)
            assert going_home == get_eta(G, path, at, "cluster_t08", direction=OUT, stretches=s)
            assert going_home == _plain_travel_time(path, at, t08)
        for at in range(t08 + 1, len(path)):
            assert get_eta(G, path, at, "cluster_t08", direction=RET, stretches=s) is None
    s = WEEKDAY_STRETCHES
    assert [get_eta(G, VIA_N24, at, "cluster_t08", direction=RET, stretches=s) for at in (0, 5, 6, 7)] == [
        26, 7, 3, 0]
    assert get_eta(G, VIA_N24, 8, "cluster_t08", direction=RET, stretches=s) is None   # T02, going home
    assert get_eta(G, VIA_N24, 7, "kdoj", direction=RET, stretches=s) == 26           # T08 -> KDOJ


# TC159: the direction still honours calls_at (an E5 never stops at KLG, either way).
def test_tc159_direction_and_calls_at_together():
    G, path = build_corridor_e_graph(), EXPECTED_PATHS["via_n24_kdoj_only"]
    calls = frozenset(KDOJ_ONLY_CALLS["via_n24_kdoj_only"])
    assert get_eta(G, path, 0, "klg", calls, direction=RET, stretches=WEEKDAY_STRETCHES) is None
    assert get_eta(G, path, 0, "kdoj", calls, direction=RET, stretches=WEEKDAY_STRETCHES) == 52


# TC159: a direction without this path's stretches, or one they don't have, is the caller's
# mistake, not "no ETA".
@pytest.mark.parametrize(("direction", "stretches"), [
    (OUT, None), (RET, {OUT: (0, 7)}), ("inbound", WEEKDAY_STRETCHES)])
def test_tc159_a_direction_needs_its_stretch(direction, stretches):
    with pytest.raises(ValueError, match=f"no {direction} stretch"):
        get_eta(build_corridor_e_graph(), VIA_N24, 0, "cp", direction=direction, stretches=stretches)


# R13, TC136 (property): the same for a call with a direction, with or without calls_at: queues
# on the map change nothing, whether the answer is a time or None (Stage 4, 22 Dec 2026).
@given(
    variant=st.sampled_from(sorted(EXPECTED_PATHS)),
    direction=st.sampled_from(DIRECTIONS),
    data=st.data(),
    queues=st.dictionaries(st.sampled_from(sorted({n for e in EXPECTED_EDGES for n in e})),
                           st.integers(0, 500)),
)
def test_r13_eta_with_a_direction_never_depends_on_any_queue(variant, direction, data, queues):
    path, stretches = EXPECTED_PATHS[variant], EXPECTED_STRETCHES[variant]
    at = data.draw(st.integers(0, len(path) - 1), label="at")
    target = data.draw(st.sampled_from(sorted(set(path))), label="target")
    calls_at = data.draw(st.none() | st.frozensets(st.sampled_from(sorted(set(path)))), label="calls_at")
    empty, busy = build_corridor_e_graph(), build_corridor_e_graph()
    _put_queues_on(busy, queues)
    ask = {"direction": direction, "stretches": stretches}
    assert get_eta(busy, path, at, target, calls_at, **ask) == get_eta(empty, path, at, target, calls_at, **ask)


# TC159 (property): with a direction the ETA is the time to the first visit of the target at
# or after the bus and inside that direction's stretch; None if there is none. Directions
# are keyword-only, so no caller can pass one in calls_at's place.
@given(variant=st.sampled_from(sorted(EXPECTED_PATHS)), direction=st.sampled_from(DIRECTIONS),
       data=st.data())
def test_tc159_eta_within_a_direction_is_the_first_visit_in_its_stretch(variant, direction, data):
    path, stretch = EXPECTED_PATHS[variant], EXPECTED_STRETCHES[variant]
    lo, hi = stretch[direction]
    at = data.draw(st.integers(0, len(path) - 1), label="at")
    target = data.draw(st.sampled_from(sorted(set(path))), label="target")
    visits = [j for j in range(at, len(path)) if path[j] == target and lo <= j <= hi]
    expected = _plain_travel_time(path, at, visits[0]) if visits else None
    G = build_corridor_e_graph()
    assert get_eta(G, path, at, target, direction=direction, stretches=stretch) == expected
    assert get_eta(G, path, at, target, None, direction=None, stretches=stretch) == get_eta(G, path, at, target)
    with pytest.raises(TypeError):
        get_eta(G, path, at, target, None, direction)  # type: ignore[misc]
