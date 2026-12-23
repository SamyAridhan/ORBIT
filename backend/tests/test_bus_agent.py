"""Tests for the Bus Agent (Block 3). Task 1: the bus's record (01 Bus Agent "State";
TC141, R2, R3, R9, D1, D3)."""

import json
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime

import pytest

from agents.bus_agent import (
    LOAD_SOURCES,
    POSITION_SOURCES,
    BusState,
    BusStatus,
    starting_state,
)
from contracts.departure import TurnedAway
from route_map.fleet import FLEET_FILE, load_fleet

T10 = datetime(2026, 12, 23, 10, 0)


@pytest.fixture(scope="module")
def e1():
    return starting_state(load_fleet().bus("E1"))


@pytest.fixture(scope="module")
def s1():
    return starting_state(load_fleet().bus("S1"))


# --- The starting record ---

# TC141, R2, R3: E1's first record: what the fleet file says, and "don't know" for the rest.
def test_tc141_the_starting_record_of_a_scheduled_bus(e1):
    assert e1 == BusState(
        bus_id="E1", role="scheduled", corridor_id="E", path_variant=None, position=None,
        position_source=None, next_stop=None, load=None, load_source=None, left_full=None,
        turned_people_away=None, seats=28, capacity=45, status=BusStatus.OFFLINE,
        hold_remaining_s=0, on_break_since=None, scheduled_departure=None, current_job_id=None)


# TC141: a spare is a Bus Agent too: the same record, on no route.
def test_tc141_the_starting_record_of_a_spare(e1, s1):
    assert s1 == replace(e1, bus_id="S1", role="spare", corridor_id=None)


# TC141, R15: a bus added to the fleet file gets a record with its own numbers, no code change.
def test_tc141_a_new_bus_in_the_file_gets_a_record(tmp_path):
    data = json.loads(FLEET_FILE.read_text())
    data["buses"] += [
        {"bus_id": "E6", "role": "scheduled", "corridor_id": "E", "has_door_counter": True,
         "seats": 40, "capacity": 70},
        {"bus_id": "S2", "role": "spare", "has_door_counter": False}]
    path = tmp_path / "fleet.json"
    path.write_text(json.dumps(data))
    states = {b.bus_id: starting_state(b) for b in load_fleet(path).buses}
    assert list(states) == ["E1", "E2", "E3", "E4", "E5", "S1", "E6", "S2"]
    assert (states["E6"].corridor_id, states["E6"].seats, states["E6"].capacity) == ("E", 40, 70)
    assert (states["S2"].role, states["S2"].corridor_id) == ("spare", None)


# TC141: a record never changes in place; a change is a new record.
def test_tc141_the_record_is_frozen(e1):
    with pytest.raises(FrozenInstanceError):
        e1.load = 3


# --- The state message ---

# R2, R3: to_dict is 03's "Bus state", field for field and in its order (03's own example).
def test_r2_to_dict_has_the_shape_of_module_03(e1):
    state = replace(e1, bus_id="E4", path_variant="via_jalan_amal", position="kdse",
                    position_source="driver_device", next_stop="cp", load=45,
                    load_source="door_counter", left_full=True, status=BusStatus.COMMUTING,
                    scheduled_departure=datetime(2026, 12, 23, 7, 30))
    assert json.dumps(state.to_dict()) == json.dumps({
        "bus_id": "E4", "role": "scheduled", "corridor_id": "E", "path_variant": "via_jalan_amal",
        "position": "kdse", "position_source": "driver_device", "next_stop": "cp",
        "load": 45, "seats": 28, "capacity": 45, "load_source": "door_counter", "left_full": True,
        "status": "COMMUTING", "hold_remaining_s": 0, "scheduled_departure": "07:30:00"})


# R2: "don't know" goes out as null, never as false or 0.
def test_r2_dont_know_is_null_in_the_message(s1):
    sent = s1.to_dict()
    unknown = {"corridor_id", "path_variant", "position", "position_source", "next_stop", "load",
               "load_source", "left_full", "scheduled_departure"}
    assert {name for name, value in sent.items() if value is None} == unknown
    assert replace(s1, left_full=False).to_dict()["left_full"] is False


# R13: the scheduled time goes out by the campus clock, whatever zone it was given in.
def test_r13_the_scheduled_departure_is_campus_time(e1):
    utc = datetime(2026, 12, 22, 23, 30, tzinfo=UTC)
    assert replace(e1, scheduled_departure=utc).to_dict()["scheduled_departure"] == "07:30:00"


# D3, R9: the seven statuses of 01, sent by name.
def test_d3_the_statuses(s1):
    names = ["IDLE", "COMMUTING", "BOARDING", "HOLDING", "STANDBY", "ON_BREAK", "OFFLINE"]
    assert [status.name for status in BusStatus] == names
    for status in BusStatus:
        since = T10 if status is BusStatus.ON_BREAK else None
        assert replace(s1, status=status, on_break_since=since).to_dict()["status"] == status.name


# --- Records that can and can't be true ---

# R2: a load above capacity is kept: buses get packed and counters are imperfect. Zero is a
# real load. Every source is accepted.
@pytest.mark.parametrize("source", LOAD_SOURCES)
@pytest.mark.parametrize("load", [0, 45, 46, 80])
def test_r2_a_load_is_kept_as_it_came(e1, load, source):
    state = replace(e1, load=load, load_source=source)
    assert (state.to_dict()["load"], state.to_dict()["load_source"]) == (load, source)


# R3: every position source is accepted.
@pytest.mark.parametrize("source", POSITION_SOURCES)
def test_r3_a_position_has_one_of_the_three_sources(e1, source):
    assert replace(e1, position="cp", position_source=source).position_source == source


# R2, R3: the sources, best first.
def test_r2_r3_the_sources_are_in_order():
    assert POSITION_SOURCES == ("paj_gps", "driver_device", "timetable")
    assert LOAD_SOURCES == ("door_counter", "driver_tap", "rider_taps")


# D1: the driver's three answers and "no answer" are four different records.
def test_d1_the_drivers_answer_is_kept_apart_from_no_answer(e1):
    assert len({replace(e1, turned_people_away=a) for a in (None, *TurnedAway)}) == 4


# D3, R6: a spare can be on a break, on standby, or on an extra trip; a hold can have time left.
def test_d3_real_records_are_accepted(s1):
    assert replace(s1, status=BusStatus.ON_BREAK, on_break_since=T10).on_break_since == T10
    assert replace(s1, status=BusStatus.STANDBY).corridor_id is None
    trip = replace(s1, status=BusStatus.HOLDING, corridor_id="E", current_job_id="job-1", hold_remaining_s=1)
    assert trip.current_job_id == "job-1"


# R2, R3, R9, D3: a record that can't be true is refused, saying which bus and why.
@pytest.mark.parametrize(("bad", "why"), [
    ({"role": "driver"}, "role 'driver' is not one of scheduled, spare"),
    ({"corridor_id": None}, "a scheduled bus has a route"),
    ({"status": BusStatus.STANDBY}, "only a spare is on standby"),
    ({"current_job_id": "job-1"}, "only a spare has an extra trip"),
    ({"load": -1, "load_source": "door_counter"}, "load must be non-negative, got -1"),
    ({"load": 0}, "load 0 with load_source None: both or neither"),
    ({"load_source": "driver_tap"}, "load None with load_source 'driver_tap': both or neither"),
    ({"load": 5, "load_source": "guess"}, "load_source 'guess' is not one of door_counter, driver_tap, rider_taps"),
    ({"position": "cp"}, "position 'cp' with position_source None: both or neither"),
    ({"position_source": "paj_gps"}, "position None with position_source 'paj_gps': both or neither"),
    ({"position": "cp", "position_source": "door_counter"},
     "position_source 'door_counter' is not one of paj_gps, driver_device, timetable"),
    ({"hold_remaining_s": -1}, "hold_remaining_s must be non-negative, got -1"),
    ({"on_break_since": T10}, "on_break_since is set, but the bus is not on a break"),
    ({"status": BusStatus.ON_BREAK}, "on a break, but on_break_since is not set"),
    ({"status": BusStatus.ON_BREAK, "on_break_since": T10, "hold_remaining_s": -1},
     "hold_remaining_s must be non-negative, got -1"),
])
def test_r2_r3_r9_d3_an_impossible_record_is_refused(e1, bad, why):
    with pytest.raises(ValueError) as caught:
        replace(e1, **bad)
    assert str(caught.value) == f"bus 'E1': {why}"
