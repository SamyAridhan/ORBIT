"""Tests for what the timetable adds to a bus (agents/bus_timetable.py; Block 3 task 3): the wait of
a bus that is early for its next trip (TC190, TC204, R13), and the estimate with no GPS (TC134, TC206,
R3). The rows on the real timetable are in test_shipped_data.py.

The small network via N24, minutes from KDOJ: KLG 3, KDSE 6, CP 12, N24 16, KTC 19, T02 23, T08 26,
T02 again 29 (position 8), KTC 33. E1 on a Monday leaves KDOJ at 7:00 8:00 9:00 11:00 12:00 13:00
14:00 16:30 17:30, and T02 at 7:30 8:30 9:30 11:30 12:30 13:30 14:30 16:00 17:00 18:00.
"""

from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from agents.bus_agent import BusStatus, arrival_minutes, starting_state
from agents.bus_timetable import Arrival, arrival, refresh_with_timetable, trip_from
from agents.bus_tracking import Fix, Place, Tracking, receive, refresh
from config.thresholds import DUE_KEPT_FOR, ON_LEG_WITHIN, PARKED_WITHIN, POSITION_LIVE_FOR
from contracts.departure import CAMPUS_TIME
from route_map.campus import load_campus
from route_map.fleet import load_fleet
from route_map.stops import Stop
from route_map.timetable import WEEK, load_timetable, parse_time
from small_network import small

# The small, frozen network in place of config/ (tests/small_network.py), its stops 670 m apart.
load_campus, load_fleet, load_timetable = small(load_campus), small(load_fleet), small(load_timetable)
GRID = {"kdoj": (0, 0), "klg": (1, 0), "kdse": (2, 0), "cp": (3, 0), "n24": (4, 0), "jalan_amal_1": (4, 1),
        "ktc": (5, 0), "cluster_t02": (6, 0), "cluster_t08": (7, 0), "kolej_9_10": (5, 2)}
STOPS = {s: Stop(s, s, 1.54 + 0.006 * row, 103.612 + 0.006 * col, 80) for s, (col, row) in GRID.items()}
CAMPUS = replace(load_campus(), stops=STOPS)
FLEET, TIMETABLE = load_fleet(), load_timetable()
OUT, RET = "outbound", "return"
METRE = 1 / 111_195                                 # in degrees of latitude


def on(day, clock):
    """A time in the week of Monday 21 Dec 2026, on the campus clock: "07:30" or "07:30:15"."""
    seconds = int(clock[6:] or 0)
    return (datetime(2026, 12, 21, tzinfo=CAMPUS_TIME)
            + timedelta(days=WEEK.index(day), minutes=parse_time(clock[:5]), seconds=seconds))


def unheard(day, bus="E1"):
    """A bus nothing was heard from, on its path of the day."""
    return replace(starting_state(FLEET.bus(bus)), path_variant=TIMETABLE.path_variant(bus, day)), Tracking()


def gps(day, clock, index, bus="E1", metres=0.0, share=None):
    """A bus whose place is ``index``: ``metres`` from the stop there, or ``share`` of the way to
    the next one."""
    (state, _), now = unheard(day, bus), on(day, clock)
    path = CAMPUS.road("E", state.path_variant).path
    here, there = STOPS[path[index]], STOPS[path[index + 1]]
    lat = here.lat + metres * METRE + (there.lat - here.lat) * (share or 0)
    lng = here.lng + (there.lng - here.lng) * (share or 0)
    tracking = Tracking(fixes={"paj_gps": Fix("paj_gps", lat, lng, now, now)}, heard_at={"paj_gps": now},
                        read_at=now, path=("E", state.path_variant),
                        place=Place(path[index], index, at_stop=share is None and metres <= 80))
    return *refresh(state, tracking, now, CAMPUS), now


def eta(bus, target, direction, timetable=TIMETABLE):
    """The live arrival time in minutes, or None."""
    state, tracking, now = bus
    found = arrival(state, tracking, timetable, now, CAMPUS, target, direction)
    assert found is None or (found.approximate, found.due) == (False, None)
    return found and found.minutes


def leaves(bus, timetable=TIMETABLE):
    state, tracking, now = bus
    when = refresh_with_timetable(state, tracking, timetable, now, CAMPUS)[0].scheduled_departure
    return when and f"{when:%H:%M}"


def estimate(day, clock, bus="E1"):
    state, tracking = unheard(day, bus)
    return refresh_with_timetable(state, tracking, TIMETABLE, on(day, clock), CAMPUS)[0]


def due(day, clock, target, direction, bus="E1"):
    """The arrival time with no GPS: when it is due, and the minutes."""
    found = arrival(*unheard(day, bus), TIMETABLE, on(day, clock), CAMPUS, target, direction)
    assert found is None or found.approximate is True
    return found and (f"{found.due:%H:%M}", found.minutes)


# --- Which trip a bus at a leg's start is there for ---

# TC190, TC204, R13: the first leg from there whose following leg hasn't started. 8:02 is late for the
# 8:00, not early for the 9:00. The last leg, and one followed by a leg from the same place (T02 14:30,
# then 16:00), is over when it would have arrived: 14:53 and 18:23.
@pytest.mark.parametrize(("start", "at", "leg"), [
    (0, "00:00", "07:00"), (0, "07:00", "07:00"), (0, "07:29", "07:00"), (0, "07:30", "08:00"),
    (0, "08:02", "08:00"), (0, "08:52", "09:00"), (0, "10:00", "11:00"), (0, "15:10", "16:30"),
    (0, "17:59", "17:30"), (0, "18:00", None), (8, "07:29", "07:30"), (8, "14:52", "14:30"),
    (8, "14:53", "16:00"), (8, "15:50", "16:00"), (8, "18:22", "18:00"), (8, "18:23", None), (3, "08:00", None)])
@pytest.mark.parametrize("further", [0, 1000])      # the same on a path of any length
def test_tc190_tc204_which_trip_a_bus_waits_for(start, at, leg, further):
    legs = [replace(d, start=d.start + further) for d in TIMETABLE.on("mon") if d.bus_id == "E1"]
    found = trip_from(legs, start + further, parse_time(at))
    assert (found and (found.start, found.at)) == (leg and (start + further, parse_time(leg)))


# --- A parked bus ---

# TC190, R13: the wait until the leave time, and the drive; late, the drive only. The start itself counts
# from the leave time too: a bus at KDOJ at 10:00 is of use to someone there at 11:00.
@pytest.mark.parametrize(("clock", "index", "target", "direction", "minutes"), [
    ("06:40", 0, "klg", OUT, 23), ("08:02", 0, "klg", OUT, 3), ("10:00", 0, "klg", OUT, 63),
    ("10:00:30", 0, "klg", OUT, 62.5), ("11:00", 0, "klg", OUT, 3), ("11:02", 0, "klg", OUT, 3),
    ("15:10", 0, "klg", OUT, 83), ("10:00", 0, "kdoj", OUT, 60), ("07:29", 8, "ktc", RET, 5),
    ("07:31", 8, "ktc", RET, 4), ("10:00", 0, "klg", None, 63)])
def test_tc190_a_parked_bus_waits_for_its_leave_time(clock, index, target, direction, minutes):
    assert eta(gps("mon", clock, index), target, direction) == minutes


# TC204, R13: the last trip is done: no arrival time for any stop, and no scheduled leave time.
def test_tc204_after_the_last_trip():
    bus = gps("mon", "18:30", 0)
    assert {eta(bus, stop, way) for stop in STOPS for way in (OUT, RET, None)} == {None}
    assert (leaves(bus), arrival_minutes(bus[0], CAMPUS, "klg")) == (None, 3)


# TC205, R13: outside the stop's circle, but within twice its radius, the bus is still parked, with the
# whole drive ahead. Further away it has set off, early or not: only the drive counts.
def test_tc205_parked_away_from_the_pin():
    edge = PARKED_WITHIN * STOPS["kdoj"].geofence_radius_m
    assert edge == 160
    near, far = gps("mon", "10:00", 0, metres=edge - 0.5), gps("mon", "10:00", 0, metres=edge + 0.5)
    assert (near[0].at_stop, far[0].at_stop) == (False, False)
    assert (eta(near, "klg", OUT), eta(near, "kdoj", OUT), eta(near, "klg", RET)) == (63, 60, 110)   # 11:30 + 20
    assert (eta(far, "klg", OUT), eta(far, "kdoj", OUT)) == (arrival_minutes(far[0], CAMPUS, "klg", OUT), None)
    assert eta(far, "klg", OUT) < 3
    at_the_edge = STOPS | {"kdoj": replace(STOPS["kdoj"], geofence_radius_m=0)}
    state, tracking, now = gps("mon", "10:00", 0)
    assert arrival(state, tracking, TIMETABLE, now, replace(CAMPUS, stops=at_the_edge), "klg").minutes == 63


# TC190, R13: at 15:10 E1 is home, and its next leg from KDOJ is the 16:30. Before that it drives over to T02
# for the 16:00, so it is at KTC at 16:04. For KLG and for T08 it is the 16:30. Once the 16:00 has left
# without it, everything is after the 16:30: T02 at 17:00, KTC at 17:04.
def test_tc190_the_next_trip_starts_somewhere_else():
    bus = gps("mon", "15:10", 0)
    assert (eta(bus, "ktc", RET), eta(bus, "klg", OUT), eta(bus, "cluster_t08", RET)) == (54, 83, 106)
    assert eta(gps("mon", "15:59", 0), "ktc", RET) == 33
    assert eta(gps("mon", "16:00", 0), "ktc", RET) == 64
    # The same when no leg from KDOJ is left at all: the 16:00 is the last one of the day.
    last = replace(TIMETABLE, departures=tuple(d for d in TIMETABLE.departures if d.at <= parse_time("16:00")))
    assert (eta(bus, "ktc", RET, last), eta(bus, "klg", OUT, last)) == (54, None)


# --- A moving bus ("turn yes") ---

# TC190, R13: a bus on its way passes the start of its next leg: too early, it waits there; late, it does not.
# T08 comes before that start: no wait. T02 is that start: the time it leaves (Samy, 24 Dec 2026), on its way
# home; on its way out it only passes. At weekends it waits at K9/10.
@pytest.mark.parametrize(("day", "clock", "bus", "index", "target", "minutes"), [
    ("mon", "07:12", "E1", 3, "ktc", 22), ("mon", "07:13", "E1", 3, "ktc", 21), ("mon", "07:20", "E1", 3, "ktc", 21),
    ("mon", "07:12", "E1", 3, "cluster_t08", 14), ("mon", "07:12", "E1", 3, "cluster_t02", 18),
    ("mon", "07:20", "E1", 3, "cluster_t02", 17), ("fri", "12:58", "E3", 7, "cluster_t02", 62),
    ("sat", "07:46", "E1", 4, "kolej_9_10", 14), ("fri", "12:42", "E3", 3, "ktc", 82), ("sat", "07:46", "E1", 4, "ktc", 18), ("mon", "07:36", "E1", 9, "cp", 7),
])
def test_tc190_the_wait_ahead_of_a_moving_bus(day, clock, bus, index, target, minutes):
    assert eta(gps(day, clock, index, bus), target, RET) == minutes


# TC190, R13: on its way out the bus only passes T02: its next leg doesn't start at that visit.
def test_tc190_no_wait_where_the_bus_only_passes():
    assert eta(gps("mon", "07:12", 3), "cluster_t02", OUT) == 11


# TC173, R13: the same between two stops: halfway from CP to N24, 2 min of the 4 are left: T02 in 2 + 13, at 7:28,
# and it leaves there at 7:30.
def test_tc173_the_wait_ahead_of_a_bus_between_two_stops():
    bus = gps("mon", "07:13", 3, share=0.5)
    assert eta(bus, "ktc", RET) == pytest.approx(17 + 4)
    assert eta(bus, "cluster_t02", RET) == pytest.approx(17)
    # Halfway round from T08 to T02, the start is the very next position, and the target or not.
    bus = gps("mon", "07:27", 7, share=0.5)
    assert (eta(bus, "cluster_t02", RET), eta(bus, "ktc", RET)) == pytest.approx((3, 7))


# TC190, R13: parked now, and early again at T02: KDOJ until 11:00, T02 11:29 to 11:30, KTC 11:34.
def test_tc190_two_waits():
    assert eta(gps("mon", "06:00", 0), "ktc", RET) == 94
    assert eta(gps("mon", "10:00", 0), "ktc", RET) == 94
    assert eta(gps("mon", "11:02", 0), "ktc", RET) == 33


# TC204, R13: a bus that will find no trip left at T02 (18:37, the last one was home at 18:23) gives no
# arrival time there or beyond; before it, it does.
def test_tc204_no_trip_left_on_the_way():
    bus = gps("mon", "18:20", 3)
    assert (eta(bus, "ktc", RET), eta(bus, "cluster_t08", RET), eta(bus, "cluster_t02", RET)) == (None, 14, None)


# R13: a stop the bus does not come to again in its cycle, or drives past, has no arrival time.
def test_r13_no_arrival_time_without_a_visit():
    assert eta(gps("mon", "07:36", 9), "klg", OUT) is None
    assert eta(gps("mon", "07:36", 0, "E5"), "klg", OUT) is None


# R13: a spare has no timetable, so it never waits for one, and never gets an estimate.
def test_r13_a_spare_has_no_timetable():
    state, tracking, now = gps("mon", "10:00", 0)
    spare = replace(starting_state(FLEET.bus("S1")), corridor_id="E", path_variant="via_n24")
    assert (eta((spare, tracking, now), "klg", OUT), leaves((spare, tracking, now))) == (3, None)
    for quiet in (spare, starting_state(FLEET.bus("S1"))):
        assert refresh_with_timetable(quiet, Tracking(), TIMETABLE, now, CAMPUS)[0] == quiet
        assert arrival(quiet, Tracking(), TIMETABLE, now, CAMPUS, "klg", OUT) is None


# R3, R13: a bus on another path than its timetable's: the legs' positions mean nothing there.
def test_r3_legs_of_another_path_do_not_count():
    now = on("sat", "10:00")
    state = replace(starting_state(FLEET.bus("E1")), path_variant="via_n24")
    assert refresh_with_timetable(state, Tracking(), TIMETABLE, now, CAMPUS)[0] == state


# --- The leg a live bus is on ---

# R3: scheduled_departure: the leg it waits for, or the one due at its place closest to now: 5 minutes late
# at T08 at 8:31 it is on its 8:00, not on the 9:00. Driving empty to T02 at 15:32 it is on none. At
# K9/10, the end of one leg and the start of the next, it is on the next.
@pytest.mark.parametrize(("day", "clock", "index", "where", "leg"), [
    ("mon", "10:00", 0, {}, "11:00"), ("mon", "08:02", 0, {}, "08:00"), ("mon", "07:28", 8, {}, "07:30"),
    ("mon", "08:20", 5, {}, "08:00"), ("mon", "08:31", 7, {}, "08:00"), ("mon", "08:57", 7, {}, "09:00"),
    ("mon", "08:36", 9, {}, "08:30"), ("mon", "10:50", 0, {"share": 0.5}, "11:00"),
    ("mon", "11:20", 0, {"share": 0.5}, "11:00"), ("mon", "15:32", 1, {}, None),
    ("sat", "07:50", 6, {"share": 0.5}, "08:00"), ("sat", "07:50", 5, {}, "07:30"),
    ("mon", "18:30", 0, {"share": 0.5}, None)])
def test_r3_the_leg_a_bus_is_on(day, clock, index, where, leg):
    assert leaves(gps(day, clock, index, **where)) == leg


# R3: up to and including half an hour from the leg's own time: KDSE is due at 11:06.
def test_r3_half_an_hour_from_the_legs_own_time():
    assert timedelta(minutes=30) == ON_LEG_WITHIN
    assert [leaves(gps("mon", clock, 2)) for clock in ("10:35:59", "10:36", "11:36", "11:36:01")] == [
        None, "11:00", "11:00", "12:00"]


# --- No GPS: the place ---

# TC134, R3: with no live source the place is the timetable's: along the path while on a leg, then round
# from T08 to T02 and waiting there, or waiting at KDOJ. No place before the first leg, after the last, and
# from 14:53 to 16:00, when the next leg starts somewhere else.
@pytest.mark.parametrize(("day", "clock", "place"), [
    ("mon", "06:59:59", None), ("mon", "07:00", ("kdoj", 0, 1, OUT, "klg", "07:00")),
    ("mon", "07:03", ("klg", 1, 1, OUT, "kdse", "07:00")), ("mon", "07:09", ("kdse", 2, 0.5, OUT, "cp", "07:00")),
    ("mon", "07:24:30", ("cluster_t02", 6, 0.5, OUT, "cluster_t08", "07:00")),
    ("mon", "07:26", ("cluster_t08", 7, 1, RET, "cluster_t02", "07:00")),
    ("mon", "07:27:30", ("cluster_t08", 7, 0.5, RET, "cluster_t02", "07:00")),
    ("mon", "07:29", ("cluster_t02", 8, None, RET, "ktc", "07:30")),
    ("mon", "07:30", ("cluster_t02", 8, 1, RET, "ktc", "07:30")),
    ("mon", "07:51:30", ("klg", 13, 0.5, RET, "kdoj", "07:30")),
    ("mon", "07:53", ("kdoj", 0, None, OUT, "klg", "08:00")), ("mon", "10:00", ("kdoj", 0, None, OUT, "klg", "11:00")),
    ("mon", "14:52", ("klg", 13, pytest.approx(1 / 3), RET, "kdoj", "14:30")), ("mon", "14:53", None),
    ("mon", "15:59", None), ("mon", "16:00", ("cluster_t02", 8, 1, RET, "ktc", "16:00")),
    ("mon", "18:22", ("klg", 13, pytest.approx(1 / 3), RET, "kdoj", "18:00")), ("mon", "18:23", None),
    ("sat", "07:53", ("kolej_9_10", 6, None, RET, "ktc", "08:00")),
])
def test_tc134_the_estimated_place(day, clock, place):
    s = estimate(day, clock)
    assert (s.at_stop, s.last_heard_at, s.status) == (None, None, None)
    if place is None:
        assert s == unheard(day)[0]
    else:
        assert s.position_source == "timetable"
        assert (s.position, s.path_index, s.segment_left, s.direction, s.next_stop,
                f"{s.scheduled_departure:%H:%M}") == place
        assert s.to_dict()["scheduled_departure"] == f"{place[-1]}:00"


# TC134, R3: the live source is used while there is one; after that the estimate, labelled.
def test_tc134_the_estimate_comes_last():
    state, tracking, now = gps("mon", "07:12", 3)
    assert refresh_with_timetable(state, tracking, TIMETABLE, now + POSITION_LIVE_FOR, CAMPUS)[0].position_source == "paj_gps"
    later = now + POSITION_LIVE_FOR + timedelta(seconds=1)
    quiet, memory = refresh_with_timetable(state, tracking, TIMETABLE, later, CAMPUS)
    assert (quiet.position, quiet.position_source) == ("cp", "timetable")
    assert memory == tracking
    # arrival looks at `now` itself: a record from before the GPS went quiet is not used as live.
    assert arrival(state, tracking, TIMETABLE, later, CAMPUS, "n24", OUT).approximate is True


# R3, D3: an estimate is not hearing from the bus: last_heard_at and the status stay as they were.
def test_r3_an_estimate_is_not_hearing_from_the_bus():
    state, tracking, now = gps("mon", "07:12", 3)
    state = replace(state, status=BusStatus.ON_BREAK, on_break_since=now)
    quiet, _ = refresh_with_timetable(state, tracking, TIMETABLE, on("mon", "07:40"), CAMPUS)
    assert quiet.position_source == "timetable"
    assert (quiet.last_heard_at, quiet.status, quiet.on_break_since) == (now, BusStatus.ON_BREAK, now)


# TC206, R3: by the timetable E1 is at KDSE; its GPS comes back at CP on its way home. It is placed from the
# readings alone, exactly as a bus that never had an estimate.
def test_tc206_gps_comes_back():
    (with_estimate, memory), now = unheard("mon"), on("mon", "08:06")
    with_estimate, memory = refresh_with_timetable(with_estimate, memory, TIMETABLE, now, CAMPUS)
    assert (with_estimate.position, with_estimate.direction) == ("kdse", OUT)
    assert (memory.fixes, memory.heard_at, memory.read_at, memory.place) == ({}, {}, None, Place())
    without, tracking = unheard("mon")
    for stop in ("n24", "n24", "cp", "cp"):
        now += timedelta(seconds=10)
        fix = Fix("paj_gps", STOPS[stop].lat, STOPS[stop].lng, now, now)
        with_estimate, memory = refresh_with_timetable(
            *receive(with_estimate, memory, fix, CAMPUS), TIMETABLE, now, CAMPUS)
        without, tracking = receive(without, tracking, fix, CAMPUS)
        assert memory == tracking
        assert replace(with_estimate, scheduled_departure=None) == without
    assert (with_estimate.position, with_estimate.direction, with_estimate.position_source) == ("cp", RET, "paj_gps")


# TC175, R3: heard, but its direction isn't known (or not at any stop yet): no arrival time, no place
# from the timetable, and no leg.
@pytest.mark.parametrize("place", [Place("cp", None, at_stop=True), Place()])
def test_tc175_no_estimate_in_place_of_an_unknown_direction(place):
    state, tracking, now = gps("mon", "07:12", 3)
    tracking = replace(tracking, place=place)
    state, tracking = refresh_with_timetable(state, tracking, TIMETABLE, now, CAMPUS)
    assert (state.position, state.path_index, state.scheduled_departure) == (place.stop, None, None)
    assert {eta((state, tracking, now), stop, way) for stop in STOPS for way in (OUT, RET, None)} == {None}


# R3, tracker 3.20: for any bus, at any two moments of any day, an estimate never looks like a departure:
# at_stop is never True nor False. An approximate time is never negative, and due no more than 5 min ago.
@given(st.sampled_from(["E1", "E2", "E3", "E4", "E5"]), st.sampled_from(WEEK),
       st.lists(st.integers(0, 24 * 3600 - 1), min_size=2, max_size=6).map(sorted),
       st.sampled_from(sorted(STOPS)), st.sampled_from([OUT, RET, None]))
def test_r3_property_an_estimate_never_looks_like_a_departure(bus, day, seconds, target, direction):
    state, tracking = unheard(day, bus)
    for second in seconds:
        now = on(day, "00:00") + timedelta(seconds=second)
        state, tracking = refresh_with_timetable(state, tracking, TIMETABLE, now, CAMPUS)
        assert state.at_stop is None
        assert (state.position is None) == (state.position_source is None) == (state.path_index is None)
        found = arrival(state, tracking, TIMETABLE, now, CAMPUS, target, direction)
        if found:
            assert found.approximate
            assert found.minutes == pytest.approx(max(0, (found.due - now) / timedelta(minutes=1)))
            assert now - found.due <= DUE_KEPT_FOR


# --- No GPS: the arrival time ---

# TC134, S2, R3, R13: the timetable's own time at the stop, inside the direction asked for. It exists with
# no place too (6:40, 15:10). People going home get on at T08 while the bus is on its way out (7:26).
@pytest.mark.parametrize(("day", "clock", "bus", "target", "direction", "expected"), [
    ("mon", "06:40", "E1", "klg", OUT, ("07:03", 23)), ("mon", "07:10", "E1", "cp", OUT, ("07:12", 2)),
    ("mon", "07:10", "E1", "ktc", RET, ("07:34", 24)), ("mon", "07:10", "E1", "cluster_t08", RET, ("07:26", 16)),
    ("mon", "07:10", "E1", "cluster_t08", OUT, ("07:26", 16)), ("mon", "07:10", "E1", "kdoj", RET, ("07:53", 43)),
    ("mon", "07:10", "E1", "cluster_t02", RET, ("07:30", 20)), ("mon", "07:20", "E1", "cp", None, ("07:41", 21)),
    ("mon", "10:00:30", "E1", "klg", OUT, ("11:03", 62.5)), ("mon", "15:10", "E1", "ktc", RET, ("16:04", 54)),
    ("mon", "18:30", "E1", "klg", OUT, None), ("mon", "07:45", "E5", "klg", OUT, None),
    ("mon", "07:10", "E1", "jalan_amal_1", OUT, None), ("sat", "10:00", "E5", "cp", OUT, None),
    ("fri", "13:00", "E3", "ktc", RET, ("14:04", 64)),
])
def test_tc134_r3_the_timetables_time(day, clock, bus, target, direction, expected):
    assert due(day, clock, target, direction, bus) == expected


# R3, S2: a time that has just passed counts for 5 minutes, as 0: ORBIT doesn't know that the bus left.
def test_r3_a_time_that_has_just_passed():
    assert timedelta(minutes=5) == DUE_KEPT_FOR
    assert [due("mon", clock, "kdoj", OUT) for clock in ("07:00", "07:03", "07:05", "07:05:01")] == [
        ("07:00", 0), ("07:00", 0), ("07:00", 0), ("08:00", pytest.approx(55 - 1 / 60))]


# R3: the first time due, also when the travel times say that two legs overlap.
def test_r3_the_first_time_due_when_legs_overlap():
    slow = replace(TIMETABLE, departures=tuple(
        replace(d, arrives_at=d.at + 52, end=14) if d.start == 0 else d for d in TIMETABLE.departures))
    found = arrival(*unheard("mon"), slow, on("mon", "07:20"), CAMPUS, "ktc", RET)
    assert f"{found.due:%H:%M}" == "07:33"
    found = arrival(*unheard("mon"), slow, on("mon", "07:39"), CAMPUS, "kdoj", RET)
    assert f"{found.due:%H:%M}" == "07:52"
    # The place is the last leg's to start.
    state, _ = refresh_with_timetable(*unheard("mon"), slow, on("mon", "07:34"), CAMPUS)
    assert (state.path_index, state.segment_left) == (9, 1)


# R3: the campus clock decides the day and the time, whatever zone `now` is in: 23:00 UTC on Sunday is 7:00 on
# Monday. A time with no zone is campus time. What comes out is campus time.
def test_r3_the_campus_clock():
    sunday = datetime(2026, 12, 20, 23, 0, tzinfo=UTC)
    for now in (sunday, on("mon", "07:00").replace(tzinfo=None)):
        assert arrival(*unheard("mon"), TIMETABLE, now, CAMPUS, "klg", OUT) == Arrival(3, True, on("mon", "07:03"))
        state, _ = refresh_with_timetable(*unheard("mon"), TIMETABLE, now, CAMPUS)
        assert (state.position, state.scheduled_departure) == ("kdoj", on("mon", "07:00"))
        assert state.scheduled_departure.tzinfo is CAMPUS_TIME


# R3, R13: a leg just after midnight is like any other: KDOJ 0:05, T02 0:35.
def test_r3_a_leg_just_after_midnight():
    first = [d for d in TIMETABLE.on("mon") if d.bus_id == "E1"][:2]
    night = replace(TIMETABLE, departures=tuple(
        replace(d, at=d.at - 415, arrives_at=d.arrives_at - 415) for d in first))
    state, tracking = refresh_with_timetable(*unheard("mon"), night, on("mon", "00:20"), CAMPUS)
    assert (state.position, state.segment_left) == ("cp", 0.25)
    assert arrival(state, tracking, night, on("mon", "00:20"), CAMPUS, "ktc", OUT).minutes == 4


# R3: the answer can't be changed by accident.
def test_r3_an_arrival_is_frozen():
    with pytest.raises(FrozenInstanceError):
        Arrival(1, False, None).minutes = 0
