"""Tests for where a bus is on its path, from GPS (agents/bus_tracking.py; Block 3 task 2; TC172
to TC177, the live half of TC134).

The stops here are made up and well apart (about 670 m), so a bus really is "between" two of them.
The real ones are in test_shipped_data.py.
"""

from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from agents.bus_agent import (
    POSITION_SOURCES,
    BusStatus,
    arrival_minutes,
    not_heard_from,
    starting_state,
)
from agents.bus_tracking import (
    GPS_SOURCES,
    Fix,
    Place,
    Tracking,
    heard,
    live_fix,
    next_place,
    receive,
    refresh,
)
from config.thresholds import PARKED_WITHIN, PLACE_KEPT_FOR, POSITION_LIVE_FOR, STOP_READINGS
from contracts.departure import CAMPUS_TIME
from route_map.campus import load_campus
from route_map.fleet import load_fleet
from route_map.stops import Stop, distance_m, stop_at
from small_network import small

# The small, frozen network in place of config/ (tests/small_network.py).
load_campus, load_fleet = small(load_campus), small(load_fleet)

T10 = datetime(2026, 12, 23, 10, 0, tzinfo=CAMPUS_TIME)
SECOND = timedelta(seconds=1)
EVERY = timedelta(seconds=10)
PAJ, TABLET = GPS_SOURCES

# Column (0.006 degrees, about 670 m, each) and row of every stop.
GRID = {"kdoj": (0, 0), "klg": (1, 0), "kdse": (2, 0), "cp": (3, 0), "n24": (4, 0), "jalan_amal_1": (4, 1),
        "ktc": (5, 0), "cluster_t02": (6, 0), "cluster_t08": (7, 0), "kolej_9_10": (5, 2)}
STOPS = {s: Stop(s, s, 1.54 + 0.006 * row, 103.612 + 0.006 * col, 80) for s, (col, row) in GRID.items()}
CAMPUS = replace(load_campus(), stops=STOPS)
FLEET = load_fleet()
WEEKDAY = ("via_n24", "via_jalan_amal", "via_n24_kdoj_only")


def between(a, b, share):
    """The point ``share`` of the way from stop ``a`` to stop ``b``."""
    a, b = STOPS[a], STOPS[b]
    return a.lat + (b.lat - a.lat) * share, a.lng + (b.lng - a.lng) * share


class Ride:
    """A bus sending positions, one every 10 seconds, and the record and memory they lead to."""

    def __init__(self, variant="via_n24", bus="E1", campus=CAMPUS):
        self.state = replace(starting_state(FLEET.bus(bus)), path_variant=variant)
        self.tracking, self.now, self.campus = Tracking(), T10, campus

    def send(self, where, source=PAJ, sent=None):
        """One position: a stop's ID or a (lat, lng). ``sent`` is the device's own time."""
        self.now += EVERY
        lat, lng = between(where, where, 0) if isinstance(where, str) else where
        fix = Fix(source, lat, lng, sent or self.now, self.now)
        self.state, self.tracking = receive(self.state, self.tracking, fix, self.campus)
        return self

    def at(self, *stops):
        """Long enough at each stop for it to count."""
        for stop in stops:
            for _ in range(STOP_READINGS):
                self.send(stop)
        return self

    def leave(self, a, b, share=0.5):
        """Long enough between two stops for the bus to have left."""
        for _ in range(STOP_READINGS):
            self.send(between(a, b, share))
        return self

    def wait(self, gap):
        """Nothing is heard for ``gap``; then the record is looked at again."""
        self.now += gap
        self.state, self.tracking = refresh(self.state, self.tracking, self.now, self.campus)
        return self

    def eta(self, target, direction=None):
        return arrival_minutes(self.state, self.campus, target, direction)

    @property
    def where(self):
        return self.state.position, self.state.path_index, self.state.direction


NOWHERE = (None, None, None)


# --- Which position ---

def fix(source, age, now=T10):
    return Fix(source, 1.54, 103.63, now - age, now)


# TC172, TC134, R3: PAJ while it is live, else the driver's device while that is, else nothing.
def test_tc172_tc134_the_best_live_source():
    paj, tablet = fix(PAJ, 120 * SECOND), fix(TABLET, 10 * SECOND)
    assert live_fix({PAJ: paj, TABLET: tablet}, T10) is tablet
    assert live_fix({PAJ: paj, TABLET: tablet}, T10 + 110 * SECOND) is None
    assert live_fix({TABLET: tablet, PAJ: fix(PAJ, 80 * SECOND)}, T10).source == PAJ
    assert live_fix({}, T10) is None


# TC172: a position is live up to and including the limit, and not a second longer.
@pytest.mark.parametrize("source", GPS_SOURCES)
def test_tc172_the_limit(source):
    positions = {source: fix(source, timedelta(0))}
    assert live_fix(positions, T10 + POSITION_LIVE_FOR) is positions[source]
    assert live_fix(positions, T10 + POSITION_LIVE_FOR + SECOND) is None


# TC172, TC134: the whole way through: the record names the source, and with neither live it has no
# position and no source, no arrival time, and is never a timetable estimate.
def test_tc172_tc134_the_record_follows_the_source():
    ride = Ride().at("kdoj")
    assert (ride.where, ride.state.position_source) == (("kdoj", 0, "outbound"), PAJ)
    ride.wait(POSITION_LIVE_FOR - 15 * SECOND).send("kdoj", TABLET)
    assert (ride.where, ride.state.position_source) == (("kdoj", 0, "outbound"), PAJ)
    ride.send("kdoj", TABLET)                                            # PAJ is now too old
    assert (ride.where, ride.state.position_source) == (("kdoj", 0, "outbound"), TABLET)
    assert ride.eta("klg") == 3
    ride.wait(POSITION_LIVE_FOR + SECOND)
    s = ride.state
    assert (ride.where, s.position_source, s.at_stop, s.next_stop, s.segment_left) == (NOWHERE, *[None] * 4)
    assert ride.eta("klg") is None


# R3: only the two GPS sources send a position; the timetable is not one (task 3).
def test_r3_a_position_message_is_never_from_the_timetable():
    assert GPS_SOURCES == POSITION_SOURCES[:2]
    with pytest.raises(ValueError) as caught:
        fix("timetable", timedelta(0))
    assert str(caught.value) == "source 'timetable' is not one of paj_gps, driver_device"


# TC172: a tablet 10 minutes fast dies. It is live for 90 seconds, not for 11 and a half minutes.
def test_tc172_a_fast_clock_does_not_keep_a_dead_tablet_alive():
    ride = Ride()
    for _ in range(STOP_READINGS):
        ride.send("kdoj", TABLET, sent=ride.now + EVERY + timedelta(minutes=10))
    assert ride.where == ("kdoj", 0, "outbound")
    assert ride.wait(POSITION_LIVE_FOR).state.position == "kdoj"
    assert ride.wait(SECOND).state.position is None


# TC172: a tracker that keeps sending one old position with its old time is not live, though it is
# heard from; the same with a clock that runs fast.
@pytest.mark.parametrize("ahead", [timedelta(0), timedelta(minutes=30)])
def test_tc172_a_frozen_tracker_is_not_live(ahead):
    ride = Ride().at("kdoj")
    stuck = ride.now + ahead
    first = ride.send("kdoj", sent=stuck).tracking.fixes[PAJ]
    for _ in range(POSITION_LIVE_FOR // EVERY + 3):
        ride.send("kdoj", sent=stuck + timedelta(0))         # equal, not the same object: a new message
    assert (ride.state.position, ride.state.last_heard_at) == (None, ride.now)
    assert ride.tracking.fixes[PAJ] is first


# TC172: a message that was delayed never replaces a newer one, but it does say the bus is there.
def test_tc172_out_of_order():
    ride = Ride().at("kdoj").at("klg")
    before = ride.tracking.fixes
    for _ in range(STOP_READINGS + 1):
        ride.send("kdoj", sent=ride.now - timedelta(minutes=1))
    assert (ride.tracking.fixes, ride.where) == (before, ("klg", 1, "outbound"))
    assert ride.state.last_heard_at == ride.now
    # So too by a fast clock's own times.
    ride = Ride()
    fast = timedelta(minutes=10)
    ride.send("klg", sent=T10 + fast + 2 * SECOND).send("kdoj", sent=T10 + fast + SECOND)
    assert ride.tracking.fixes[PAJ].lng == STOPS["klg"].lng


# TC172: a fast clock is put right. Its new times are behind its last wrong one, but once that
# one is no longer live they count again.
def test_tc172_a_fast_clock_is_put_right():
    ride = Ride().send("kdoj", sent=T10 + timedelta(hours=2))
    wrong = ride.tracking.fixes[PAJ]
    ride.send("klg")
    assert ride.tracking.fixes[PAJ] is wrong
    ride.wait(POSITION_LIVE_FOR - 2 * EVERY).send("klg")
    assert ride.tracking.fixes[PAJ] is wrong                             # exactly at the limit
    assert ride.at("klg").state.position == "klg"


# TC172: the same, to the second: a position from the moment the last one came in is not newer.
def test_tc172_a_position_as_old_as_the_last_one_is_not_newer():
    ride = Ride().send("kdoj", sent=T10 + timedelta(hours=2))
    wrong, came_in = ride.tracking.fixes[PAJ], ride.now
    ride.wait(POSITION_LIVE_FOR).send("klg", sent=came_in)
    assert ride.tracking.fixes[PAJ] is wrong
    assert ride.send("klg", sent=came_in + SECOND).tracking.fixes[PAJ] is not wrong


# TC172: a delayed message is not used even when the newer one is no longer live.
def test_tc172_out_of_order_after_a_gap():
    ride = Ride().at("kdoj")
    newest = ride.tracking.fixes[PAJ]
    ride.wait(POSITION_LIVE_FOR * 2).send("klg", sent=newest.timestamp - SECOND)
    assert ride.tracking.fixes[PAJ] is newest


# TC172: (0, 0) and places off campus are not used, but the bus was heard from.
@pytest.mark.parametrize("where", [(0, 0), (1.4927, 103.7414), (103.63, 1.55)])
def test_tc172_bad_coordinates_are_not_used(where):
    ride = Ride().at("kdoj")
    newest = ride.tracking.fixes[PAJ]
    ride.send(where)
    assert (ride.tracking.fixes[PAJ], ride.where) == (newest, ("kdoj", 0, "outbound"))
    assert ride.state.last_heard_at == ride.now
    # A bad PAJ position does not stand in the way of a good one from the tablet.
    ride.wait(POSITION_LIVE_FOR - 2 * EVERY).send("kdoj", TABLET).send(where)
    assert (ride.where, ride.state.position_source) == (("kdoj", 0, "outbound"), TABLET)


# TC172: a time with no zone is campus time, and the two kinds can be mixed.
def test_tc172_time_zones():
    naive, utc = T10.replace(tzinfo=None), T10.astimezone(UTC)
    for sent, received, now in [(naive, utc, T10), (utc, naive, naive), (T10, naive, utc)]:
        position = Fix(PAJ, 1.54, 103.63, sent, received)
        assert position.as_of == T10
        assert live_fix({PAJ: position}, now + POSITION_LIVE_FOR) is position
        assert live_fix({PAJ: position}, now + POSITION_LIVE_FOR + SECOND) is None
    ride = Ride()
    ride.now = naive
    ride.at("kdoj")
    ride.now = ride.now.replace(tzinfo=CAMPUS_TIME).astimezone(UTC)
    assert ride.at("klg").where == ("klg", 1, "outbound")


# TC172, R3: a source that isn't live never decides the position, whatever the two ages are.
@given(st.integers(0, 300), st.integers(0, 300), st.integers(0, 300))
def test_tc172_a_source_that_is_not_live_never_decides(paj_age, tablet_age, later):
    positions = {PAJ: fix(PAJ, paj_age * SECOND), TABLET: fix(TABLET, tablet_age * SECOND)}
    chosen = live_fix(positions, T10 + later * SECOND)
    live = [s for s, age in ((PAJ, paj_age), (TABLET, tablet_age)) if (age + later) * SECOND <= POSITION_LIVE_FOR]
    assert (chosen.source if chosen else None) == next(iter(live), None)


# TC172: while PAJ is live the tablet's positions are kept but not used, so they can't move the bus.
def test_tc172_the_second_best_source_does_not_move_the_bus():
    ride = Ride().at("kdoj")
    for _ in range(STOP_READINGS + 1):
        ride.send("klg", TABLET)
    assert (ride.where, ride.state.position_source) == (("kdoj", 0, "outbound"), PAJ)
    assert ride.tracking.place.in_a_row == STOP_READINGS
    # PAJ stops being live: the tablet's newest position is used, once, however often we look.
    ride.wait(POSITION_LIVE_FOR - (STOP_READINGS + 3) * EVERY).send("klg", TABLET)
    ride.wait(2 * EVERY)
    assert (ride.state.position_source, ride.tracking.place.in_a_row) == (TABLET, 1)
    assert ride.wait(SECOND).wait(SECOND).tracking.place.in_a_row == 1
    assert ride.send("klg", TABLET).where == ("klg", 1, "outbound")


# TC172, R3: PAJ goes quiet on the way home and the tablet takes over. The direction is not lost,
# however often the tablet sends and with nothing but its messages to go by (no tick in between).
@pytest.mark.parametrize("every", [10, 35, 45, 90])
def test_tc172_the_direction_survives_a_change_of_source(every):
    ride = Ride().at("cluster_t08", "cluster_t02", "ktc")
    quiet = ride.now
    while ride.state.position_source != TABLET:
        ride.now += every * SECOND - EVERY
        ride.send("ktc", TABLET)
        assert ride.where == ("ktc", 9, "return")
    assert POSITION_LIVE_FOR < ride.now - quiet <= POSITION_LIVE_FOR + every * SECOND


# TC172: a better source that lags does not take the bus back in time.
def test_tc172_an_older_position_from_the_better_source_is_not_a_reading():
    ride = Ride()
    for _ in range(STOP_READINGS):
        ride.send("klg", TABLET)
    place = ride.tracking.place
    ride.send("kdoj", PAJ, sent=ride.now - 30 * SECOND)
    assert ride.tracking.place == place


# --- Which stop, and which visit of it ---

# R3: a full weekday cycle, stop by stop, and round again. TC177: T08 is `return`, KDOJ `outbound`.
@pytest.mark.parametrize("variant", WEEKDAY)
def test_r3_tc177_a_full_cycle(variant):
    path = CAMPUS.road("E", variant).path
    ride = Ride(variant)
    for k, stop in enumerate(path + path[1:3]):
        assert ride.at(stop).where == (stop, k % 14, "outbound" if k % 14 < 7 else "return")
        assert ride.state.at_stop is True


# TC177, R3: the same at weekends: K9/10 is `return`, and the cycle ends at 12.
def test_tc177_a_full_weekend_cycle():
    path = CAMPUS.road("E", "weekend_k9_10_via_n24").path
    ride = Ride("weekend_k9_10_via_n24")
    for k, stop in enumerate(path + path[1:3]):
        assert ride.at(stop).where == (stop, k % 12, "outbound" if k % 12 < 6 else "return")


# TC177, R13: at KDOJ at the end of the cycle KLG is 3 minutes ahead again.
def test_tc177_klg_from_kdoj_at_the_end_of_the_cycle():
    ride = Ride().at("cluster_t08")
    assert (ride.where, ride.state.next_stop) == (("cluster_t08", 7, "return"), "cluster_t02")
    ride.at("cluster_t02", "ktc", "n24", "cp", "kdse", "klg")
    assert (ride.where, ride.eta("klg"), ride.eta("kdoj")) == (("klg", 13, "return"), 0, 3)
    ride.leave("klg", "kdoj")
    assert (ride.where, ride.eta("klg"), ride.eta("kdoj")) == (("klg", 13, "return"), None, 1.5)
    ride.at("kdoj")
    assert (ride.where, ride.eta("klg"), ride.state.next_stop) == (("kdoj", 0, "outbound"), 3, "klg")


# TC174, R3: fewer readings in a row than the setting never count, at a new stop or away from the old one.
def test_tc174_a_stop_needs_readings_in_a_row():
    middle = between("kdoj", "klg", 0.5)
    ride = Ride()
    for _ in range(STOP_READINGS - 1):
        ride.send("klg")
    assert ride.send(middle).state.position is None
    for _ in range(STOP_READINGS - 1):
        ride.send("klg")
    assert ride.state.position is None
    assert ride.send("klg").state.position == "klg"
    for _ in range(STOP_READINGS - 1):
        ride.send(middle)
    assert ride.state.at_stop is True
    ride.send("klg")
    for _ in range(STOP_READINGS - 1):
        ride.send(middle)
    assert ride.state.at_stop is True
    assert ride.send(middle).state.at_stop is False
    assert ride.state.position == "klg"
    assert ride.at("klg").state.at_stop is True


# TC174: how the counting starts, and that it counts readings, more than enough included.
def test_tc174_the_count():
    road = CAMPUS.road("E", "via_n24")
    assert Place() == Place(stop=None, index=None, at_stop=False, matched=None, in_a_row=0, away=0, odd_stop=None)
    place, counts = Place(), []
    for _ in range(4):
        place = next_place(place, road, "".join(["k", "dse"]))      # a new string every time
        counts.append((place.in_a_row, place.away))
    assert [n for n, _ in counts] == [1, 2, 3, 4]
    assert counts[-1][1] == 0
    back = next_place(next_place(place, road, None), road, "".join(["k", "dse"]))
    assert (back.in_a_row, back.away, back.at_stop) == (1, 0, True)
    more_than_enough = Place(matched="kdse", in_a_row=STOP_READINGS)
    assert next_place(more_than_enough, road, "kdse").stop == "kdse"
    long_away = Place("kdse", 2, at_stop=True, away=STOP_READINGS)
    assert next_place(long_away, road, None).at_stop is False


# TC174: at KDSE going to the Cluster, noise puts the bus at KLG: one reading, then enough to count,
# then many. It is still going to the Cluster.
@pytest.mark.parametrize("readings", [1, STOP_READINGS, STOP_READINGS * 3])
def test_tc174_noise_at_klg_does_not_turn_the_bus_round(readings):
    ride = Ride().at("kdoj", "klg", "kdse")
    for _ in range(readings):
        ride.send("klg")
    assert ride.where == ("kdse", 2, "outbound")
    assert ride.at("cp").where == ("cp", 3, "outbound")


# TC174: the odd stop is forgotten once a stop fits: a second one much later is again only odd.
@pytest.mark.parametrize("fits", ["kdse", "cp"])
def test_tc174_an_odd_stop_is_forgotten(fits):
    ride = Ride().at("kdoj", "klg", "kdse", "klg", fits)
    index = ride.state.path_index
    assert ride.at("kdoj").where == (fits, index, "outbound")


# TC174: T08 can only be one place on the path, but on its own it still does not take a bus back.
def test_tc174_one_stop_never_takes_the_bus_back():
    ride = Ride().at("cluster_t08", "cluster_t02", "ktc")
    assert ride.at("cluster_t08", "cluster_t08").where == ("ktc", 9, "return")


# R3: GPS misses T08. The bus stays at T02 until it has passed two stops on its way home.
def test_r3_t08_is_missed():
    ride = Ride().at("kdoj", "klg", "kdse", "cp", "n24", "ktc", "cluster_t02")
    ride.at("cluster_t02", "ktc")
    assert (ride.where, ride.state.at_stop) == (("cluster_t02", 6, "outbound"), False)
    assert ride.at("n24").where == ("n24", 10, "return")
    assert ride.at("cp").where == ("cp", 11, "return")


# R3: GPS misses KDOJ at the end of the cycle. The bus is found again on its next way out, not at
# the end of it.
def test_r3_kdoj_is_missed():
    ride = Ride().at("cluster_t08", "cluster_t02", "ktc", "n24", "cp", "kdse", "klg")
    ride.at("klg", "kdse")
    assert ride.where == ("klg", 13, "return")
    assert ride.at("cp").where == ("cp", 3, "outbound")


# R3, tracker 3.20: stops skipped in a GPS gap are never a position: only a stop the bus was seen at is.
def test_r3_skipped_stops_are_never_a_position():
    ride = Ride().at("kdoj")
    seen = []
    for stop in ("cp", "ktc"):
        for _ in range(STOP_READINGS):
            seen.append((ride.send(stop).state.position, ride.state.path_index))
    assert set(seen) == {("kdoj", 0), ("cp", 3), ("ktc", 5)}


# TC175, R13: first heard at KTC: the stop is known, the direction is not, and there are no
# arrival times; the next stop settles it, whichever way the bus is going.
@pytest.mark.parametrize(("then", "where"), [
    ("n24", ("n24", 10, "return")), ("cluster_t02", ("cluster_t02", 6, "outbound")),
])
def test_tc175_first_heard_at_ktc(then, where):
    ride = Ride().at("ktc", "ktc")
    s = ride.state
    assert (ride.where, s.at_stop, s.next_stop) == (("ktc", None, None), True, None)
    assert [ride.eta(stop) for stop in STOPS] == [None] * len(STOPS)
    ride.leave("ktc", then)
    assert (ride.where, ride.state.at_stop, ride.state.segment_left) == (("ktc", None, None), False, None)
    assert ride.at(then).where == where


# TC175, TC177: first heard at a stop passed once a cycle: that settles it at once.
@pytest.mark.parametrize("stop", ["kdoj", "cluster_t08"])
def test_tc175_first_heard_at_a_stop_passed_once(stop):
    assert Ride().at(stop).state.path_index == {"kdoj": 0, "cluster_t08": 7}[stop]


# R3: a gap of up to the limit costs nothing: the next position carries on from the old place.
def test_r3_a_short_gap():
    ride = Ride().at("kdoj", "klg", "kdse")
    ride.wait(PLACE_KEPT_FOR - EVERY)
    assert ride.send("kdse").where == ("kdse", 2, "outbound")


# R3: with no live position the record gives no place. If a position from inside the limit then
# comes in late, the old place is back with it, up to and including the limit.
@pytest.mark.parametrize(("sent_after", "where"), [
    (PLACE_KEPT_FOR, ("kdse", 2, "outbound")), (PLACE_KEPT_FOR + SECOND, NOWHERE)])
def test_r3_a_late_position_brings_the_place_back(sent_after, where):
    ride = Ride().at("kdoj", "klg", "kdse")
    last = ride.now
    ride.wait(POSITION_LIVE_FOR + SECOND)
    assert ride.where == NOWHERE
    assert ride.send("kdse", sent=last + sent_after).where == where


# R3, TC175: after a longer gap the bus is as good as just heard from.
def test_r3_a_long_gap():
    ride = Ride().at("kdoj", "klg", "kdse")
    ride.wait(PLACE_KEPT_FOR - EVERY + SECOND).send("kdse")
    assert ride.where == NOWHERE
    ride.at("kdse")
    assert ride.where == ("kdse", None, None)


# R3: a bus put on another path starts again: a place on the old one means nothing on it.
def test_r3_another_path():
    ride = Ride().at("kdoj", "klg", "kdse")
    ride.state = replace(ride.state, path_variant="weekend_k9_10_via_n24")
    assert ride.wait(SECOND).where == NOWHERE
    assert ride.at("cp", "kdse").where == ("kdse", 10, "return")


# R3: only stops on the bus's own path count: an E1 at Jalan Amal is at no stop.
def test_r3_a_stop_off_the_path_does_not_count():
    assert Ride("via_n24").at("cp", "jalan_amal_1").where == ("cp", None, None)
    assert Ride("via_jalan_amal").at("cp", "jalan_amal_1").where == ("jalan_amal_1", 4, "outbound")


# S2, R3: position is the last stop passed on the road, next_stop the next one it calls at.
def test_s2_an_e5_drives_past_klg():
    ride = Ride("via_n24_kdoj_only", "E5").at("kdoj")
    assert (ride.state.next_stop, ride.eta("klg")) == ("cp", None)
    ride.at("klg")
    assert (ride.state.position, ride.state.next_stop, ride.eta("cp")) == ("klg", "cp", 9)


# R3: a spare on standby has no path: it is at the nearest stop within its radius, or nowhere.
def test_r3_a_spare_on_standby():
    ride = Ride(None, "S1").send("kdoj")
    s = ride.state
    assert (ride.where, s.position_source, s.at_stop) == (("kdoj", None, None), PAJ, True)
    assert (s.next_stop, s.segment_left, ride.eta("klg")) == (None, None, None)
    ride.send(between("kdoj", "klg", 0.5))
    assert (ride.where, ride.state.position_source) == (NOWHERE, None)
    assert ride.state.last_heard_at == ride.now


# R3: a spare sent on an extra trip is tracked on that trip's path.
def test_r3_a_spare_on_an_extra_trip():
    ride = Ride(None, "S1").at("kdoj")
    ride.state = replace(ride.state, corridor_id="E", path_variant="via_n24", current_job_id="job-1")
    assert ride.at("kdoj", "klg").where == ("klg", 1, "outbound")


# R3: heard from but never near a stop: no position; last_heard_at is set.
def test_r3_never_near_a_stop():
    ride = Ride().leave("cp", "n24").leave("cp", "n24")
    assert (ride.where, ride.state.position_source, ride.state.last_heard_at) == (NOWHERE, None, ride.now)


# R3: before anything is heard there is nothing.
def test_r3_nothing_heard_yet():
    start = starting_state(FLEET.bus("E1"))
    state, tracking = refresh(start, Tracking(), T10, CAMPUS)
    assert (state, tracking.place, tracking.heard_at) == (start, Place(), {})


# --- Arrival times on the road ---

# TC173, R13: halfway from KDSE to CP, CP is 3 minutes away and KDSE is not "0 min away".
def test_tc173_halfway_from_kdse_to_cp():
    ride = Ride().at("kdoj", "klg", "kdse")
    assert (ride.eta("kdse"), ride.eta("cp")) == (0, 6)
    ride.leave("kdse", "cp", 0.5)
    assert ride.state.segment_left == pytest.approx(0.5)
    assert ride.eta("cp") == pytest.approx(3)
    assert ride.eta("kdse") == pytest.approx(3 + 34)
    ride.leave("kdse", "cp", 0.75)
    assert ride.eta("cp") == pytest.approx(1.5)


# TC173, R13: between two stops the arrival time never goes up as the bus gets closer in a straight
# line, and stays between 0 and the whole segment.
@settings(max_examples=30)
@given(st.lists(st.floats(0.15, 0.85), min_size=2, max_size=8).map(sorted), st.integers(0, 13))
def test_tc173_the_arrival_time_only_goes_down(shares, index):
    path = CAMPUS.road("E", "via_n24").path
    here, target = path[index], path[index + 1]
    ride = Ride()
    ride.tracking = Tracking(path=("E", "via_n24"), place=Place(here, index, at_stop=False, away=9))
    etas = [ride.send(between(here, target, share)).eta(target) for share in shares]
    assert all(later <= before + 1e-9 for before, later in pairwise(etas))
    minutes = CAMPUS.road("E", "via_n24").minutes(index)
    assert etas == pytest.approx([(1 - share) * minutes for share in shares], abs=0.01)


# --- Heard from ---

# TC176, D3: a tablet goes quiet during a break: still on a break, and not heard from.
def test_tc176_a_quiet_tablet_during_a_break():
    ride = Ride().at("kdoj")
    ride.state = replace(ride.state, status=BusStatus.ON_BREAK, on_break_since=ride.now)
    began = ride.now
    assert not not_heard_from(ride.state.last_heard_at, ride.now)
    ride.wait(timedelta(minutes=20))
    assert (ride.state.status, ride.state.on_break_since) == (BusStatus.ON_BREAK, began)
    assert (ride.state.last_heard_at, ride.state.position) == (began, None)
    assert not_heard_from(ride.state.last_heard_at, ride.now)


# TC176, R3: heard from is kept per source: PAJ says where the bus is while the driver can't be reached.
def test_tc176_heard_from_per_source():
    ride = Ride().send("kdoj", TABLET)
    tablet_died = ride.now
    ride.wait(POSITION_LIVE_FOR).at("kdoj")
    assert ride.tracking.heard_at == {TABLET: tablet_died, PAJ: ride.now}
    assert ride.state.last_heard_at == ride.now
    assert not_heard_from(ride.tracking.heard_at[TABLET], ride.now)
    assert not not_heard_from(ride.tracking.heard_at[PAJ], ride.now)


# TC176: a driver's tap counts as hearing from the bus, and the time never goes backwards.
def test_tc176_anything_counts_as_heard():
    tapped = heard(Tracking(), TABLET, T10.replace(tzinfo=None))
    assert heard(tapped, TABLET, T10 - SECOND).heard_at == {TABLET: T10}
    assert heard(tapped, TABLET, T10 + SECOND).heard_at == {TABLET: T10 + SECOND}
    state, _ = refresh(starting_state(FLEET.bus("E1")), tapped, T10, CAMPUS)
    assert (state.last_heard_at, state.position) == (T10, None)


# R2, R3: every position that is used is kept once for the departures, with the place after it and whether ORBIT started
# again with it: at first, and after a gap longer than 90 seconds.
def test_r3_the_readings_are_kept():
    ride = Ride().send("kdoj").send("kdoj")
    ride.wait(EVERY).wait(EVERY)
    first, second = ride.tracking.readings
    assert (first.at, first.lat, first.lng, first.again) == (T10 + EVERY, STOPS["kdoj"].lat, STOPS["kdoj"].lng, True)
    assert (second.again, second.place) == (False, ride.tracking.place)
    ride.now = second.at + PLACE_KEPT_FOR - EVERY
    assert ride.send("klg").tracking.readings[-1].again is False
    ride.now += PLACE_KEPT_FOR - EVERY + SECOND
    assert ride.send("klg").tracking.readings[-1].again is True


# R2, R3: on another path, or none, what was read on the old one says nothing.
def test_r3_the_readings_belong_to_the_path():
    ride = Ride().at("klg", "kdoj")
    assert (len(ride.tracking.readings), ride.tracking.away_at) == (4, T10 + 2 * EVERY)
    ride.state = replace(ride.state, path_variant="via_jalan_amal")
    ride.wait(SECOND)
    assert (ride.tracking.readings, ride.tracking.away_at) == ((), None)
    ride.state = replace(ride.state, path_variant=None)
    assert ride.send("klg").tracking.readings == ()
    assert ride.tracking.read_at == ride.now


# R2: ORBIT saw the bus away from KDOJ, more than twice its radius from the pin, since it last started again: only then
# does it see it arrive there.
def test_r2_seen_away_from_the_start():
    lat, lng = STOPS["kdoj"].lat, STOPS["kdoj"].lng
    assert Tracking().is_away is False
    ride = Ride().send((lat + 159 / 111_195, lng))
    assert (ride.tracking.is_away, ride.tracking.away_at) == (False, None)
    ride.send((lat + 161 / 111_195, lng))
    assert (ride.tracking.is_away, ride.tracking.away_at) == (True, ride.now)
    ride.send("kdoj")
    assert (ride.tracking.is_away, ride.tracking.away_at) == (False, ride.now - EVERY)
    ride.now += PLACE_KEPT_FOR - EVERY + SECOND
    ride.send("kdoj")
    assert (ride.tracking.is_away, ride.tracking.away_at) == (False, None)


# R2: exactly twice its radius from the pin is still at KDOJ.
def test_r2_exactly_as_far_as_a_bus_parks():
    start = CAMPUS.stops["kdoj"]
    place = (start.lat + 0.001, start.lng)
    radius = distance_m(*place, start.lat, start.lng) / PARKED_WITHIN
    for smaller, is_away in ((0, False), (0.01, True)):
        stops = CAMPUS.stops | {"kdoj": replace(start, geofence_radius_m=radius - smaller)}
        state = replace(starting_state(FLEET.bus("E1")), path_variant="via_n24")
        _, tracking = receive(state, Tracking(), Fix(PAJ, *place, T10, T10), replace(CAMPUS, stops=stops))
        assert tracking.is_away is is_away


# R3: none of the shapes change in place.
def test_r3_frozen():
    for thing, name in ((Tracking(), "read_at"), (Place(), "stop"), (fix(PAJ, SECOND), "lat")):
        with pytest.raises(FrozenInstanceError):
            setattr(thing, name, None)


# --- A whole drive ---

# R3, TC174: a full drive on every weekday path with noise of up to about 45 m each way: once the
# direction is known the place is never wrong by more than one stop, wherever the drive starts.
@settings(max_examples=25, deadline=None)
@given(st.sampled_from(WEEKDAY), st.integers(0, 13), st.randoms(use_true_random=False))
def test_r3_tc174_a_noisy_drive(variant, start, random):
    road = CAMPUS.road("E", variant)
    place, known = Place(), False
    for k in range(start, start + 20):
        here, there = road.path[k % 14], road.path[k % 14 + 1]
        for share in [0] * STOP_READINGS + [0.1, 0.25, 0.4, 0.6, 0.75, 0.9]:
            lat, lng = between(here, there, share)
            noisy = (lat + random.uniform(-0.0004, 0.0004), lng + random.uniform(-0.0004, 0.0004))
            place = next_place(place, road, stop_at([STOPS[s] for s in road.path], *noisy))
            known = known or place.index is not None
            if place.index is not None:
                assert (place.index - k) % 14 in (0, 1, 13)
    assert known
