"""Tests for where the stops are (route_map/stops.py; Block 3 task 2; R3, R15)."""

import json
from dataclasses import FrozenInstanceError

import pytest

from config.thresholds import CAMPUS_LAT, CAMPUS_LNG
from route_map.campus_graph import load_paths
from route_map.stops import Stop, StopsError, distance_m, load_stops, on_campus, stop_at
from small_network import STOPS_FILE, small

# The small, frozen network in place of config/ (tests/small_network.py).
load_paths, load_stops = small(load_paths), small(load_stops)

BOX = "is not on campus (lat 1.53 to 1.58, lng 103.61 to 103.66)"


def stops_file(tmp_path, change):
    data = json.loads(STOPS_FILE.read_text())
    change(data)
    path = tmp_path / "stops.json"
    path.write_text(json.dumps(data))
    return path


def refused(path):
    with pytest.raises(StopsError) as caught:
        load_stops(path)
    return str(caught.value).splitlines()


# R3, R15: the shipped file loads: the 10 Bus E stops, 80 m, and 100 m at CP.
def test_r3_the_shipped_stops():
    stops = load_stops()
    assert set(stops) == {s for path in load_paths("E").values() for s in path}
    assert len(stops) == 10
    assert stops["cp"] == Stop("cp", "CP", 1.5590, 103.6370, 100)
    assert {s.geofence_radius_m for k, s in stops.items() if k != "cp"} == {80}


# R15: a stop's record never changes in place.
def test_r15_a_stop_is_frozen():
    with pytest.raises(FrozenInstanceError):
        load_stops()["cp"].lat = 0


# R15: a misspelt stop is both a stop with no location and a location no route uses. Every
# problem is listed at once.
def test_r15_every_problem_is_listed(tmp_path):
    def change(data):
        data["ktcc"] = data.pop("ktc")
        data["a_stop"] = data.pop("n24")
        data["kdoj"]["lat"], data["kdoj"]["lng"] = data["kdoj"]["lng"], data["kdoj"]["lat"]
        data["klg"]["radius"] = data["klg"].pop("geofence_radius_m")
        data["cp"]["geofence_radius_m"] = 0
        data["_note"] = "names starting with _ are for people"
    assert refused(stops_file(tmp_path, change)) == [
        f"stops.json: kdoj: lat 103.6285, lng 1.5548 {BOX}",
        "stops.json: klg: 'radius' is not a field (name, lat, lng, geofence_radius_m)",
        "stops.json: klg: no 'geofence_radius_m'",
        "stops.json: cp: geofence_radius_m 0 is not a number above 0",
        "stops.json: ktc is on a path in the routes file but has no location here",
        "stops.json: n24 is on a path in the routes file but has no location here",
        "stops.json: a_stop is on no path in the routes file",
        "stops.json: ktcc is on no path in the routes file"]


# R15: each field on its own: what is refused.
@pytest.mark.parametrize(("field", "value", "why"), [
    ("lat", 1.5, f"lat 1.5, lng 103.637 {BOX}"),
    ("lat", True, f"lat True, lng 103.637 {BOX}"),
    ("lat", "1.559", f"lat '1.559', lng 103.637 {BOX}"),
    ("lng", None, f"lat 1.559, lng None {BOX}"),
    ("lng", float("nan"), f"lat 1.559, lng nan {BOX}"),
    ("geofence_radius_m", -80, "geofence_radius_m -80 is not a number above 0"),
    ("geofence_radius_m", True, "geofence_radius_m True is not a number above 0"),
    ("geofence_radius_m", "80", "geofence_radius_m '80' is not a number above 0"),
    ("geofence_radius_m", float("inf"), "geofence_radius_m inf is not a number above 0"),
    ("name", " ", "name ' ' is not a name"),
    ("name", 9, "name 9 is not a name"),
])
def test_r15_a_bad_field_is_refused(tmp_path, field, value, why):
    path = stops_file(tmp_path, lambda data: data["cp"].update({field: value}))
    assert refused(path) == [f"stops.json: cp: {why}"]


# R15: a missing field is one problem, not a crash.
@pytest.mark.parametrize("field", ["name", "lat", "lng", "geofence_radius_m"])
def test_r15_a_missing_field_is_refused(tmp_path, field):
    path = stops_file(tmp_path, lambda data: data["cp"].pop(field))
    assert refused(path) == [f"stops.json: cp: no {field!r}"]


# R15: a small radius that is not a whole number is fine.
def test_r15_a_radius_can_be_any_number_above_0(tmp_path):
    path = stops_file(tmp_path, lambda data: data["cp"].update(geofence_radius_m=0.5))
    assert load_stops(path)["cp"].geofence_radius_m == 0.5


# R15: a stop listed twice is refused; plain JSON would keep only the last one.
def test_r15_a_stop_listed_twice_is_refused(tmp_path):
    path = tmp_path / "stops.json"
    path.write_text(STOPS_FILE.read_text().replace('"klg": {', '"kdoj": {}, "klg": {', 1))
    assert refused(path) == ["stops.json: 'kdoj' is listed more than once"]


# TC172, R3: the edges of the campus box count as on campus; (0, 0) is what a device with no fix sends.
def test_tc172_on_campus():
    (south, north), (west, east) = CAMPUS_LAT, CAMPUS_LNG
    assert on_campus(south, west)
    assert on_campus(north, east)
    assert not on_campus(0, 0)
    middle = ((south + north) / 2, (west + east) / 2)
    assert on_campus(*middle)
    assert not on_campus(south - 0.001, middle[1])
    assert not on_campus(north + 0.001, middle[1])
    assert not on_campus(middle[0], west - 0.001)
    assert not on_campus(middle[0], east + 0.001)


# R3: distances in metres. A degree of latitude is 111.2 km everywhere; one of longitude is half
# that at 60 degrees north.
def test_r3_distance():
    assert distance_m(0, 0, 1, 0) == pytest.approx(111_194.9266, abs=0.001)
    assert distance_m(60, 10, 60, 10.01) == pytest.approx(555.97, abs=0.1)
    assert distance_m(1.55, 103.63, 1.55, 103.63) == 0
    stops = load_stops()
    kdoj, klg = stops["kdoj"], stops["klg"]
    assert distance_m(kdoj.lat, kdoj.lng, klg.lat, klg.lng) == pytest.approx(157, abs=1)


# R3, rule 1: the nearest stop, if inside that stop's own radius; the edge is inside.
def test_r3_the_stop_a_position_is_at():
    step = 0.001                                             # about 111 m
    a = Stop("a", "A", 1.55, 103.63, 100)
    b = Stop("b", "B", 1.55 + 2 * step, 103.63, 300)         # its circle covers all of a's
    assert stop_at([a, b], 1.55 + 0.5 * step, 103.63) == "a"
    assert stop_at([b, a], 1.55 + 0.5 * step, 103.63) == "a"
    assert stop_at([a, b], 1.55 + 1.5 * step, 103.63) == "b"
    # Nearest to A but outside A's circle: at no stop, though B's circle reaches this far.
    assert stop_at([a, b], 1.55 + 0.95 * step, 103.63) is None
    edge = distance_m(1.55, 103.63, 1.551, 103.63)
    assert stop_at([Stop("c", "C", 1.55, 103.63, edge)], 1.551, 103.63) == "c"
    # Two stops in one place: no crash.
    assert stop_at([a, Stop("a2", "A2", 1.55, 103.63, 100)], 1.55, 103.63) == "a"
