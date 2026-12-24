"""Tests for the fleet file and its loader (Block 2 Task 6; TC141, R15, R2, R4, R6, R9).

The shipped file, config/fleet.json, holds Samy's default of 17 Dec 2026: E1-E5 scheduled as
the timetable runs them, one separate spare S1. The loader's checks are exercised on copies
of it, changed one thing at a time and written to a temporary folder; each test names the
exact problem or warning it expects.
"""

import copy
import json
from dataclasses import FrozenInstanceError

import pytest

from route_map.fleet import (
    ROLES,
    Bus,
    Fleet,
    FleetError,
    PeakPeriod,
    WaitingSpot,
    load_fleet,
)
from route_map.timetable import TimetableError
from small_network import FLEET_FILE, ROUTES_FILE, TIMETABLE_FILE, small

# The small, frozen network in place of config/ (tests/small_network.py).
load_fleet = small(load_fleet)

SHIPPED = json.loads(FLEET_FILE.read_text())
WEEKDAYS = frozenset({"mon", "tue", "wed", "thu", "fri"})
S1_SPOTS = (WaitingSpot("morning_peak", "kdoj"), WaitingSpot("evening_peak", "cluster_t02"))
# Every stop where a Bus E leg starts in the shipped timetable (its 'start_stop').
E_STARTS = ("cluster_t02", "kdoj", "kolej_9_10")
SECTIONS = "seats_default, capacity_default, buses, peak_periods, control_points, drive_minutes, notes"


def _data():
    return copy.deepcopy(SHIPPED)


def _bus(data, bus_id):
    return next(b for b in data["buses"] if b["bus_id"] == bus_id)


def _write(tmp_path, data, name="fleet.json"):
    path = tmp_path / name
    path.write_text(json.dumps(data))
    return path


def _problems(tmp_path, data, **files):
    with pytest.raises(FleetError) as caught:
        load_fleet(_write(tmp_path, data), **files)
    return str(caught.value).splitlines()


def _routes_with_b(tmp_path, name="B"):
    """The shipped routes file plus a route ``name`` (Bus B) that is a copy of Bus E's road."""
    routes = json.loads(ROUTES_FILE.read_text())
    routes[name] = copy.deepcopy(routes["E"])
    return _write(tmp_path, routes, "routes.json")


def _timetable(tmp_path, buses):
    """A one-leg-per-bus timetable: each bus in ``buses`` ({bus_id: corridor}) leaves KDOJ at 07:00."""
    data = {
        "effective_from": "2027-03-01",
        "service_days": {"weekday": sorted(WEEKDAYS)},
        "buses": {bus_id: {"corridor_id": route, "runs": [
            {"days": "weekday", "path_variant": "via_n24", "direction": "outbound",
             "start": 0, "start_stop": "kdoj", "end": 7, "end_stop": "cluster_t08", "at": ["07:00"]}]}
            for bus_id, route in buses.items()},
    }
    return _write(tmp_path, data, "timetable.json")


# --- The shipped file: Samy's default (17 Dec 2026) ---

# R15: the fleet is data: it loads from config/fleet.json, with nothing missing or guessed
# beyond the placeholders its notes name (no warnings).
def test_r15_the_shipped_fleet_loads():
    fleet = load_fleet()
    assert FLEET_FILE.name == "fleet.json"
    assert isinstance(fleet, Fleet)
    assert fleet.warnings == ()
    assert ROLES == ("scheduled", "spare")


# R15 (Samy, 17 Dec 2026): E1-E5 scheduled on Bus E, as the timetable runs them; one separate
# spare, S1, with no 'serves' (Samy, 18 Dec 2026), so it serves every route: today, Bus E; no E6.
def test_r15_e1_to_e5_are_scheduled_and_s1_is_the_one_spare():
    assert "serves" not in _bus(SHIPPED, "S1")
    fleet = load_fleet()
    assert [b.bus_id for b in fleet.with_role("scheduled")] == ["E1", "E2", "E3", "E4", "E5"]
    assert {b.corridor_id for b in fleet.with_role("scheduled")} == {"E"}
    assert fleet.with_role("spare") == [
        Bus("S1", "spare", None, 28, 45, True, frozenset({"E"}), S1_SPOTS)]
    assert fleet.with_role("driver") == []


# R4: every bus has 28 seats (the placeholder default; no bus gives its own number).
def test_r4_every_shipped_bus_has_28_seats():
    assert SHIPPED["seats_default"] == 28
    assert {b.seats for b in load_fleet().buses} == {28}


# R2: every bus has a door counter, the spare too (Samy, 23 Dec 2026: required for the full
# system; the demo runs this way). An assumption: as far as we know UTM has none today.
def test_r2_every_shipped_bus_has_a_door_counter():
    assert {b.has_door_counter for b in load_fleet().buses} == {True}


# R2: every bus holds 45, seats plus standing room (a placeholder; no bus gives its own number).
def test_r2_every_shipped_bus_has_a_capacity_of_45():
    assert SHIPPED["capacity_default"] == 45
    assert {b.capacity for b in load_fleet().buses} == {45}


# R9: control points and peak periods (02's sketch): KDOJ and Cluster T02 on Bus E; peaks
# 07:00-09:30 and 16:30-18:15, Monday to Friday.
def test_r9_control_points_and_peak_periods():
    fleet = load_fleet()
    assert fleet.control_points == {"E": ("kdoj", "cluster_t02")}
    assert fleet.peak_periods == (PeakPeriod("morning_peak", WEEKDAYS, 420, 570),
                                  PeakPeriod("evening_peak", WEEKDAYS, 990, 1095))


# R6: the spare has a drive time from each waiting spot to every stop where a Bus E leg
# starts (placeholders copied from the route map's travel times).
def test_r6_the_spare_can_reach_every_bus_e_start_from_each_spot():
    fleet = load_fleet()
    assert fleet.drive_minutes == {"kdoj": {"kdoj": 0, "cluster_t02": 23, "kolej_9_10": 23},
                                   "cluster_t02": {"kdoj": 23, "cluster_t02": 0, "kolej_9_10": 8}}
    for spot in fleet.bus("S1").waiting_spots:
        assert sorted(fleet.drive_minutes[spot.stop]) == list(E_STARTS)


# R15: a bus is looked up by its ID; an unknown ID is a KeyError. Every loaded record is frozen.
def test_r15_a_bus_by_id_and_records_are_frozen():
    fleet = load_fleet()
    assert fleet.bus("E3") == Bus("E3", "scheduled", "E", 28, 45, True, frozenset(), ())
    with pytest.raises(KeyError):
        fleet.bus("E6")
    for record, field in [(fleet.bus("E1"), "seats"), (fleet.bus("S1").waiting_spots[0], "stop"),
                          (fleet.peak_periods[0], "start"), (fleet, "warnings")]:
        with pytest.raises(FrozenInstanceError):
            setattr(record, field, None)


# --- TC141: adding a bus is adding a record ---

# TC141, R15: a new scheduled bus in the file is in the loaded fleet, no code change (its Bus
# Agent record: test_bus_agent.py). It has no legs in the timetable, so the loader says so.
def test_tc141_a_new_scheduled_bus_appears(tmp_path):
    data = _data()
    data["buses"].append({"bus_id": "E6", "role": "scheduled", "corridor_id": "E",
                          "has_door_counter": True, "seats": 40})
    fleet = load_fleet(_write(tmp_path, data))
    assert fleet.buses[-1] == Bus("E6", "scheduled", "E", 40, 45, True, frozenset(), ())
    assert len(fleet.with_role("scheduled")) == 6
    assert fleet.warnings == ("E6 is scheduled on Bus E but has no legs in the timetable",)


# TC141, R15: a second spare is in the loaded spare pool, no code change.
def test_tc141_a_new_spare_appears(tmp_path):
    data = _data()
    data["buses"].append({"bus_id": "S2", "role": "spare", "has_door_counter": False,
                          "serves": ["E"], "waiting_spots": [{"period": "morning_peak", "stop": "cp"}],
                          "note": "for people"})
    data["drive_minutes"]["cp"] = {"kdoj": 6, "cluster_t02": 17, "kolej_9_10": 17}
    fleet = load_fleet(_write(tmp_path, data))
    assert [b.bus_id for b in fleet.with_role("spare")] == ["S1", "S2"]
    assert fleet.bus("S2").waiting_spots == (WaitingSpot("morning_peak", "cp"),)
    assert fleet.warnings == ()


# --- Across the fleet and the timetable ---

# R15: a bus in the timetable that the fleet does not have refuses the file.
def test_r15_a_timetable_bus_missing_from_the_fleet_is_refused(tmp_path):
    data = _data()
    data["buses"] = [b for b in data["buses"] if b["bus_id"] != "E5"]
    assert _problems(tmp_path, data) == ["E5 has 14 legs in the timetable but is not in the fleet"]


# R15: a spare has no legs: a spare that is on the timetable refuses the file.
def test_r15_a_spare_with_legs_is_refused(tmp_path):
    data = _data()
    e4 = _bus(data, "E4")
    e4.update(role="spare", serves=["E"])
    del e4["corridor_id"]
    assert _problems(tmp_path, data) == ["E4 is a spare but has 19 legs in the timetable"]


# R15: a timetable bus is a scheduled bus of the fleet on the same route, either way round.
@pytest.mark.parametrize(("in_timetable", "in_fleet"), [("E", "B"), ("B", "E")])
def test_r15_a_bus_on_the_wrong_route_is_refused(tmp_path, in_timetable, in_fleet):
    routes = _routes_with_b(tmp_path)
    timetable = _timetable(tmp_path, {"E1": in_timetable})
    data = _data()
    data["buses"] = [{"bus_id": "E1", "role": "scheduled", "corridor_id": in_fleet,
                      "has_door_counter": False}]
    assert _problems(tmp_path, data, routes_file=routes, timetable_file=timetable) == [
        f"E1 runs Bus {in_timetable} in the timetable but Bus {in_fleet} in the fleet"]


# R15: the same bus on the same route in both files loads; a scheduled bus with no legs warns,
# a spare with no legs is what a spare is. The route's name has two letters, so the two files
# give two equal strings, not one shared object: routes are compared by value.
def test_r15_matching_files_load_and_a_bus_with_no_legs_warns(tmp_path):
    routes = _routes_with_b(tmp_path, "BB")
    timetable = _timetable(tmp_path, {"B1": "BB"})
    data = _data()
    data["buses"] = [{"bus_id": "B1", "role": "scheduled", "corridor_id": "BB", "has_door_counter": False},
                     {"bus_id": "B2", "role": "scheduled", "corridor_id": "BB", "has_door_counter": False},
                     {"bus_id": "S9", "role": "spare", "serves": ["BB"], "has_door_counter": False}]
    fleet = load_fleet(_write(tmp_path, data), routes, timetable)
    assert [b.bus_id for b in fleet.buses] == ["B1", "B2", "S9"]
    assert fleet.warnings == ("B2 is scheduled on Bus BB but has no legs in the timetable",)


# R15: a bad timetable is the timetable's own error, raised before the fleet is read.
def test_r15_a_bad_timetable_raises_its_own_error(tmp_path):
    timetable = json.loads(TIMETABLE_FILE.read_text())
    timetable["buses"]["E1"]["runs"][0]["path_variant"] = "nowhere"
    with pytest.raises(TimetableError):
        load_fleet(timetable_file=_write(tmp_path, timetable, "timetable.json"))


# --- Bus records: wrong data refuses the file, listing every problem ---

# R15: bus IDs are unique.
def test_r15_a_duplicate_bus_id_is_refused(tmp_path):
    data = _data()
    data["buses"].append(copy.deepcopy(_bus(data, "E2")))
    assert _problems(tmp_path, data) == ["bus_id 'E2' is used twice"]


# R4: seats are a whole number, at least 1, from the bus or the file's default.
@pytest.mark.parametrize("seats", [0, -1, True, "28", 27.5])
def test_r4_seats_below_one_or_not_a_number_are_refused(tmp_path, seats):
    data = _data()
    _bus(data, "E1")["seats"] = seats
    assert _problems(tmp_path, data) == [f"bus 'E1': seats {seats!r} is not a whole number of at least 1"]


# R4: one seat is allowed; a bus's own number wins over the default; the default is used otherwise.
def test_r4_a_bus_can_have_its_own_seats(tmp_path):
    data = _data()
    data["seats_default"] = 1
    _bus(data, "E2")["seats"] = 35
    fleet = load_fleet(_write(tmp_path, data))
    assert [b.seats for b in fleet.buses] == [1, 35, 1, 1, 1, 1]


# R4: a bad default is reported for every bus that relies on it.
def test_r4_a_bad_default_is_reported_per_bus(tmp_path):
    data = _data()
    data["seats_default"] = 0
    data["buses"] = data["buses"][:2]
    data["buses"][1]["seats"] = 30
    assert _problems(tmp_path, data)[0] == "bus 'E1': seats 0 is not a whole number of at least 1"
    assert not any("'E2'" in p for p in _problems(tmp_path, data))


# R2: capacity is a whole number, at least 1, from the bus or the file's default.
@pytest.mark.parametrize("capacity", [0, -1, True, "45", 45.5, None])
def test_r2_a_capacity_that_is_not_a_whole_number_is_refused(tmp_path, capacity):
    data = _data()
    _bus(data, "E1")["capacity"] = capacity
    assert _problems(tmp_path, data) == [
        f"bus 'E1': capacity {capacity!r} is not a whole number of at least 1"]


# R2: a bus's own capacity wins over the default; as many as its seats is allowed (nobody may
# stand), down to 1.
def test_r2_a_bus_can_have_its_own_capacity(tmp_path):
    data = _data()
    _bus(data, "E2")["capacity"] = 60
    _bus(data, "E3")["capacity"] = 28
    _bus(data, "S1").update(seats=1, capacity=1)
    fleet = load_fleet(_write(tmp_path, data))
    assert [b.capacity for b in fleet.buses] == [45, 60, 28, 45, 45, 1]


# R2: a capacity below that bus's own seats is refused, wherever the two numbers come from.
@pytest.mark.parametrize(("own", "why"), [
    ({"capacity": 27}, "capacity 27 is below its 28 seats"),
    ({"seats": 46}, "capacity 45 is below its 46 seats"),
    ({"seats": 0, "capacity": 45}, "seats 0 is not a whole number of at least 1"),
    ({"seats": "28", "capacity": 45}, "seats '28' is not a whole number of at least 1")])
def test_r2_a_capacity_below_the_seats_is_refused(tmp_path, own, why):
    data = _data()
    _bus(data, "E1").update(own)
    assert _problems(tmp_path, data) == [f"bus 'E1': {why}"]


# R2: a file with no capacity_default is refused for every bus that relies on it.
def test_r2_a_missing_capacity_default_is_reported_per_bus(tmp_path):
    data = _data()
    del data["capacity_default"]
    _bus(data, "E1")["capacity"] = 45
    assert _problems(tmp_path, data) == [f"bus {b!r}: capacity None is not a whole number of at least 1"
                                         for b in ("E2", "E3", "E4", "E5", "S1")]


# R15: a bus ID is letters, digits and hyphens: it goes into trip IDs and message topics.
@pytest.mark.parametrize("bus_id", ["S 2", "S/2", "S+", "S2\n", "", "Š2", 7])
def test_r15_a_bus_id_that_is_not_safe_in_a_topic_is_refused(tmp_path, bus_id):
    data = _data()
    data["buses"].append({"bus_id": bus_id, "role": "spare", "has_door_counter": True})
    assert _problems(tmp_path, data) == [
        f"bus {bus_id!r}: bus_id has something other than letters, digits and hyphens in it"]


# R2: has_door_counter is true or false, and must be given.
@pytest.mark.parametrize("value", [None, "no", 0])
def test_r2_has_door_counter_must_be_true_or_false(tmp_path, value):
    data = _data()
    if value is None:
        del _bus(data, "S1")["has_door_counter"]
    else:
        _bus(data, "S1")["has_door_counter"] = value
    assert _problems(tmp_path, data) == ["bus 'S1': has_door_counter is not true or false"]


# R15: a field the loader doesn't know is a typo, not something to ignore.
def test_r15_an_unknown_field_is_refused(tmp_path):
    data = _data()
    _bus(data, "E3")["seat"] = 30
    assert _problems(tmp_path, data) == ["bus 'E3': 'seat' is not a bus field"]


# R15: a role is scheduled or spare.
@pytest.mark.parametrize("role", ["driver", "standby", None])
def test_r15_an_unknown_role_is_refused(tmp_path, role):
    data = _data()
    _bus(data, "E1")["role"] = role
    assert _problems(tmp_path, data) == [f"bus 'E1': role {role!r} is not one of scheduled, spare"]


# R15: a scheduled bus runs a route in the routes file (reported once, as the record's problem).
@pytest.mark.parametrize("route", ["Q", None])
def test_r15_a_scheduled_bus_on_an_unknown_route_is_refused(tmp_path, route):
    data = _data()
    if route is None:
        del _bus(data, "E1")["corridor_id"]
    else:
        _bus(data, "E1")["corridor_id"] = route
    assert _problems(tmp_path, data) == [
        f"bus 'E1': corridor_id {route!r} is not a route in the routes file"]


# R15: a scheduled bus has no spare's fields, each named.
@pytest.mark.parametrize("fields", [("serves",), ("waiting_spots",), ("serves", "waiting_spots")])
def test_r15_a_scheduled_bus_with_spare_fields_is_refused(tmp_path, fields):
    data = _data()
    spare = {"serves": ["E"], "waiting_spots": _bus(data, "S1")["waiting_spots"]}
    for field in fields:
        _bus(data, "E2")[field] = spare[field]
    assert _problems(tmp_path, data) == [f"bus 'E2': a scheduled bus has no {f!r} (a spare's field)"
                                         for f in fields]


# R15, R6: a spare runs no timetable, so it has no corridor_id.
def test_r6_a_spare_with_a_corridor_is_refused(tmp_path):
    data = _data()
    _bus(data, "S1")["corridor_id"] = "E"
    assert _problems(tmp_path, data) == ["bus 'S1': a spare has no corridor_id; it runs the routes in 'serves'"]


# R6: a 'serves' list names at least one route, each in the routes file (a spare that serves
# nothing is a mistake; leaving the list out is how a spare serves every route).
@pytest.mark.parametrize(("serves", "expected"), [
    ([], ["a spare serves no route ('serves' is empty; leave it out to serve every route)"]),
    (["E", "Q"], ["serves 'Q', which is not a route in the routes file"]),
])
def test_r6_a_spare_serves_known_routes(tmp_path, serves, expected):
    data = _data()
    _bus(data, "S1")["serves"] = serves
    assert _problems(tmp_path, data) == [f"bus 'S1': {why}" for why in expected]


# R6 (01: a spare "belongs to no route and can serve any route"; Samy, 18 Dec 2026): a spare
# with no 'serves' serves every route in the routes file, and its missing drive times are
# warned for every route; with 'serves' it serves only those routes. Bus B here is a copy of
# Bus E's road with one bus, B1, leaving KDOJ; Cluster T02 has no drive time to KDOJ.
@pytest.mark.parametrize(("serves", "routes"), [(None, ["B", "E"]), (["E"], ["E"]), (["B"], ["B"])])
def test_r6_a_spare_serves_every_route_unless_serves_limits_it(tmp_path, serves, routes):
    data = _data()
    data["buses"] = [_bus(data, "E1"), _bus(data, "S1"),
                     {"bus_id": "B1", "role": "scheduled", "corridor_id": "B", "has_door_counter": False}]
    if serves is not None:
        _bus(data, "S1")["serves"] = serves
    del data["drive_minutes"]["cluster_t02"]["kdoj"]
    fleet = load_fleet(_write(tmp_path, data), _routes_with_b(tmp_path),
                       _timetable(tmp_path, {"E1": "E", "B1": "B"}))
    assert fleet.bus("S1").serves == frozenset(routes)
    assert fleet.bus("B1").serves == frozenset()
    assert fleet.warnings == tuple(
        f"S1 waits at cluster_t02 (evening_peak) and serves Bus {r}, but has no drive time from "
        f"there to kdoj, where Bus {r} legs start" for r in routes)


# R6: a waiting spot is a real stop and a named peak period, at most one spot per period.
@pytest.mark.parametrize(("spots", "expected"), [
    ([{"period": "morning_peak", "stop": "kdoj"}, {"period": "morning_peak", "stop": "cp"}],
     ["has two waiting spots for morning_peak"]),
    ([{"period": "lunch", "stop": "kdoj"}], ["waits during 'lunch', which is not in peak_periods"]),
    ([{"period": "morning_peak", "stop": "library"}],
     ["waits at 'library', which is not a stop in the routes file"]),
])
def test_r6_bad_waiting_spots_are_refused(tmp_path, spots, expected):
    data = _data()
    _bus(data, "S1")["waiting_spots"] = spots
    data["drive_minutes"]["cp"] = {s: 1 for s in E_STARTS}
    assert _problems(tmp_path, data) == [f"bus 'S1': {why}" for why in expected]


# R6: a spare with no waiting spots loads (where it waits is a placeholder), with nothing to warn.
def test_r6_a_spare_with_no_waiting_spots_loads(tmp_path):
    data = _data()
    del _bus(data, "S1")["waiting_spots"]
    fleet = load_fleet(_write(tmp_path, data))
    assert fleet.bus("S1").waiting_spots == ()
    assert fleet.warnings == ()


# R15: every bad bus is reported, not only the first; none of them is half-loaded. A bus
# whose record is bad is not also reported as missing from the fleet.
def test_r15_every_problem_is_listed(tmp_path):
    data = _data()
    _bus(data, "E1")["seats"] = 0
    _bus(data, "E2")["role"] = "spare"
    assert _problems(tmp_path, data) == [
        "bus 'E1': seats 0 is not a whole number of at least 1",
        "bus 'E2': a spare has no corridor_id; it runs the routes in 'serves'",
    ]


# R15: every problem in every part of the file, in one go, not a crash: a misspelt section,
# a misspelt field in a peak period (which then isn't loaded, so the spare that waits during
# it is refused too), a misspelt field in a waiting spot, a bus with no bus_id.
def test_r15_every_problem_in_every_section_is_listed(tmp_path):
    data = _data()
    data["control_point"] = data.pop("control_points")
    peak = data["peak_periods"]["morning_peak"]
    peak["form"] = peak.pop("from")
    spot = _bus(data, "S1")["waiting_spots"][1]
    spot["stpo"] = spot.pop("stop")
    data["buses"].append({"role": "scheduled", "corridor_id": "E", "has_door_counter": False})
    assert _problems(tmp_path, data) == [
        f"fleet file: 'control_point' is not a section ({SECTIONS})",
        "peak_periods morning_peak: 'form' is not a field (days, from, to, note)",
        "peak_periods morning_peak: no 'from'",
        "bus 'S1': waits during 'morning_peak', which is not in peak_periods",
        "bus 'S1': waiting spot 2: 'stpo' is not a field (period, stop)",
        "bus 'S1': waiting spot 2: no 'stop'",
        "bus None: no 'bus_id'",
    ]


# --- Sections and fields: misspelt or missing is refused, not dropped ---

# R15: a misspelt section is refused, never loaded as an empty one; a key starting with '_'
# is for people (as in the routes file) and is not read.
@pytest.mark.parametrize("section", ["control_points", "drive_minutes", "peak_periods", "notes"])
def test_r15_a_misspelt_section_is_refused(tmp_path, section):
    data = _data()
    data[section[:-1]] = data.pop(section)
    data["_comment"] = "for people"
    assert _problems(tmp_path, data)[0] == (
        f"fleet file: {section[:-1]!r} is not a section ({SECTIONS})")


# R15: 'buses' must be there; the file is refused with every timetable bus named, not a crash.
def test_r15_a_fleet_file_with_no_buses_is_refused(tmp_path):
    data = _data()
    del data["buses"]
    problems = _problems(tmp_path, data)
    assert problems[0] == "fleet file: no 'buses'"
    assert problems[1:] == [f"E{n} has {count} legs in the timetable but is not in the fleet"
                            for n, count in [(1, 31), (2, 31), (3, 19), (4, 19), (5, 14)]]


# R9: a peak period has 'days', 'from' and 'to', and may have a 'note'; anything else, or one
# of the three missing, is named. (A new peak 'lunch', which no spare waits in, put first: the
# peaks after a bad one are still loaded, so S1's spots still find theirs.)
@pytest.mark.parametrize(("peak", "expected"), [
    ({"days": ["fri"], "form": "12:00", "to": "13:00"},
     ["'form' is not a field (days, from, to, note)", "no 'from'"]),
    ({"days": ["fri"], "from": "12:00"}, ["no 'to'"]),
    ({"from": "12:00", "to": "13:00"}, ["no 'days'"]),
    ({"days": ["fri"], "from": "12:00", "to": "13:00", "note": "for people"}, []),
])
def test_r9_a_peak_period_needs_its_fields(tmp_path, peak, expected):
    data = _data()
    data["peak_periods"] = {"lunch": peak, **data["peak_periods"]}
    if expected:
        assert _problems(tmp_path, data) == [f"peak_periods lunch: {why}" for why in expected]
    else:
        assert load_fleet(_write(tmp_path, data)).peak_periods[0] == PeakPeriod(
            "lunch", frozenset({"fri"}), 720, 780)


# R6: a waiting spot has exactly 'period' and 'stop', named by its place in the list; the
# spare's other spot is still checked.
@pytest.mark.parametrize(("spot", "expected"), [
    ({"period": "morning_peak", "stpo": "kdoj"}, ["'stpo' is not a field (period, stop)", "no 'stop'"]),
    ({"stop": "kdoj"}, ["no 'period'"]),
    ({"period": "morning_peak", "stop": "kdoj", "note": "x"}, ["'note' is not a field (period, stop)"]),
])
def test_r6_a_waiting_spot_needs_its_fields(tmp_path, spot, expected):
    data = _data()
    _bus(data, "S1")["waiting_spots"] = [spot, {"period": "evening_peak", "stop": "library"}]
    assert _problems(tmp_path, data) == (
        [f"bus 'S1': waiting spot 1: {why}" for why in expected]
        + ["bus 'S1': waits at 'library', which is not a stop in the routes file"])


# R15: a bus record needs a bus_id (a bus without one is not loaded half-way).
def test_r15_a_bus_with_no_id_is_refused(tmp_path):
    data = _data()
    data["buses"].append({"role": "scheduled", "corridor_id": "E", "has_door_counter": False})
    assert _problems(tmp_path, data) == ["bus None: no 'bus_id'"]


# --- Drive times: a guess warns, a wrong one refuses ---

# R6: a missing drive time (a guess not yet made) loads and warns, naming the spare, the spot,
# the route and the start; the spare's other spot is untouched.
def test_r6_a_missing_drive_time_warns(tmp_path):
    data = _data()
    del data["drive_minutes"]["kdoj"]["kolej_9_10"]
    fleet = load_fleet(_write(tmp_path, data))
    assert fleet.warnings == (("S1 waits at kdoj (morning_peak) and serves Bus E, but has no drive "
                               "time from there to kolej_9_10, where Bus E legs start"),)


# R6: a waiting spot with no drive times at all warns once per start, in order.
def test_r6_a_spot_with_no_drive_times_warns_per_start(tmp_path):
    data = _data()
    del data["drive_minutes"]["cluster_t02"]
    fleet = load_fleet(_write(tmp_path, data))
    assert fleet.warnings == tuple(
        f"S1 waits at cluster_t02 (evening_peak) and serves Bus E, but has no drive time from "
        f"there to {start}, where Bus E legs start" for start in E_STARTS)


# R6: drive times are needed only for routes the spare serves.
def test_r6_no_drive_time_is_needed_for_a_route_the_spare_does_not_serve(tmp_path):
    routes = _routes_with_b(tmp_path)
    data = _data()
    _bus(data, "S1")["serves"] = ["B"]
    data["drive_minutes"] = {}
    assert load_fleet(_write(tmp_path, data), routes).warnings == ()


# R6: a drive time is a whole number of minutes, 0 or more; 0 is allowed.
@pytest.mark.parametrize("minutes", [-1, 2.5, True, "23"])
def test_r6_a_negative_or_non_number_drive_time_is_refused(tmp_path, minutes):
    data = _data()
    data["drive_minutes"]["kdoj"]["cluster_t02"] = minutes
    assert _problems(tmp_path, data) == [
        f"drive_minutes kdoj -> cluster_t02: {minutes!r} is not a whole number of minutes, 0 or more"]


# R6: a drive time from or to a place that is not a stop refuses the file; named once each.
@pytest.mark.parametrize(("spot", "start", "unknown"), [
    ("library", "kdoj", ["library"]), ("kdoj", "library", ["library"]),
    ("library", "library", ["library"]), ("gym", "library", ["gym", "library"])])
def test_r6_a_drive_time_for_an_unknown_stop_is_refused(tmp_path, spot, start, unknown):
    data = _data()
    data["drive_minutes"].setdefault(spot, {})[start] = 5
    assert _problems(tmp_path, data) == [
        f"drive_minutes {spot} -> {start}: {s!r} is not a stop in the routes file" for s in unknown]


# --- Peak periods and control points ---

# R9: a peak period has real days and real times, 'from' before 'to' (equal or after is
# refused; one minute is a peak); a bad one doesn't hide the next.
def test_r9_bad_peak_periods_are_refused(tmp_path):
    data = _data()
    data["peak_periods"] = {
        "early": {"days": ["monday"], "from": "7:00", "to": "08:00"},
        "morning_peak": {"days": ["mon"], "from": "09:00", "to": "09:00"},
        "evening_peak": {"days": ["fri"], "from": "16:30", "to": "16:31"},
        "late": {"days": ["fri"], "from": "19:00", "to": "18:59"},
    }
    assert _problems(tmp_path, data) == [
        "peak_periods early: ['monday'] are not days (mon, tue, wed, thu, fri, sat, sun)",
        "peak_periods early: '7:00' is not a time (HH:MM, 00:00 to 23:59)",
        "peak_periods morning_peak: 'from' is not before 'to'",
        "peak_periods late: 'from' is not before 'to'",
    ]


# R9: control points are stops on their route's paths, for routes in the routes file; a bad
# route doesn't hide the next.
def test_r9_bad_control_points_are_refused(tmp_path):
    data = _data()
    data["control_points"] = {"Q": ["kdoj"], "E": ["kdoj", "library"]}
    assert _problems(tmp_path, data) == [
        "control_points: 'Q' is not a route in the routes file",
        "control_points E: ['library'] are not stops on its paths",
    ]


# R15: peak periods, control points and drive times are optional; without them, a fleet of
# scheduled buses still loads.
def test_r15_a_fleet_without_the_optional_tables_loads(tmp_path):
    data = {"seats_default": 28, "capacity_default": 45, "buses": [b for b in _data()["buses"]
                                                                     if b["role"] == "scheduled"]}
    fleet = load_fleet(_write(tmp_path, data))
    assert (fleet.peak_periods, fleet.control_points, fleet.drive_minutes) == ((), {}, {})
    assert len(fleet.buses) == 5
