"""Tests for when a bus has left a stop, on which trip, and whether it was full (agents/bus_departures.py; Block 3
task 5): R2, R3, R5, TC166, TC191. The brief's table, on the real road, is in test_shipped_data.py.

The small network's paths and timetable, with its stops drawn on a grid, about 667 m apart. Via N24: KDOJ 0, KLG 1,
KDSE 2, CP 3, N24 4, KTC 5, T02 6, T08 7, T02 8, KTC 9, N24 10, CP 11, KDSE 12, KLG 13, KDOJ. E1 goes out at 7:00, home
from T02 at 7:30.
"""

from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from agents.bus_agent import starting_state
from agents.bus_departures import Run, Trip, Watch, _is_possible, departures
from agents.bus_load import DoorCount, Tap, receive_count, receive_driver_tap, receive_rider_tap, refresh_load, starting_loads
from agents.bus_timetable import refresh_with_timetable
from agents.bus_tracking import Fix, Tracking, receive
from config.thresholds import (
    DRIVE_PAST_READINGS,
    DRIVE_PAST_WITHIN,
    FULL_MARGIN,
    ON_ITS_WAY_M,
    ON_LEG_WITHIN,
    TOP_SPEED,
    TRIP_EARLY,
)
from contracts.departure import CAMPUS_TIME, TurnedAway
from route_map.campus import load_campus
from route_map.fleet import load_fleet
from route_map.stops import Stop, distance_m
from route_map.timetable import load_timetable
from small_network import small

# The small, frozen network in place of config/ (tests/small_network.py).
load_campus, load_fleet, load_timetable = small(load_campus), small(load_fleet), small(load_timetable)
FLEET, TIMETABLE = load_fleet(), load_timetable()

# Column and row (0.006 degrees, about 667 m, each) of every stop.
GRID = {"kdoj": (0, 0), "klg": (1, 0), "kdse": (2, 0), "cp": (3, 0), "n24": (4, 0), "jalan_amal_1": (4, 1),
        "ktc": (5, 0), "cluster_t02": (6, 0), "cluster_t08": (7, 0), "kolej_9_10": (5, 2)}
STOPS = {s: Stop(s, s, 1.54 + 0.006 * row, 103.612 + 0.006 * col, 80) for s, (col, row) in GRID.items()}
CAMPUS = replace(load_campus(), stops=STOPS)
OUT, HOME = "0700-outbound", "0730-return"


def _campus(**metres):
    """The campus with some stops elsewhere: that many metres east of KDOJ."""
    lat, lng = STOPS["kdoj"].lat, STOPS["kdoj"].lng
    moved = {s: replace(STOPS[s], lat=lat, lng=lng + m / distance_m(lat, lng, lat, lng + 1)) for s, m in metres.items()}
    return replace(CAMPUS, stops=STOPS | moved)


def on(clock, day=21):
    """A time on Monday 21 Dec 2026 (or another ``day``), on the campus clock."""
    hours, minutes, seconds = (*map(int, clock.split(":")), 0)[:3]
    return datetime(2026, 12, day, hours, minutes, seconds, tzinfo=CAMPUS_TIME)


class Bus:
    """A bus sending a position every 10 seconds, and what ORBIT makes of it. The first one is 10 seconds after
    ``clock``. A place is a position on the path; 0.5 is halfway from KDOJ to KLG."""

    def __init__(self, clock="6:59", variant="via_n24", bus="E1", counter=True, day=21, campus=CAMPUS):
        bus = replace(FLEET.bus(bus), has_door_counter=counter)
        self.state = replace(starting_state(bus), path_variant=variant)
        self.tracking, self.loads, self.watch = Tracking(), starting_loads(bus), Watch()
        self.now, self.campus, self.reports = on(clock, day), campus, []

    def look(self, after=0):
        """A tick, that many seconds on, with the timetable's estimate where there is no position."""
        self.now += timedelta(seconds=after)
        self.state, self.tracking = refresh_with_timetable(self.state, self.tracking, TIMETABLE, self.now, self.campus)
        self.state, self.loads = refresh_load(self.state, self.tracking, self.loads, self.now)
        self.state, self.tracking, self.loads, self.watch, reports = departures(
            self.state, self.tracking, self.loads, self.watch, TIMETABLE, self.now, self.campus)
        self.reports += [(self.now, facts) for facts in reports]
        return self

    def send(self, place, after=10, north=0):
        """One position, ``north`` metres north of the road."""
        path = self.campus.road("E", self.state.path_variant).path
        here, there = (self.campus.stops[path[(int(place) + k) % (len(path) - 1)]] for k in (0, 1))
        share = place % 1
        self.now += timedelta(seconds=after)
        fix = Fix("paj_gps", here.lat + (there.lat - here.lat) * share + north / 111_195,
                  here.lng + (there.lng - here.lng) * share, self.now, self.now)
        self.state, self.tracking = receive(self.state, self.tracking, fix, self.campus)
        return self.look()

    def stand(self, place, readings=3):
        for _ in range(readings):
            self.send(place)
        return self

    def drive(self, start, end, readings=6):
        """From stop to stop: that many readings on the way to each, none in a stop's circle."""
        for place in range(start, end):
            for k in range(readings):
                self.send(place + (k + 1) / (readings + 1))
            if place < end - 1:
                self.send(place + 1)
        return self

    def door(self, boarded, alighted=0, sent=None):
        message = DoorCount(boarded, alighted, sent or self.now, self.now)
        self.state, self.tracking, self.loads = receive_count(
            self.state, self.tracking, self.loads, message, TIMETABLE, self.campus)
        return self.look()

    def tap(self, level, who="driver", sent=None):
        tap = Tap(level, sent or self.now, self.now)
        if who == "driver":
            heard = receive_driver_tap(self.state, self.tracking, self.loads, tap, self.campus)
        else:
            heard = receive_rider_tap(self.state, self.tracking, self.loads, who, tap, self.campus)
        self.state, self.tracking, self.loads = heard
        return self.look()

    @property
    def trips(self):
        return [(f.stop_id, f.departure_id.split("-", 2)[2]) for _, f in self.reports]

    @property
    def when(self):
        return [f"{f.departed_at:%H:%M:%S}" for _, f in self.reports]

    @property
    def full(self):
        return [(f.stop_id, f.left_full) for _, f in self.reports]

    @property
    def boarded(self):
        return [(f.stop_id, f.boarded) for _, f in self.reports]


def at_kdoj(**given):
    """E1 stands at KDOJ from 6:59:10 to 7:00, and its counter gives a sign of life at 6:59:20."""
    return Bus(**given).stand(0, 2).door(0).stand(0, 4)


def leaving_klg(**given):
    """E1 leaves KDOJ at 7:00 and stands at KLG from 7:01:10 to 7:01:30."""
    return at_kdoj(**given).drive(0, 1).stand(1)


# --- When a bus has left ---

# R3: it has left KDOJ once two readings in a row are 200 m nearer to KLG than KDOJ is; the time is the last reading at
# KDOJ. (On the way 95, 190, 286 and 381 m have gone.)
def test_r3_on_its_way_to_the_next_stop():
    assert (ON_ITS_WAY_M, TOP_SPEED) == (200, 25)
    bus = Bus().stand(0, 6)
    for k, reports in ((1, 0), (2, 0), (3, 0), (4, 1), (5, 1)):
        assert len(bus.send(k / 7).reports) == reports
    [(heard, facts)] = bus.reports
    assert (facts.departed_at, heard) == (on("7:00"), on("7:00:40"))
    assert facts.to_dict() == {
        "departure_id": "E1-20261221-0700-outbound", "bus_id": "E1", "corridor_id": "E", "stop_id": "kdoj",
        "direction": "outbound", "departed_at": "2026-12-21T07:00:00+08:00", "left_full": None, "boarded": None,
        "turned_people_away": None}


# R3: the limit itself counts, and one reading further back starts the two again.
def test_r3_the_limit_of_on_its_way():
    whole = distance_m(STOPS["kdoj"].lat, STOPS["kdoj"].lng, STOPS["klg"].lat, STOPS["klg"].lng)
    for metres, reports in ((201, 1), (199, 0)):
        assert len(Bus().stand(0, 6).stand(metres / whole, 2).reports) == reports
    assert Bus().stand(0, 6).send(0.4).send(0.2).send(0.4).reports == []


# R3: where the next stop is closer than 400 m, half the way is enough: 150 of 300 m.
def test_r3_half_the_way_to_a_stop_close_by():
    near = _campus(klg=300)
    assert len(Bus(campus=near).stand(0, 6).stand(0.51, 2).reports) == 1
    assert Bus(campus=near).stand(0, 6).stand(0.49, 2).reports == []


# R3: exactly half the way counts, and it is half, not rounded down: 150 m of 301 are not enough.
def test_r3_exactly_half_the_way():
    near = _campus(klg=346)
    a, b = near.stops["kdoj"], near.stops["klg"]
    whole = distance_m(a.lat, a.lng, b.lat, b.lng)
    assert whole - distance_m(a.lat, a.lng + (b.lng - a.lng) * 0.5, b.lat, b.lng) == whole / 2
    assert len(Bus(campus=near).stand(0, 6).stand(0.5, 2).reports) == 1
    assert Bus(campus=_campus(klg=301)).stand(0, 6).stand(150.2 / 301, 2).reports == []


# R3: parked far from the pin a bus is out of the stop's circle, and still there: how far it is says nothing.
def test_r3_a_bus_out_of_the_circle_has_not_left():
    bus = Bus().stand(0, 3)
    for _ in range(5):
        bus.send(0).send(0, north=140).send(0, north=140)
    assert (bus.reports, bus.state.at_stop) == ([], False)
    bus.drive(0, 1)
    assert bus.when == ["07:01:40"]


# R3: found late, at KLG already, with no reading on the way that was near enough: the time is still the last at KDOJ.
def test_r3_seen_at_the_next_stop():
    bus = Bus().stand(0, 6).send(0.2).send(0.25, after=20).send(1).send(1)
    assert (bus.trips, bus.when) == ([("kdoj", OUT)], ["07:00:00"])
    assert bus.reports[0][0] == on("7:00:50")


# R3: the stops between two where the bus was seen were passed: each its own departure, with the time worked out from the
# travel times. KDOJ 7:00, CP 7:01:20: KLG after 3 of 12 minutes, KDSE after 6.
def test_r3_stops_passed_unseen():
    bus = Bus().stand(0, 6).send(0.2).send(3, after=70).send(3)
    assert (bus.trips, bus.when) == (
        [("kdoj", OUT), ("klg", OUT), ("kdse", OUT)], ["07:00:00", "07:00:20", "07:00:40"])


# R3: the same from an odd place on, with three different travel times: KLG 7:01:30, N24 80 seconds later; KDSE after 3 of 13
# minutes, CP after 9. The times are whole seconds.
def test_r3_stops_passed_after_klg():
    bus = leaving_klg().stand(1.2, 1).send(4, after=75).send(4)
    left = [(facts.stop_id, facts.departed_at) for _, facts in bus.reports]
    assert left == [("kdoj", on("7:00")), ("klg", on("7:01:30")), ("kdse", on("7:01:49")), ("cp", on("7:02:28"))]


# R3: so too when ORBIT had seen it leave: the time runs from the last reading at the stop, and it isn't told twice.
def test_r3_a_stop_passed_after_it_was_seen_to_leave():
    bus = Bus().stand(0, 6).drive(0, 1, 6)
    bus.send(2.5).send(2.5)
    assert bus.trips == [("kdoj", OUT)]
    bus.send(3).send(3)
    assert (bus.trips, bus.when) == (
        [("kdoj", OUT), ("klg", OUT), ("kdse", OUT)], ["07:00:00", "07:00:22", "07:00:45"])


# R3: a stop with one reading there was seen: its time is that reading's, not one worked out.
def test_r3_one_reading_at_a_stop_it_drove_past():
    bus = Bus().stand(0, 6).drive(0, 1).send(1).drive(1, 2).stand(2).drive(2, 3)
    assert (bus.trips, bus.when) == (
        [("kdoj", OUT), ("klg", OUT), ("kdse", OUT)], ["07:00:00", "07:01:10", "07:02:40"])


# R3: E5 (this path) doesn't call at KLG and KDSE: no report, seen there or not.
def test_r3_only_where_it_calls():
    bus = Bus("7:39", "via_n24_kdoj_only", "E5").stand(0, 6).drive(0, 3).stand(3).drive(3, 4)
    assert bus.trips == [("kdoj", "0740-outbound"), ("cp", "0740-outbound")]


# R3: two places too far apart for the time between (90 km/h): ORBIT had the bus wrong, so the stops between are not
# reported, nor the first. CP is 2001 m from KDOJ, 1841 between the two circles: 73.7 seconds.
@pytest.mark.parametrize(("seconds", "reports"), [(74, 3), (73, 0)])
def test_r3_faster_than_a_bus_can_drive(seconds, reports):
    bus = Bus().stand(0, 6).send(3, after=seconds)
    assert bus.reports == []
    assert len(bus.send(3).reports) == reports


# R3: each stop with its own radius: with 100 m at KDOJ and 200 at CP, 1701 metres: 68.04 seconds.
@pytest.mark.parametrize(("seconds", "reports"), [(69, 3), (68, 0)])
def test_r3_the_two_circles_have_their_own_radius(seconds, reports):
    wide = {"kdoj": replace(STOPS["kdoj"], geofence_radius_m=100), "cp": replace(STOPS["cp"], geofence_radius_m=200)}
    bus = Bus(campus=replace(CAMPUS, stops=STOPS | wide)).stand(0, 6).send(3, after=seconds).send(3)
    assert len(bus.reports) == reports


# R3: exactly as fast as a bus can drive is still possible: 250 metres outside the two circles in 10 seconds.
def test_r3_exactly_as_fast_as_a_bus_drives():
    a, b = CAMPUS.stops["kdoj"], CAMPUS.stops["klg"]
    whole = distance_m(a.lat, a.lng, b.lat, b.lng)
    stops = STOPS | {"kdoj": replace(a, geofence_radius_m=whole / 2), "klg": replace(b, geofence_radius_m=whole / 2 - 250)}
    assert whole - whole / 2 - (whole / 2 - 250) == 250
    campus, start = replace(CAMPUS, stops=stops), on("7:00")
    road = campus.road("E", "via_n24")
    for seconds, possible in ((10, True), (9, False)):
        there = start + timedelta(seconds=seconds)
        assert _is_possible(road, campus, (0, Run("kdoj", start, start)), (1, Run("klg", there, there))) is possible


# R3: the places after the two too far apart are fine again: KDOJ to one reading at CP in 30 seconds, then N24.
def test_r3_only_what_is_too_far_apart():
    bus = Bus().stand(0, 6).send(3, after=30).drive(3, 4, 2).stand(4)
    assert (bus.trips, bus.when) == ([("cp", OUT)], ["07:00:30"])


# R3, R2: when ORBIT had the bus wrong, what it knew of the stop before counts for nothing: people who got on before the
# bus was first seen at CP did not get on there, and nobody saw it drive past.
def test_r3_wrong_until_then():
    bus = Bus().stand(0, 6).look(after=10).door(9).send(3).send(3).door(4).drive(3, 4).stand(4)
    assert (bus.trips, bus.boarded) == ([("cp", OUT)], [("cp", 4)])
    bus = Bus(counter=False).stand(0, 6).send(3).send(3).drive(3, 4).stand(4)
    assert bus.boarded == [("cp", None)]


# R3, TC166: after more than 90 seconds with no reading ORBIT starts again: nothing from before the gap or inside it is
# reported, and the first report is for a stop it is seen at after that. After 90 seconds it still goes on.
@pytest.mark.parametrize(("seconds", "trips"), [
    (90, [("kdoj", OUT), ("klg", OUT), ("kdse", OUT), ("cp", OUT)]), (91, [("cp", OUT)])])
def test_tc166_nothing_from_before_a_gap(seconds, trips):
    bus = Bus().stand(0, 6).send(3, after=seconds).stand(3).drive(3, 4).stand(4)
    assert bus.trips[:len(trips)] == trips and len(bus.trips) == len(trips)


# TC166, R3: with no position the timetable's estimate moves the record along the whole trip, and nothing is reported. (What the
# app says then comes later.)
def test_tc166_an_estimate_is_never_a_departure():
    bus = Bus().stand(0, 3)
    places = {bus.look(after=60).state.position for _ in range(60)}
    assert places >= {"klg", "cp", "cluster_t08"}
    assert bus.reports == []


# R3: the first report is for the first stop after the direction is known, and the one before it: KTC and T02 are passed
# on the way out and home. Seen at KTC, then N24: going home.
def test_r3_the_direction_is_known_late():
    bus = Bus("7:33").stand(9).drive(9, 10)
    assert (bus.state.direction, bus.reports) == (None, [])
    bus.stand(10).drive(10, 11)
    assert bus.trips == [("ktc", HOME), ("n24", HOME)]
    assert bus.when == ["07:33:30", "07:35:00"]


# R3: the same from KDOJ's side: first seen at KLG, then at KDOJ: KLG was on the way home, before the end of the cycle.
def test_r3_first_seen_just_before_the_end_of_the_cycle():
    bus = Bus("7:52").stand(13).drive(13, 14).stand(14)
    assert bus.trips == [("klg", HOME)]


# R3: a bus that drifts out by a wrong reading or two and is at its stop again has not been anywhere: noise at KLG while
# it stands at KDOJ, then the real drive past KLG.
def test_r3_noise_is_no_visit():
    bus = Bus().stand(0, 2).send(1).stand(0, 6).drive(0, 2).stand(2)
    assert bus.trips == [("kdoj", OUT), ("klg", OUT)]
    assert bus.when == ["07:00:30", "07:01:40"]


# R3: so too when ORBIT hadn't seen it leave the stop before: KLG at 7:00:50, not after half of the 100 seconds to KDSE.
def test_r3_one_reading_between_two_stops():
    bus = Bus().stand(0, 6).send(0.2).send(1, after=30).send(2, after=60).send(2)
    assert (bus.trips, bus.when) == ([("kdoj", OUT), ("klg", OUT)], ["07:00:00", "07:00:40"])


# R3: noise at KDSE while the bus stands at KDOJ is not when it passed KDSE: 7:00 to 7:01:20, so that is 7:00:40.
def test_r3_noise_is_not_when_it_passed():
    bus = Bus("6:58:50").stand(0, 2).send(2).stand(0, 4).send(0.2).send(3, after=70).send(3)
    assert bus.trips == [("kdoj", OUT), ("klg", OUT), ("kdse", OUT)]
    assert bus.when == ["07:00:00", "07:00:20", "07:00:40"]


# R3: one reading back at KDOJ, after it was seen to leave, doesn't change when it left: the times of the stops after it run
# from 7:00.
def test_r3_the_time_it_left_stays():
    bus = Bus().stand(0, 6).stand(0.5, 2).send(0).send(0.5).send(3, after=40).send(3)
    assert bus.when == ["07:00:00", "07:00:20", "07:00:40"]


# R3: it got to KLG with the first reading there after the last at KDOJ, noise at KDSE or not.
def test_r3_when_it_arrived():
    bus = Bus().stand(0, 6).drive(0, 1, 2).send(1).send(2).stand(1, 2)
    assert bus.watch.runs[0] == Run("klg", on("7:00:30"), on("7:00:30"))
    bus = Bus().stand(0, 2).send(1).stand(0, 3).send(0.3).stand(1, 2)
    assert bus.watch.runs == (Run("klg", on("7:00:20"), on("7:00:30")),)


# R3: ORBIT thought it had left, and it stands at the stop again: at KDOJ it was only parked elsewhere for a while. The
# departure is told once, on one trip.
def test_r3_it_came_back():
    bus = Bus().stand(0, 6).stand(0.5, 2)
    assert bus.trips == [("kdoj", OUT)]
    assert bus.watch.left_at == on("7:00")
    bus.stand(0, 3)
    assert bus.watch.left_at is None
    bus.drive(0, 1).stand(1).drive(1, 2)
    assert bus.trips == [("kdoj", OUT), ("klg", OUT)]


# R2: after it came back nobody saw it come to that stop, so it doesn't count as driving past, though its last readings there are
# only 10 seconds apart.
def test_r2_it_came_back_is_not_driving_past():
    bus = Bus(counter=False).stand(0, 6).tap("full").drive(0, 1).stand(1, 2).drive(1, 2, 4)
    assert bus.full == [("kdoj", True), ("klg", True)]
    bus.stand(1, 2).drive(1, 2, 4)
    assert (bus.trips[2:], bus.state.left_full) == ([], None)


# R3: noise around the next stop's circle isn't coming back to the last one.
def test_r3_one_reading_back_is_not_coming_back():
    bus = Bus().stand(0, 6).stand(0.5, 2).send(0).send(0.5)
    assert bus.watch.left_at == on("7:00")


# R3: readings that all come in at once, after a delay, are all looked at. Each once.
def test_r3_every_reading_is_looked_at_once():
    bus = Bus().stand(0, 6)
    state, tracking, loads, watch = bus.state, bus.tracking, bus.loads, bus.watch
    for k, share in enumerate((0.2, 0.4, 0.6, 0.8), 1):
        now = on("7:00") + timedelta(seconds=10 * k)
        fix = Fix("paj_gps", STOPS["kdoj"].lat, STOPS["kdoj"].lng + 0.006 * share, now, now)
        state, tracking = receive(state, tracking, fix, CAMPUS)
    assert len(tracking.readings) == 4
    state, tracking, loads, watch, reports = departures(state, tracking, loads, watch, TIMETABLE, now, CAMPUS)
    assert (len(reports), tracking.readings) == (1, ())
    assert departures(state, tracking, loads, watch, TIMETABLE, now, CAMPUS)[4] == ()


# R3: the memory is frozen, and a bus with no path yet, or a spare on standby, leaves nothing.
def test_r3_no_path_no_departure():
    watch = Watch()
    with pytest.raises(FrozenInstanceError):
        watch.index = 3
    spare = Bus(bus="S1", variant=None)
    for _ in range(3):
        spare.now += timedelta(seconds=10)
        fix = Fix("paj_gps", 1.54, 103.612, spare.now, spare.now)
        spare.state, spare.tracking = receive(spare.state, spare.tracking, fix, CAMPUS)
        spare.look()
    assert (spare.reports, spare.watch) == ([], Watch())


# --- On which trip ---

# R3: leaving KDOJ up to 10 minutes early is on the trip; earlier is driving empty: no report at any stop.
@pytest.mark.parametrize(("clock", "trips"), [
    ("10:49", [("kdoj", "1100-outbound"), ("klg", "1100-outbound")]), ("10:48", [])])
def test_r3_too_early_for_the_trip(clock, trips):
    assert timedelta(minutes=10) == TRIP_EARLY
    bus = Bus(clock).stand(0, 6).drive(0, 1).stand(1).drive(1, 2)
    assert bus.trips == trips
    assert bus.watch.trip == Trip(bus.watch.trip.leg, 1) and (bus.watch.trip.leg is None) == (not trips)


# R3: parked where ORBIT hardly sees it, a bus seems to have left KDOJ at 10:49:50, and is first seen on its way at
# 10:50:10: it may have left in time, so it isn't called empty, and the next stop settles which trip it is on.
def test_r3_it_may_have_left_in_time():
    bus = Bus("10:48:50").stand(0, 6)
    bus.stand(0.5, 2)
    assert (bus.reports, bus.watch.trip) == ([], None)
    bus.drive(0, 1).stand(1).drive(1, 2)
    assert bus.trips == [("klg", "1100-outbound")]


# R3: the trip is picked at its first stop and kept: the 7:00, stuck at KLG until 7:50, doesn't become the 8:00.
def test_r3_the_trip_is_kept():
    bus = leaving_klg().stand(1, 300).drive(1, 3).stand(3).drive(3, 4)
    assert bus.trips == [(stop, OUT) for stop in ("kdoj", "klg", "kdse", "cp")]
    assert bus.when[1] == "07:51:30"


# R3: first seen in the middle of a trip, by the timetable: KDSE at 7:37 is nearer to the 8:00 than to the 7:00. Then
# it is kept.
def test_r3_first_seen_in_the_middle_of_a_trip():
    bus = Bus("7:37").stand(2).drive(2, 3).stand(3).drive(3, 4).stand(4)
    assert bus.trips == [("kdse", "0800-outbound"), ("cp", "0800-outbound")]


# R3: T06 and T08 are for the way home, on the bus's very next trip; T02 on the way out is still the trip out.
def test_r3_people_at_t08_go_home():
    bus = Bus("7:22:30").stand(5).drive(5, 6).stand(6).drive(6, 7).stand(7).drive(7, 8).stand(8, 12).drive(8, 9).stand(9)
    assert bus.trips == [("ktc", OUT), ("cluster_t02", OUT), ("cluster_t08", HOME), ("cluster_t02", HOME)]
    assert [f.direction for _, f in bus.reports] == ["outbound", "outbound", "return", "return"]


# R3: E2's 12:15 on a Friday is followed by the 14:15 from KDOJ: nobody goes home on it, so T08 gets no report.
def test_r3_no_trip_home_comes_next():
    bus = Bus("12:14", "via_jalan_amal", "E2", day=25).stand(0, 6).drive(0, 7).stand(7).drive(7, 8).stand(8)
    assert bus.trips[-1] == ("cluster_t02", "1215-outbound")
    assert len(bus.trips) == 7


# R3: E1 comes empty to T02 for the 16:00 home, straight from KTC. The tracker has it at T02 on the way out; the road it
# takes says it was there to go home. The record then has the trip home.
@pytest.mark.parametrize("quickly", [False, True])
def test_r3_straight_to_t02_for_a_trip_home(quickly):
    bus = Bus("15:33").stand(0, 6).drive(0, 6).stand(6, 6)
    assert (bus.reports, bus.state.path_index) == ([], 6)
    bus.now = on("16:00")
    bus.watch, bus.tracking = replace(bus.watch, read_at=bus.now), replace(bus.tracking, read_at=bus.now)
    bus.stand(6, 2)
    if quickly:
        bus.send(9, after=60).send(9)
    else:
        bus.drive(8, 9)
        assert (bus.state.path_index, bus.state.direction, bus.state.next_stop) == (8, "return", "ktc")
    assert (bus.trips, bus.when) == ([("cluster_t02", "1600-return")], ["16:00:20"])
    bus.stand(9).drive(9, 10).stand(10)
    assert bus.trips == [("cluster_t02", "1600-return"), ("ktc", "1600-return")]


# R3: a bus on a trip out goes on to T08: the road home from T02 isn't looked at before that.
def test_r3_on_a_trip_out_it_goes_round():
    bus = Bus("7:21").stand(5).drive(5, 6).stand(6).stand(8.4, 2)
    assert [trip for trip in bus.trips if trip[1] == HOME] == []


# R3: round the Cluster with no reading at T08: back at T02 it hasn't come back, it is on its way home.
def test_r3_t08_unseen():
    bus = Bus("7:25").stand(5).drive(5, 6).stand(6).stand(6.5, 4).stand(8, 3).drive(8, 9).stand(9).drive(9, 10).stand(10)
    assert bus.trips == [("ktc", OUT), ("cluster_t02", OUT), ("cluster_t08", HOME), ("cluster_t02", HOME), ("ktc", HOME)]


# R3: K9/10 at the weekend: the end of the trip out is the start of the trip home.
def test_r3_the_turn_at_the_weekend():
    bus = Bus("7:55", "weekend_k9_10_via_n24", day=26).stand(5).drive(5, 6).stand(6, 20).drive(6, 7).stand(7)
    assert bus.trips == [("ktc", "0730-outbound"), ("kolej_9_10", "0800-return")]


# R3: after a gap of up to 30 minutes the bus is still on its trip; after a longer one the timetable says which. The 7:00 leaves at
# 7:28: at CP at 7:50 it is much nearer to the 8:00's time.
@pytest.mark.parametrize(("minutes", "trip"), [(20, OUT), (30, OUT), (31, "0800-outbound")])
def test_r3_the_trip_after_a_gap(minutes, trip):
    assert timedelta(minutes=30) == ON_LEG_WITHIN
    bus = Bus("7:27").stand(0, 6).drive(0, 1).stand(1)
    assert (bus.trips, bus.now) == ([("kdoj", OUT)], on("7:29:30"))
    bus.send(3, after=60 * minutes).stand(3).drive(3, 4).stand(4)
    assert bus.trips == [("kdoj", OUT), ("cp", trip)]


def _after_a_gap(bus, minutes, place):
    """The bus is heard again after that many minutes: at ``place`` and the stop after it. The last report."""
    bus.send(place, after=60 * minutes).stand(place).drive(place, place + 1).stand(place + 1)
    return bus.trips[-1]


# R3: a trip isn't kept past its last stop, or back to a stop before the one it was at: after a gap, the bus last seen at T02 on
# the 7:00 is at KTC going home, and the one last seen at KLG going home is at KLG going out.
def test_r3_a_trip_ends():
    bus = Bus("7:22:30").stand(5).drive(5, 6).stand(6).drive(6, 7).stand(7, 2)
    assert bus.trips == [("ktc", OUT), ("cluster_t02", OUT)]
    assert _after_a_gap(bus, 8, 9) == ("ktc", HOME)
    bus = Bus("7:50").stand(12).drive(12, 13).stand(13).stand(13.5, 2)
    assert bus.trips[-1] == ("klg", HOME)
    assert _after_a_gap(bus, 10, 1) == ("klg", "0800-outbound")


# R3: an empty bus stays empty until it is at the start of a trip: at 16:10 KLG is within half an hour of the 16:30's time. After a
# gap it may have passed one, so then the timetable says.
def test_r3_an_empty_bus():
    bus = Bus("16:08").stand(0, 6).drive(0, 1).stand(1).drive(1, 2).stand(2).drive(2, 3)
    assert (bus.reports, bus.watch.trip) == ([], Trip(None, 2))
    assert _after_a_gap(bus, 15, 3) == ("cp", "1630-outbound")
    bus = Bus("15:33").stand(0, 6).drive(0, 1).stand(1).drive(1, 2)
    assert (bus.reports, bus.watch.trip) == ([], Trip(None, 1))
    assert _after_a_gap(bus, 25, 9) == ("ktc", "1600-return")


# R3: put on another path in the middle of a trip, it isn't on that trip any more: E1 has no trips by Jalan Amal.
def test_r3_another_path():
    bus = Bus().stand(0, 6).drive(0, 1).stand(1)
    bus.state = replace(bus.state, path_variant="via_jalan_amal")
    bus.stand(1).drive(1, 2).stand(2).drive(2, 3).stand(3)
    assert (bus.trips, bus.watch.trip.leg) == ([("kdoj", OUT)], None)


# R3: when several stops are found at once, one that gets no report doesn't stop the ones after it: KLG and KDSE, where E5 doesn't
# call; T08, for an empty bus on its way to T02; and one that was told already.
def test_r3_no_report_for_one_of_several():
    bus = Bus("7:39", "via_n24_kdoj_only", "E5").stand(0, 6).stand(0.5, 2).send(1.5, after=60).send(2.5, after=60).stand(4)
    assert bus.trips == [("kdoj", "0740-outbound"), ("cp", "0740-outbound")]
    bus = Bus("15:55").stand(6).drive(6, 7).stand(7).send(7.2).send(9, after=60).send(9).drive(9, 10).stand(10)
    assert bus.trips == [("cluster_t02", "1600-return"), ("ktc", "1600-return")]
    bus = Bus().stand(0, 6).drive(0, 1).stand(1).drive(1, 2).stand(2).drive(2, 3)
    bus.send(1, after=120).stand(1).send(1.2).send(4, after=80).stand(4)
    assert bus.trips == [("kdoj", OUT), ("klg", OUT), ("kdse", OUT), ("cp", OUT)]


# R3: a bus that comes back to a stop and leaves it again is on the same trip, also when the timetable would say the next one: the
# 7:00 leaves at 7:28 and goes back to KLG until 7:58. Nothing is told twice.
def test_r3_it_came_back_on_the_same_trip():
    bus = Bus("7:27").stand(0, 6).drive(0, 1).stand(1).drive(1, 2, 4)
    bus.stand(1, 170).drive(1, 2).stand(2).drive(2, 3)
    assert bus.now > on("7:58")
    assert bus.trips == [("kdoj", OUT), ("klg", OUT), ("kdse", OUT)]


# R3: heard again at a stop it was reported to have left on this trip: that departure isn't told twice, nor an earlier one.
def test_r3_after_a_gap_nothing_is_told_twice():
    bus = Bus().stand(0, 6).drive(0, 1).stand(1).drive(1, 2).stand(2).drive(2, 3)
    assert bus.trips == [("kdoj", OUT), ("klg", OUT), ("kdse", OUT)]
    bus.send(1, after=120).stand(1).drive(1, 2).stand(2).drive(2, 3).stand(3).drive(3, 4)
    assert bus.trips == [("kdoj", OUT), ("klg", OUT), ("kdse", OUT), ("cp", OUT)]


# --- Was it full, and how many got on ---

# R2: full from 42 of 45: the capacity minus a margin of 3, for the bus's own capacity: 58 of 61.
@pytest.mark.parametrize(("capacity", "people", "full"), [(45, 41, False), (45, 42, True), (61, 57, False), (61, 58, True)])
def test_r2_full_means_capacity_minus_the_margin(capacity, people, full):
    assert FULL_MARGIN == 3
    bus = at_kdoj()
    bus.state = replace(bus.state, capacity=capacity)
    assert bus.door(people).drive(0, 1).full == [("kdoj", full)]


# R2, D1: which one decides: the counter's 42 or the driver's "full" is full; else the counter's number, else his other
# taps; and with neither, "don't know". A rider's tap never decides.
@pytest.mark.parametrize(("people", "level", "who", "full"), [
    (10, "full", "driver", True), (42, "empty", "driver", True), (10, "half", "driver", False), (10, None, None, False),
    (None, "full", "driver", True), (None, "half", "driver", False), (None, "empty", "driver", False),
    (None, None, None, None), (None, "full", "a rider", None)])
def test_r2_who_says_that_it_was_full(people, level, who, full):
    bus = at_kdoj(counter=people is not None)
    bus = bus.door(people) if people else bus
    bus = bus.tap(level, who) if level else bus
    bus.stand(0, 1).drive(0, 1)
    assert (bus.full, bus.state.left_full) == ([("kdoj", full)], full)


# R2, D1: of two taps at a stop the latest counts, by when it was made; and one made before the last departure was
# known is for the stop before.
def test_r2_the_latest_tap_at_the_stop():
    bus = Bus(counter=False).stand(0, 5).tap("half").tap("full", sent=on("6:59:30")).stand(0, 1).drive(0, 1, 3)
    assert bus.full == [("kdoj", False)]
    bus = leaving_klg(counter=False)
    said = bus.reports[0][0]
    bus.tap("full", sent=said - timedelta(seconds=1)).drive(1, 2)
    assert bus.full == [("kdoj", None), ("klg", None)]
    bus = leaving_klg(counter=False)
    bus.tap("full", sent=said + timedelta(seconds=1)).drive(1, 2)
    assert bus.full == [("kdoj", None), ("klg", True)]


# TC191, R2, R5: a full bus drives past KLG: still full, and nobody got on, with a counter or with the driver's tap. The
# question to the driver comes later. When somebody uses the doors it did not drive past: 5 of 42 got off.
def test_tc191_r2_as_full_as_at_the_stop_before():
    for bus in (at_kdoj().door(42), at_kdoj(counter=False).tap("full")):
        bus.drive(0, 2).stand(2)
        assert (bus.full[1], bus.boarded[1]) == (("klg", True), ("klg", 0))
    bus = at_kdoj().door(42).drive(0, 1).send(1).door(0, 5).drive(1, 2).stand(2)
    assert (bus.full, bus.boarded) == ([("kdoj", True), ("klg", False)], [("kdoj", 42), ("klg", 0)])


# R2: it drove past when the readings at the stop are less than 25 seconds apart, and none since the stop before were
# more than 15 seconds apart. Else, with no counter, nobody knows.
@pytest.mark.parametrize(("readings", "gap", "passed"), [
    ((10, 14), 15, True), ((10, 15), 15, False), ((10,), 16, False), ((10,), 15, True)])
def test_r2_saw_it_drive_past(readings, gap, passed):
    assert (timedelta(seconds=15), timedelta(seconds=25)) == (DRIVE_PAST_READINGS, DRIVE_PAST_WITHIN)
    bus = at_kdoj(counter=False).tap("full").drive(0, 1, 5).send(0.86, after=gap).send(1)
    for after in readings:
        bus.send(1, after=after)
    bus.drive(1, 2)
    assert bus.boarded[1] == ("klg", 0 if passed else None)
    assert bus.full[1] == ("klg", True if passed else None)


# R2: not known at the stop before, not known here either: driving past says only that nobody got on.
def test_r2_drove_past_after_dont_know():
    bus = at_kdoj(counter=False).drive(0, 2).stand(2)
    assert (bus.full, bus.boarded) == ([("kdoj", None), ("klg", None)], [("kdoj", None), ("klg", 0)])


# R2: a stop nobody saw, between readings close together, was driven past. With readings more than 15 seconds apart
# somebody may have got on there or at the stop before: neither number is known. How full it was, still is.
@pytest.mark.parametrize(("after", "boarded"), [(15, [20, 0]), (16, [None, None])])
def test_r2_a_stop_nobody_saw(after, boarded):
    bus = at_kdoj().door(20).send(0.4).send(0.4)
    bus.send(0.8, after=15).send(1.3, after=after).send(1.7, after=15).stand(2)
    assert bus.trips == [("kdoj", OUT), ("klg", OUT)]
    assert bus.boarded == [("kdoj", 20), ("klg", boarded[1])]
    assert bus.full == [("kdoj", False), ("klg", False)]
    bus = at_kdoj().door(20).send(0.2).send(0.25, after=15).send(1.3, after=after).send(1.9, after=15).stand(2)
    assert bus.boarded == list(zip(("kdoj", "klg"), boarded, strict=True))


# R2: which gaps between readings count for a stop: from the stop before it up to the one after its last reading. KDOJ, KLG and KDSE
# with one reading each, CP. A gap before KLG doesn't count for KDSE; the one after KLG counts for both.
def test_r2_a_gap_counts_for_its_own_stop():
    bus = at_kdoj(counter=False).send(0.4).send(0.7, after=16).send(1).drive(1, 3).stand(3)
    assert bus.boarded == [("kdoj", None), ("klg", None), ("kdse", 0)]
    bus = at_kdoj(counter=False).drive(0, 1).send(1).send(1.4, after=16).send(1.7).send(2).drive(2, 4).stand(4)
    assert bus.boarded == [("kdoj", None), ("klg", None), ("kdse", None), ("cp", 0)]
    bus = at_kdoj(counter=False).drive(0, 2).send(2).send(2.4, after=16).send(2.7).send(3).drive(3, 4).stand(4)
    assert bus.boarded == [("kdoj", None), ("klg", 0), ("kdse", None), ("cp", None)]


# R2: the same for a stop nobody saw: KLG, between KDOJ and KDSE. The gap before KDSE's first reading counts, the one after it and
# the one before KDOJ's last reading don't. With no gap it was driven past, as full as it left KDOJ.
@pytest.mark.parametrize(("before", "way", "after", "seen"), [
    (10, 15, 10, True), (10, 16, 10, False), (10, 15, 16, True), (16, 15, 10, True)])
def test_r2_a_gap_around_a_stop_nobody_saw(before, way, after, seen):
    bus = at_kdoj(counter=False).tap("full").send(0, after=before).send(0.2, after=15).send(0.25, after=15)
    bus.send(1.3, after=15).send(1.6, after=15).send(2, after=way).send(2, after=after)
    assert bus.trips == [("kdoj", OUT), ("klg", OUT)]
    assert bus.boarded[1] == ("klg", 0 if seen else None)
    assert bus.full[1] == ("klg", True if seen else None)


# R2: at KDOJ the whole stay counts, also what was heard before a GPS gap there.
def test_r2_who_got_on_before_a_gap_at_kdoj():
    bus = Bus("6:55").stand(0, 2).door(20).stand(0, 2).send(0, after=100).stand(0, 6).door(5).drive(0, 1)
    assert bus.boarded == [("kdoj", 25)]


# R2: so does his tap from before the gap.
def test_r2_his_tap_before_a_gap_at_kdoj():
    bus = Bus("6:55", counter=False).stand(0, 3).look(after=5).tap("full").stand(0, 2).send(0, after=100).stand(0, 6).drive(0, 1)
    assert bus.full == [("kdoj", True)]


# R2: a counter that hasn't been heard from for more than 90 seconds when the bus is found to have left isn't used, for
# the load either, until it speaks again. The bus is at KDOJ until 7:00, and found out at 7:00:40.
@pytest.mark.parametrize(("last", "full", "boarded"), [("6:59:10", False, 20), ("6:59:09", None, None)])
def test_r2_a_counter_that_may_have_died(last, full, boarded):
    bus = Bus("6:58:40").stand(0, 2).door(0).stand(0, 1).door(20, sent=on(last)).stand(0, 5).drive(0, 1)
    assert (bus.full, bus.boarded) == ([("kdoj", full)], [("kdoj", boarded)])
    assert bus.state.load == boarded
    [(heard, _)] = bus.reports
    assert heard == on("7:00:40")
    assert bus.stand(1).door(1).state.load == 21


# R2: what is heard at the doors counts for the stop it was heard at: KDOJ until the bus is known to be on its way.
def test_r2_people_by_stop():
    bus = at_kdoj().door(12).stand(0, 2).door(8).drive(0, 1).stand(1).door(5, 1).drive(1, 2).stand(2).door(3)
    bus.drive(2, 3)
    assert bus.boarded == [("kdoj", 20), ("klg", 5), ("kdse", 3)]


# R2: with readings a minute apart the doors may close at a stop before the first reading there: up to halfway in time they
# are the stop before's. KDOJ 7:00, KLG 7:01.
@pytest.mark.parametrize(("seconds", "boarded"), [(30, [("kdoj", 9), ("klg", 4)]), (31, [("kdoj", 0), ("klg", 13)])])
def test_r2_the_doors_between_two_readings(seconds, boarded):
    bus = at_kdoj().look(after=seconds).door(9).send(1, after=60 - seconds).stand(1, 2).door(4).drive(1, 2)
    assert bus.boarded == boarded


# R2: the same when it was seen to leave: KLG 300 m from KDOJ and KDSE 50 m on. The doors closed at 7:00:07, after half of
# the 10 seconds to KLG.
def test_r2_the_doors_before_the_next_stop_seen():
    bus = at_kdoj(campus=_campus(klg=300, kdse=350)).look(after=7).door(9).send(1, after=3).send(2)
    assert bus.boarded == [("kdoj", 0)]


# D1: the driver's answer was about the stop before: with a new departure it is gone.
def test_d1_the_answer_goes_with_the_departure():
    bus = leaving_klg()
    bus.state = replace(bus.state, turned_people_away=TurnedAway.YES)
    assert bus.look().state.turned_people_away is TurnedAway.YES
    assert bus.drive(1, 2).state.turned_people_away is None


# R2: the record's own answer changes also when the bus is on no trip and nothing is reported.
def test_r2_left_full_on_an_empty_run():
    bus = Bus("10:20").stand(0, 6).tap("empty").drive(0, 1)
    assert (bus.reports, bus.state.left_full) == ([], False)


# --- Any drive ---

# R3: a random drive out and home: it stands for up to a minute or drives past, at 48 to 80 km/h, with up to 20 m of
# GPS error; it stands at KDOJ and at T08, and leaves T02 for home at 7:21. Every stop is left once, in order, on the right
# trip, at the last reading there, and is never reported before the bus moved off.
PLACES = 14
READINGS = st.lists(st.integers(1, 7), min_size=PLACES, max_size=PLACES)
ON_THE_WAY = st.lists(st.integers(2, 4), min_size=PLACES, max_size=PLACES)
NORTH = st.lists(st.integers(-20, 20), min_size=20, max_size=20)


@settings(max_examples=60, deadline=None)
@given(READINGS, ON_THE_WAY, NORTH)
def test_r3_property_every_departure_once_and_in_order(readings, on_the_way, north):
    bus, moved_off = Bus("6:59"), []
    for place in range(PLACES):
        for k in range(max(readings[place], 2 if place in (0, 7) else 1)):
            bus.send(place, north=north[(place + k) % 20])
        while place == 8 and bus.now < on("7:21"):
            bus.send(place, after=60)
        moved_off.append(bus.now)
        assert len(bus.reports) <= place
        for k in range(on_the_way[place]):
            bus.send(place + (k + 1) / (on_the_way[place] + 1), north=north[k])
    bus.stand(PLACES)
    path = CAMPUS.road("E", "via_n24").path
    assert bus.trips == [(stop, OUT if place < 7 else HOME) for place, stop in enumerate(path[:PLACES])]
    assert [facts.departed_at for _, facts in bus.reports] == moved_off
    assert all(heard > moved for (heard, _), moved in zip(bus.reports, moved_off, strict=True))


# R3: a run is what it says.
def test_r3_a_run_of_readings():
    bus = Bus().stand(0, 3)
    assert bus.watch.runs == (Run("kdoj", on("6:59:10"), on("6:59:30")),)
