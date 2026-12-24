"""Tests for the Bus Agent (Block 3). Task 1: the bus's record (01 Bus Agent "State";
TC141, R2, R3, R9, D1, D3). Task 2: its place on its path, whether ORBIT can hear it, and arrival
times between two stops (TC173, TC175, TC176, R13)."""

import json
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta

import pytest

from agents.bus_agent import (
    COUNTER_FAULTS,
    LOAD_SOURCES,
    POSITION_SOURCES,
    BusState,
    BusStatus,
    arrival_minutes,
    not_heard_from,
    starting_state,
)
from config.thresholds import POSITION_LIVE_FOR
from contracts.departure import CAMPUS_TIME, TurnedAway
from route_map.campus import load_campus
from route_map.fleet import load_fleet
from small_network import FLEET_FILE, small

# The small, frozen network in place of config/ (tests/small_network.py).
load_campus, load_fleet = small(load_campus), small(load_fleet)

T10 = datetime(2026, 12, 23, 10, 0)
AT_CP = {"path_variant": "via_n24", "position": "cp", "position_source": "paj_gps", "at_stop": True,
         "direction": "outbound", "path_index": 3}
PAST_CP = {**AT_CP, "at_stop": False, "segment_left": 0.5}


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
        position_source=None, at_stop=None, next_stop=None, direction=None, path_index=None,
        segment_left=None, last_heard_at=None, load=None, load_source=None,
        counter_fault=None, counter_fault_since=None, left_full=None,
        turned_people_away=None, seats=28, capacity=45, status=None,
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

# R2, R3: to_dict is 03's "Bus state", field for field and in its order (03's own example), and the two
# fields of a broken door counter (Block 3 task 4).
def test_r2_to_dict_has_the_shape_of_module_03(e1):
    state = replace(e1, bus_id="E4", path_variant="via_jalan_amal", position="kdse",
                    position_source="driver_device", at_stop=True, next_stop="cp",
                    direction="outbound", path_index=2, load=45,
                    load_source="door_counter", left_full=True, status=BusStatus.COMMUTING,
                    last_heard_at=datetime(2026, 11, 16, 7, 29, 50, 999),
                    scheduled_departure=datetime(2026, 12, 23, 7, 30))
    assert json.dumps(state.to_dict()) == json.dumps({
        "bus_id": "E4", "role": "scheduled", "corridor_id": "E", "path_variant": "via_jalan_amal",
        "position": "kdse", "position_source": "driver_device", "next_stop": "cp",
        "load": 45, "seats": 28, "capacity": 45, "load_source": "door_counter",
        "counter_fault": None, "counter_fault_since": None, "left_full": True,
        "status": "COMMUTING", "hold_remaining_s": 0, "on_break_since": None,
        "direction": "outbound", "last_heard_at": "2026-11-16T07:29:50+08:00",
        "scheduled_departure": "07:30:00"})


# R2: "don't know" goes out as null, never as false or 0.
def test_r2_dont_know_is_null_in_the_message(s1):
    sent = s1.to_dict()
    unknown = {"corridor_id", "path_variant", "position", "position_source", "next_stop", "load",
               "load_source", "counter_fault", "counter_fault_since", "left_full", "status", "on_break_since", "direction", "last_heard_at",
               "scheduled_departure"}
    assert {name for name, value in sent.items() if value is None} == unknown
    assert replace(s1, left_full=False).to_dict()["left_full"] is False


# R13: the scheduled time goes out by the campus clock, whatever zone it was given in.
def test_r13_the_scheduled_departure_is_campus_time(e1):
    utc = datetime(2026, 12, 22, 23, 30, tzinfo=UTC)
    assert replace(e1, scheduled_departure=utc).to_dict()["scheduled_departure"] == "07:30:00"


# TC163, R2: what is wrong with a door counter, and since when, goes out for the manager, in campus time.
@pytest.mark.parametrize("fault", COUNTER_FAULTS)
def test_tc163_a_broken_counter_goes_out(e1, fault):
    broken = replace(e1, counter_fault=fault, counter_fault_since=datetime(2026, 12, 22, 23, 6, tzinfo=UTC),
                     load=45, load_source="driver_tap").to_dict()
    assert (broken["counter_fault"], broken["counter_fault_since"]) == (fault, "2026-12-23T07:06:00+08:00")
    assert COUNTER_FAULTS == ("silent", "impossible")


# D3: when a break began goes out in campus time, whatever zone it was given in.
def test_d3_the_break_goes_out_in_campus_time(s1):
    on_break = replace(s1, status=BusStatus.ON_BREAK, on_break_since=T10)
    assert on_break.to_dict()["on_break_since"] == "2026-12-23T10:00:00+08:00"
    utc = replace(on_break, on_break_since=datetime(2026, 12, 23, 2, 0, tzinfo=UTC))
    assert utc.to_dict()["on_break_since"] == "2026-12-23T10:00:00+08:00"


# D3, R9, TC176: the six statuses of 01, sent by name. Not being heard from is not one of them.
def test_d3_the_statuses(s1):
    names = ["IDLE", "COMMUTING", "BOARDING", "HOLDING", "STANDBY", "ON_BREAK"]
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


# R3: every position source is accepted. Whether the bus is at the stop comes with GPS, and never with
# the timetable (tracker 3.20).
@pytest.mark.parametrize("source", POSITION_SOURCES)
def test_r3_a_position_has_one_of_the_three_sources(e1, source):
    at_stop = None if source == "timetable" else True
    assert replace(e1, position="cp", position_source=source, at_stop=at_stop).position_source == source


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
    ({"counter_fault": "silent"}, "counter_fault 'silent' with counter_fault_since None: both or neither"),
    ({"counter_fault_since": T10}, "counter_fault None with counter_fault_since 2026-12-23 10:00:00: both or neither"),
    ({"counter_fault": "tired", "counter_fault_since": T10}, "counter_fault 'tired' is not one of silent, impossible"),
    ({"counter_fault": "silent", "counter_fault_since": T10, "load": 5, "load_source": "door_counter"},
     "a broken door counter gives no load"),
    ({"position": "cp"}, "position 'cp' with position_source None: both or neither"),
    ({"position_source": "paj_gps"}, "position None with position_source 'paj_gps': both or neither"),
    ({"position": "cp", "position_source": "paj_gps"}, "position 'cp' with at_stop None: both or neither"),
    ({**AT_CP, "position_source": "timetable"},
     "at_stop True on a timetable estimate, which must never look like a departure"),
    ({**PAST_CP, "position_source": "timetable"},
     "at_stop False on a timetable estimate, which must never look like a departure"),
    ({**AT_CP, "position_source": "timetable", "at_stop": None, "path_variant": None},
     "path_index 3 needs a position and a path_variant"),
    ({"at_stop": False}, "position None with at_stop False: both or neither"),
    ({**AT_CP, "direction": "north"}, "direction 'north' is not one of outbound, return"),
    ({**AT_CP, "direction": None}, "direction None with path_index 3: both or neither"),
    ({**AT_CP, "path_index": None}, "direction 'outbound' with path_index None: both or neither"),
    ({**AT_CP, "path_variant": None}, "path_index 3 needs a position and a path_variant"),
    ({**AT_CP, "position": None, "position_source": None, "at_stop": None},
     "path_index 3 needs a position and a path_variant"),
    ({**AT_CP, "segment_left": 0.5}, "segment_left is only for a bus between two stops of its path"),
    ({**PAST_CP, "direction": None, "path_index": None},
     "segment_left is only for a bus between two stops of its path"),
    ({**PAST_CP, "segment_left": None}, "a bus between two stops of its path needs segment_left"),
    ({**PAST_CP, "segment_left": -0.01}, "segment_left -0.01 is not from 0 to 1"),
    ({**PAST_CP, "segment_left": 1.01}, "segment_left 1.01 is not from 0 to 1"),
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


# R3: places that can be true: at a stop, between two (both ends of the segment included), and
# at or past a stop with the direction not known.
def test_r3_real_places_are_accepted(e1):
    assert replace(e1, **AT_CP).path_index == 3
    for left in (0.0, 1.0):
        assert replace(e1, **PAST_CP | {"segment_left": left}).segment_left == left
    unknown = {"direction": None, "path_index": None}
    assert replace(e1, **AT_CP | unknown).position == "cp"
    assert replace(e1, **AT_CP | unknown | {"at_stop": False}).at_stop is False


# --- Can ORBIT hear it? ---

# TC176: quiet for longer than a position stays live, or never heard from. Time zones can be mixed.
def test_tc176_not_heard_from():
    assert not_heard_from(None, T10)
    assert not not_heard_from(T10, T10)
    assert not not_heard_from(T10 - POSITION_LIVE_FOR, T10)
    assert not_heard_from(T10 - POSITION_LIVE_FOR - timedelta(seconds=1), T10)
    assert not not_heard_from(datetime(2026, 12, 23, 2, 0, tzinfo=UTC), T10)
    assert not not_heard_from(T10, T10.replace(tzinfo=CAMPUS_TIME))


# --- Arrival times ---

@pytest.fixture(scope="module")
def campus():
    return load_campus()


# TC173, R13: halfway from KDSE to CP (6 min), CP is 3 min away and N24 7; KDSE and KLG are ahead
# only on the way home, not "0 min away".
def test_tc173_between_two_stops(e1, campus):
    past_kdse = replace(e1, **PAST_CP | {"position": "kdse", "path_index": 2})
    assert arrival_minutes(past_kdse, campus, "cp") == 3
    assert arrival_minutes(past_kdse, campus, "n24") == 7
    assert arrival_minutes(past_kdse, campus, "kdse") == 3 + 34
    assert arrival_minutes(past_kdse, campus, "kdse", "outbound") is None


# TC173, R13: at KLG it is 0 min away; once the bus has left, the whole way round, counted from KDSE.
def test_tc173_at_a_stop_and_just_past_it(e1, campus):
    at_klg = replace(e1, **AT_CP | {"position": "klg", "path_index": 1})
    past_klg = replace(at_klg, at_stop=False, segment_left=1.0)
    assert (arrival_minutes(at_klg, campus, "klg"), arrival_minutes(at_klg, campus, "kdse")) == (0, 3)
    assert (arrival_minutes(past_klg, campus, "klg"), arrival_minutes(past_klg, campus, "kdse")) == (3 + 43, 3)


# TC177, R13: on the last segment KDOJ is still ahead, and nothing beyond it is.
def test_tc177_the_last_segment(e1, campus):
    home = replace(e1, **PAST_CP | {"position": "klg", "path_index": 13, "direction": "return"})
    assert arrival_minutes(home, campus, "kdoj") == 1.5
    assert arrival_minutes(home, campus, "klg") is None


# R13: the time follows the bus's own path: an E2 is timed by Jalan Amal, never by N24.
def test_r13_the_bus_s_own_path(e1, campus):
    past_cp = replace(e1, **PAST_CP)
    e2 = replace(past_cp, path_variant="via_jalan_amal")
    assert (arrival_minutes(past_cp, campus, "ktc"), arrival_minutes(e2, campus, "ktc")) == (5, 6)
    assert arrival_minutes(e2, campus, "n24") is None


# TC175, R13: no live position, or a direction that isn't known, gives no arrival time.
def test_tc175_no_guess(e1, s1, campus):
    assert arrival_minutes(replace(e1, **AT_CP | {"position_source": "timetable", "at_stop": None}), campus, "cp") is None
    assert arrival_minutes(e1, campus, "cp") is None
    assert arrival_minutes(s1, campus, "cp") is None
    unknown = replace(e1, **AT_CP | {"direction": None, "path_index": None})
    assert arrival_minutes(unknown, campus, "cp") is None
