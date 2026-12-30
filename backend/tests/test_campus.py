"""Tests for a path and everything that belongs to it (route_map/campus.py; Block 3 task 2)."""

import json
from dataclasses import FrozenInstanceError

import pytest

from route_map.campus import BACK_WITHIN, Road, load_campus
from route_map.campus_graph import build_graph, load_calls_at, load_directions, load_paths
from route_map.stops import load_stops
from small_network import ROUTES_FILE, STOPS_FILE, small

# The small, frozen network in place of config/ (tests/small_network.py).
build_graph, load_calls_at, load_directions, load_paths, load_campus, load_stops = map(
    small, (build_graph, load_calls_at, load_directions, load_paths, load_campus, load_stops))

CAMPUS = load_campus()
N24 = CAMPUS.road("E", "via_n24")
WEEKEND = CAMPUS.road("E", "weekend_k9_10_via_n24")
E5 = CAMPUS.road("E", "via_n24_kdoj_only")


def made_up(path, stretches=None, calls_at=None):
    return Road(tuple(path), stretches or {}, frozenset(calls_at or path), N24.graph)


# R13, R15: one lookup gives a path's stop list, stretches and calls together, each its own.
def test_r13_one_lookup_by_variant_name():
    assert CAMPUS.stops == load_stops()
    assert set(CAMPUS.roads) == {("E", name) for name in load_paths("E")}
    for (route, variant), road in CAMPUS.roads.items():
        assert road.path == load_paths(route)[variant]
        assert road.stretches == load_directions(route)[variant]
        assert road.calls_at == load_calls_at(route)[variant]
        assert set(road.graph.edges) == set(build_graph(route).edges)
    assert CAMPUS.road(None, None) is None
    assert CAMPUS.road("E", None) is None
    with pytest.raises(KeyError):
        CAMPUS.road("E", "via_the_moon")


# R15: both files can be given, and are checked.
def test_r15_the_files_can_be_swapped(tmp_path):
    routes, stops = tmp_path / "routes.json", tmp_path / "stops.json"
    data = json.loads(ROUTES_FILE.read_text())
    del data["E"]["paths"]["weekend_k9_10_via_n24"], data["E"]["directions"]["weekend_k9_10_via_n24"]
    routes.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="kolej_9_10 is on no path"):
        load_campus(routes_file=routes)
    where = json.loads(STOPS_FILE.read_text())
    del where["kolej_9_10"]
    where["cp"]["geofence_radius_m"] = 55
    stops.write_text(json.dumps(where))
    campus = load_campus(stops, routes)
    assert (len(campus.roads), campus.stops["cp"].geofence_radius_m) == (3, 55)


# TC177, R15: a path that does not come back to where it starts is refused: its end is not index 0.
def test_tc177_a_path_that_is_not_a_cycle_is_refused(tmp_path):
    data = json.loads(ROUTES_FILE.read_text())
    for variant, last in (("via_n24", 13), ("via_jalan_amal", 11)):
        del data["E"]["paths"][variant][last + 1 :]
        data["E"]["directions"][variant]["return"] = [7, last]
    routes = tmp_path / "routes.json"
    routes.write_text(json.dumps(data))
    with pytest.raises(ValueError) as caught:
        load_campus(routes_file=routes)
    assert str(caught.value).splitlines() == [
        "routes.json: route E: via_n24 starts at kdoj but ends at klg",
        "routes.json: route E: via_jalan_amal starts at kdoj but ends at cp"]


# R15: neither changes in place.
def test_r15_frozen():
    with pytest.raises(FrozenInstanceError):
        N24.path = ()
    with pytest.raises(FrozenInstanceError):
        CAMPUS.stops = {}


# TC177: the end of the cycle is the start of the next, on both lengths of path.
def test_tc177_the_end_of_the_cycle_is_index_0():
    assert [N24.place(k) for k in (0, 1, 13, 14)] == [0, 1, 13, 0]
    assert [WEEKEND.place(k) for k in (11, 12)] == [11, 0]
    assert [made_up("kabk").place(k) for k in (2, 3)] == [2, 0]


# TC174: the closest visit; of two equally far, the one ahead (T02 after T08).
@pytest.mark.parametrize(("stop", "index", "visit"), [
    ("klg", 2, 1), ("klg", 12, 13), ("cluster_t02", 7, 8), ("cluster_t02", 6, 6), ("ktc", 6, 5),
    ("ktc", 7, 9), ("kdoj", 6, 0), ("kdoj", 13, 14), ("cluster_t08", 1, 7),
])
def test_tc174_the_closest_visit(stop, index, visit):
    assert N24.closest_visit(stop, index) == visit


# TC175: what two stops in a row say about the direction, from nothing else.
@pytest.mark.parametrize(("before", "stop", "index"), [
    ("ktc", "n24", 10), ("ktc", "cluster_t02", 6), ("cluster_t02", "ktc", 9), ("n24", "ktc", 5),
    ("kdse", "klg", 13), ("klg", "kdse", 2), ("n24", "cluster_t02", 6), ("cp", "klg", 13),
    (None, "ktc", None), ("ktc", "ktc", None), ("ktc", "".join(["k", "tc"]), None),
    (None, "jalan_amal_1", None), ("ktc", "jalan_amal_1", None),
    (None, "cluster_t08", 7), ("ktc", "cluster_t08", 7), ("cluster_t08", "cluster_t08", 7),
    (None, "kdoj", 0), ("klg", "kdoj", 0),
])
def test_tc175_two_stops_in_a_row(before, stop, index):
    assert N24.place_after(before, stop) == index


# TC175: the same at weekends, where K9/10 is the stop passed once.
def test_tc175_at_weekends():
    assert WEEKEND.place_after(None, "kolej_9_10") == 6
    assert WEEKEND.place_after("ktc", "n24") == 8


# TC175: on a path that isn't there and back, the way round can go past the end of the cycle; and
# two visits equally far on settle nothing.
def test_tc175_made_up_paths():
    assert made_up("kaback").place_after("c", "a") == 1         # c 4 -> k 5 -> a 6, next cycle's 1
    assert made_up("kabxabyk").place_after("a", "b") is None    # b 2 or b 5, each one after an a
    assert made_up("kabxyabk").place_after("k", "b") == 2


# TC177, S2: the direction at every place: T08 is already going home, KDOJ is going out again.
def test_tc177_the_direction_at_each_place():
    assert [N24.direction(k) for k in range(14)] == ["outbound"] * 7 + ["return"] * 7
    assert [WEEKEND.direction(k) for k in range(12)] == ["outbound"] * 6 + ["return"] * 6


# S2: the next stop it calls at: an E5 leaving KDOJ drives past KLG and KDSE.
def test_s2_the_next_stop_it_calls_at():
    assert [N24.next_call(k) for k in (0, 7, 13)] == ["klg", "cluster_t02", "kdoj"]
    assert [E5.next_call(k) for k in (0, 1, 2, 3, 11, 13)] == ["cp", "cp", "cp", "n24", "kdoj", "kdoj"]
    assert made_up("kabk", calls_at="a").next_call(1) is None


# R13, TC177: travel times come from this path's own tables.
def test_r13_minutes_and_eta():
    assert [N24.minutes(k) for k in (0, 2, 3, 13)] == [3, 6, 4, 3]
    assert (N24.eta(0, "klg"), N24.eta(1, "klg"), N24.eta(2, "klg"), N24.eta(14, "klg")) == (3, 0, 43, None)
    assert E5.eta(0, "klg") is None
    assert N24.eta(8, "klg", "outbound") is None
    assert N24.eta(8, "klg", "return") == 20


# R3: the visit of a stop before a place: the one just passed, and round the end of the cycle for KDOJ's side.
@pytest.mark.parametrize(("stop", "index", "visit"), [
    ("ktc", 6, 5), ("ktc", 10, 9), ("ktc", 5, 9), ("klg", 0, 13), ("klg", 2, 1), ("kdoj", 1, 0), ("cluster_t08", 3, 7)])
def test_r3_the_visit_before(stop, index, visit):
    assert N24.visit_before(stop, index) == visit


# R3: where the road is back at the same stop within three places: round the Cluster, round K9/10, and through KDOJ.
def test_r3_round_again():
    assert BACK_WITHIN == 3
    assert {k: N24.round_again(k) for k in range(14) if N24.round_again(k)} == {6: (8,), 13: (1,)}
    assert {k: WEEKEND.round_again(k) for k in range(12) if WEEKEND.round_again(k)} == {5: (7,), 11: (1,)}
    assert made_up("abcadefga").round_again(0) == (3,)
    assert made_up("abcdaefga").round_again(0) == ()
