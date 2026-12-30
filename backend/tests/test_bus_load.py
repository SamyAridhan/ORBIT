"""Tests for how full a bus is (agents/bus_load.py; Block 3 task 4): the best source (TC130), a broken door
counter (TC163), the running sum and the taps (R2, D1, S8, S9). E1's Monday on the real road is in
test_shipped_data.py.

The small network via N24: KDOJ, KLG, KDSE, CP, N24, KTC, T02, T08, and back. E1 holds 45. A bus here is at a stop
from the moment ``at`` names; its position is live for 90 seconds after that.
"""

from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta
from itertools import permutations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from agents.bus_agent import COUNTER_FAULTS, LOAD_SOURCES, not_heard_from, starting_state
from agents.bus_load import (
    DoorCount,
    Stay,
    Tap,
    at_stop,
    receive_count,
    receive_driver_tap,
    receive_rider_tap,
    refresh_load,
    starting_loads,
)
from agents.bus_timetable import refresh_with_timetable
from agents.bus_tracking import Fix, Tracking, receive, refresh
from config.thresholds import (
    COUNTER_LOWEST_SUM,
    COUNTER_MOST_CAPACITIES,
    COUNTER_SILENT_FOR,
    TAP_KEPT_FOR,
    TAP_SHARES,
)
from contracts.departure import CAMPUS_TIME
from route_map.campus import load_campus
from route_map.fleet import load_fleet
from route_map.timetable import load_timetable
from small_network import small

# The small, frozen network in place of config/ (tests/small_network.py).
load_campus, load_fleet, load_timetable = small(load_campus), small(load_fleet), small(load_timetable)
CAMPUS, FLEET, TIMETABLE = load_campus(), load_fleet(), load_timetable()
SECOND = timedelta(seconds=1)
COUNTER, DRIVER, RIDERS = LOAD_SOURCES
NOTHING = (None, None)


def on(clock):
    """A time on Monday 21 Dec 2026, on the campus clock: "7:30" or "7:30:15"."""
    hours, minutes, seconds = (*map(int, clock.split(":")), 0)[:3]
    return datetime(2026, 12, 21, hours, minutes, seconds, tzinfo=CAMPUS_TIME)


class Ride:
    """A bus, what is heard about it, and the record and memories that leads to."""

    def __init__(self, bus="E1", path="via_n24", counter=True):
        bus = replace(FLEET.bus(bus), has_door_counter=counter)
        self.state = replace(starting_state(bus), path_variant=path)
        self.tracking, self.loads = Tracking(), starting_loads(bus)

    def look(self, clock):
        """A tick."""
        self.state, self.tracking = refresh(self.state, self.tracking, on(clock), CAMPUS)
        self.state, self.loads = refresh_load(self.state, self.tracking, self.loads, on(clock))
        return self

    def read(self, stop, now, north=0):
        """One reading, ``north`` metres north of a stop."""
        fix = Fix("paj_gps", CAMPUS.stops[stop].lat + north / 111_195, CAMPUS.stops[stop].lng, now, now)
        self.state, self.tracking = receive(self.state, self.tracking, fix, CAMPUS)
        self.state, self.loads = refresh_load(self.state, self.tracking, self.loads, now)

    def at(self, stop, clock):
        """Two readings at a stop, the second one at ``clock``."""
        for now in (on(clock) - 10 * SECOND, on(clock)):
            self.read(stop, now)
        return self

    def arrives(self, clock):
        """ORBIT sees the bus come to KDOJ: a reading 500 m from it, and two there, the second one at ``clock``."""
        self.read("kdoj", on(clock) - 20 * SECOND, north=500)
        return self.at("kdoj", clock)

    def count(self, boarded, alighted, clock, sent=None):
        message = DoorCount(boarded, alighted, on(sent or clock), on(clock))
        self.state, self.tracking, self.loads = receive_count(
            self.state, self.tracking, self.loads, message, TIMETABLE, CAMPUS)
        return self

    def driver(self, level, clock, sent=None):
        tap = Tap(level, on(sent or clock), on(clock))
        self.state, self.tracking, self.loads = receive_driver_tap(self.state, self.tracking, self.loads, tap, CAMPUS)
        return self

    def rider(self, token, level, clock, sent=None):
        tap = Tap(level, on(sent or clock), on(clock))
        self.state, self.tracking, self.loads = receive_rider_tap(
            self.state, self.tracking, self.loads, token, tap, CAMPUS)
        return self

    @property
    def load(self):
        return self.state.load, self.state.load_source

    @property
    def fault(self):
        since = self.state.counter_fault_since
        return self.state.counter_fault, since and f"{since:%H:%M:%S}"


def leaving_kdoj(boarded=20):
    """E1 at KDOJ since 6:55, with that many people on at 6:59."""
    return Ride().at("kdoj", "6:55").count(0, 0, "6:56").at("kdoj", "6:59").count(boarded, 0, "6:59")


# --- The best source ---

# TC130, R2: a bus with a counter, one without, one with only riders' taps: the best source that has a number is
# used and named, also when a worse one is newer. With none it is "don't know", never 0.
def test_tc130_the_best_source_is_used_and_named():
    everyone = [ride.driver("half", "7:00").rider("a", "full", "7:01")
                for ride in (leaving_kdoj(), Ride(counter=False).at("kdoj", "6:59"))]
    assert [ride.load for ride in everyone] == [(20, COUNTER), (22, DRIVER)]
    assert Ride(counter=False).rider("a", "full", "7:01").load == (45, RIDERS)
    assert Ride(counter=False).look("7:00").load == Ride().look("7:00").load == NOTHING


# TC130, R2: the source goes down the list as each one stops having a number: the counter dies at 6:59, the driver's
# tap runs out, then the rider's.
def test_tc130_the_next_best_source_takes_over():
    ride = leaving_kdoj().at("klg", "7:01").driver("full", "7:01:10").rider("a", "half", "7:01:30")
    assert ride.load == (20, COUNTER)
    assert [ride.look(clock).load for clock in ("7:02", "7:11:10", "7:11:11", "7:11:31")] == [
        (45, DRIVER), (45, DRIVER), (22, RIDERS), NOTHING]


# TC130, D1: the three levels in people, rounded down, from the bus's own capacity. An empty bus is 0, a real number.
def test_tc130_d1_the_levels_in_people():
    assert TAP_SHARES == {"empty": 0, "half": 0.5, "full": 1}
    assert [Ride(counter=False).driver(level, "7:00").load for level in TAP_SHARES] == [
        (0, DRIVER), (22, DRIVER), (45, DRIVER)]
    big = Ride(counter=False)
    big.state = replace(big.state, capacity=61)
    assert big.driver("half", "7:00").load == (30, DRIVER)
    with pytest.raises(ValueError) as caught:
        Tap("has room", on("7:00"), on("7:00"))
    assert str(caught.value) == "level 'has room' is not one of empty, half, full"


# --- The door counter's sum ---

# R2: people on minus people off. A little below 0 shows as 0 and is remembered as it is; above capacity is kept.
def test_r2_a_running_sum():
    ride = leaving_kdoj().at("klg", "7:01").count(8, 0, "7:01:30")
    assert ride.load == (28, COUNTER)
    assert ride.at("kdse", "7:03").count(30, 2, "7:03:30").load == (56, COUNTER)
    assert ride.at("cp", "7:05").count(0, 59, "7:05:30").load == (0, COUNTER)
    assert ride.count(10, 0, "7:05:40").load == (7, COUNTER)


# R2: the sum starts again with the first message after the bus is back at KDOJ, and not before that message. Going
# through T08, where the direction turns, and T02 it doesn't. At KDOJ only boardings count.
def test_r2_the_sum_starts_again_at_kdoj_only():
    ride = leaving_kdoj(30).at("cluster_t08", "7:01").count(0, 0, "7:01").at("cluster_t02", "7:02").count(5, 10, "7:02")
    assert ride.load == (25, COUNTER)
    assert ride.arrives("7:04").load == (25, COUNTER)
    assert ride.count(3, 27, "7:04:30").load == (3, COUNTER)
    assert ride.count(4, 1, "7:04:50").load == (7, COUNTER)
    assert ride.at("klg", "7:06").count(0, 1, "7:06:30").load == (6, COUNTER)


# R2: no known start, no number: first heard at KLG, the sum means nothing until the bus is at KDOJ. So the driver's
# tap is used until then.
def test_r2_no_known_start():
    ride = Ride().at("klg", "7:01").count(8, 0, "7:01:30")
    assert ride.load == NOTHING
    assert ride.driver("full", "7:01:40").load == (45, DRIVER)
    assert ride.arrives("7:03").load == (45, DRIVER)
    assert ride.count(2, 0, "7:03:10").load == (2, COUNTER)


# R2: GPS drops and comes back while the bus stands at KDOJ: the people who got on already are not lost. The same with
# a reading that isn't at any stop in between.
def test_r2_gps_drops_at_kdoj():
    ride = Ride().at("klg", "7:50").arrives("7:53").count(0, 27, "7:53:30").count(6, 0, "7:54").count(0, 0, "7:55")
    assert ride.look("7:57").state.position is None
    assert ride.load == (6, COUNTER)
    assert ride.at("kdoj", "7:58").load == (6, COUNTER)
    assert ride.count(12, 0, "7:59").load == (18, COUNTER)


# R2: the same message twice counts once, also when the copy comes in later. Signs of life are not kept.
def test_r2_one_message_counts_once():
    ride = leaving_kdoj().count(20, 0, "6:59").count(20, 0, "7:00", sent="6:59").count(0, 0, "7:00:10")
    assert (ride.load, len(ride.loads.counter.counts)) == ((20, COUNTER), 1)


# R2: a message from before the sum's start doesn't count, whenever it comes in; one from the bus's stay at KDOJ does,
# although it comes in after the bus has left; at KDOJ is decided by the message's time as well.
def test_r2_late_messages():
    ride = Ride().at("klg", "7:50").count(0, 5, "7:50:30").arrives("7:53").count(0, 27, "7:53:30")
    assert ride.count(9, 0, "7:54", sent="7:51").load == (0, COUNTER)
    ride.at("kdoj", "7:59").count(0, 0, "7:59:30").at("klg", "8:01").count(8, 0, "8:01:20")
    assert ride.count(12, 4, "8:01:30", sent="7:59").load == (20, COUNTER)


# R2: a message from before the bus reached KDOJ starts no sum, although it comes in while the bus stands there.
def test_r2_a_late_message_starts_no_sum():
    ride = Ride().at("klg", "7:50").at("kdoj", "7:53").count(9, 0, "7:53:20", sent="7:51")
    assert ride.load == NOTHING


# R2: the doors close in the very second the bus is first known to be at KDOJ: who got off then is not taken from the
# new sum.
def test_r2_a_message_from_the_second_of_arrival():
    ride = leaving_kdoj(27).at("cluster_t08", "7:01").count(0, 0, "7:02").count(0, 27, "7:03").arrives("7:03")
    assert ride.loads.stay.since == on("7:03")
    assert (ride.count(12, 0, "7:03:30").load, ride.fault) == ((12, COUNTER), NOTHING)


# R2: within a cycle the order doesn't matter: every order in which five messages can come in gives the same load, the
# one that starts the sum included, and no fault is left.
def test_r2_the_order_within_a_cycle():
    messages = [((20, 3), "7:00"), ((8, 0), "7:00:30"), ((9, 1), "7:01"), ((0, 18), "7:01:30"), ((0, 14), "7:02")]
    for order in permutations(messages):
        ride = Ride().arrives("7:00").at("klg", "7:00:20").at("kdse", "7:00:50").at("cp", "7:01:20").at("n24", "7:01:50")
        for k, (people, sent) in enumerate(order):
            ride.count(*people, f"7:02:{10 + k}", sent=sent)
        assert (ride.load, ride.fault) == ((4, COUNTER), NOTHING)


# R2: a counter that is quiet at KDOJ and speaks again on the road doesn't start a sum there: people got on uncounted.
def test_r2_a_sum_never_starts_on_the_road():
    ride = Ride().at("kdoj", "7:00").at("klg", "7:01").count(8, 0, "7:01:30")
    assert ride.load == NOTHING


# R2: a spare on standby has nobody on board, wherever it waits, GPS or not, and the sum goes on from there on its
# trip. A scheduled bus with no path hasn't been given one yet: it may be full.
def test_r2_a_spare_on_standby_is_a_start():
    spare = Ride("S1", path=None).look("7:00").count(0, 0, "7:01")
    assert spare.load == (0, COUNTER)
    spare.state = replace(spare.state, corridor_id="E", path_variant="via_n24")
    assert spare.at("kdse", "7:02").count(30, 0, "7:02:30").load == (30, COUNTER)
    assert spare.at("kdoj", "7:04").count(4, 30, "7:04:30").load == (4, COUNTER)
    assert Ride(path=None).at("kdoj", "7:00").count(20, 0, "7:01").load == NOTHING


# R2: the timetable's estimate is not a place: with no GPS no sum starts at KDOJ, and a quiet counter isn't silent.
def test_r2_an_estimate_is_not_a_place():
    ride = Ride()
    for clock in ("6:59", "7:00", "7:03", "7:06", "7:12", "7:26", "7:53"):
        ride.state, ride.tracking = refresh_with_timetable(ride.state, ride.tracking, TIMETABLE, on(clock), CAMPUS)
        ride.state, ride.loads = refresh_load(ride.state, ride.tracking, ride.loads, on(clock))
    assert (ride.state.position, ride.state.position_source) == ("kdoj", "timetable")
    assert (ride.loads.stay, ride.loads.stop, ride.loads.direction, ride.fault) == (None, None, None, NOTHING)


# R2: the sum starts at 0 with a message up to 3 minutes after the bus was last seen away from KDOJ, here at 7:52:40. A second
# later it says nothing: people may have got on uncounted.
@pytest.mark.parametrize(("clock", "load"), [("7:55:40", (6, COUNTER)), ("7:55:41", NOTHING)])
def test_r2_heard_soon_after_it_came(clock, load):
    ride = Ride().at("klg", "7:50").arrives("7:53").at("kdoj", "7:55").count(6, 9, clock)
    assert (ride.load, ride.count(0, 0, "7:56").load) == (load, load)


# R2: a bus that stood out of sight near KDOJ for long before it was seen there was not seen arriving.
def test_r2_out_of_sight_near_kdoj():
    ride = Ride().at("klg", "7:50")
    ride.read("kdoj", on("7:51"), north=500)
    for clock in ("7:52", "7:53", "7:54", "7:55"):
        ride.read("kdoj", on(clock), north=130)
    assert ride.at("kdoj", "7:56").count(6, 0, "7:56").load == NOTHING


# R2: a message the counter gave before the bus came is not hearing it at KDOJ, however late it comes in.
def test_r2_a_message_from_before_it_came():
    ride = Ride().at("klg", "7:50").arrives("7:55").count(6, 0, "7:55:30", sent="7:54")
    assert (ride.load, ride.count(5, 0, "7:59").load) == (NOTHING, NOTHING)


# R2: before the bus's first trip, at 7:00, the sum starts whoever saw it come, with everybody who got on since midnight. At
# 7:00 it doesn't any more.
def test_r2_before_the_first_trip():
    for clock, load in (("6:59:59", (6, COUNTER)), ("7:00", NOTHING)):
        assert Ride().at("kdoj", "6:59").count(6, 9, clock).load == load
    ride = Ride()
    midnight = on("0:00")
    for sent in (midnight, midnight + timedelta(microseconds=1), on("6:50")):
        ride.state, ride.tracking, ride.loads = receive_count(
            ride.state, ride.tracking, ride.loads, DoorCount(5, 0, sent, on("6:50")), TIMETABLE, CAMPUS)
    assert ride.at("kdoj", "6:55").count(0, 0, "6:55").load == (10, COUNTER)


# R2: a bus with no trip at all today has no first trip to be early for.
def test_r2_no_trip_today():
    ride = Ride(path="via_jalan_amal").at("kdoj", "6:55").count(6, 0, "6:56")
    assert ride.load == NOTHING


# R2: nobody saw the bus come to KDOJ, but the counter kept talking: the old sum goes on, and here people getting off count too.
# When it is seen coming the next time, the sum starts again.
def test_r2_the_old_sum_goes_on():
    ride = leaving_kdoj(20).at("klg", "7:01").count(8, 0, "7:01:30").count(0, 0, "7:04").count(0, 0, "7:06:50")
    assert ride.at("kdoj", "7:08").count(0, 26, "7:08:10").load == (2, COUNTER)
    assert ride.count(9, 1, "7:09").load == (10, COUNTER)
    assert ride.at("klg", "7:10").count(3, 1, "7:10:10").load == (12, COUNTER)
    assert ride.arrives("7:12").count(4, 9, "7:12:10").load == (4, COUNTER)


# R2: unless the counter was quiet for 3 minutes before it spoke at KDOJ: from 7:06:10 to 7:09:10. The bus was at KDOJ at 7:08.
@pytest.mark.parametrize(("last", "load"), [("7:06:11", (10, COUNTER)), ("7:06:10", NOTHING)])
def test_r2_the_old_sum_needs_a_counter_that_talks(last, load):
    ride = leaving_kdoj(20).at("klg", "7:01").count(0, 0, "7:01").count(0, 0, "7:03").count(0, 0, "7:05").count(0, 0, last).at("kdoj", "7:08")
    assert ride.count(0, 10, "7:09:10").load == load


# R2: GPS and the counter both quiet for 3 minutes on the road: nobody knows what happened at the doors. The sum is lost until
# KDOJ. With either of the two heard in between it is not.
@pytest.mark.parametrize(("seen", "heard", "load"), [
    ("7:02", "7:01:30", NOTHING), ("7:02:01", "7:01:30", (28, COUNTER)), ("7:01:30", "7:02:01", (28, COUNTER)),
    ("7:01:30", "7:02", NOTHING)])
def test_r2_both_quiet_on_the_road(seen, heard, load):
    ride = leaving_kdoj(20).at("klg", "7:01").count(8, 0, "7:01:10")
    for clock, what in sorted([(on(seen), "seen"), (on(heard), "heard")]):
        now = f"{clock.hour}:{clock.minute}:{clock.second}"
        ride = ride.at("klg", now) if what == "seen" else ride.count(0, 0, now)
    assert ride.look("7:05").fault == NOTHING
    assert ride.count(0, 0, "7:05").load == load


# R2: what counts for one stop: later than when the bus left the stop before, and up to when it left this one. The number on board
# is the one when it left.
@pytest.mark.parametrize(("clock", "counts"), [("7:01", False), ("7:01:01", True), ("7:02", True), ("7:02:01", False)])
def test_r2_what_counts_for_one_stop(clock, counts):
    ride = leaving_kdoj().at("klg", "7:00:50").count(0, 0, "7:00:55").count(7, 2, clock)
    ride.driver("full", clock)
    found = at_stop(ride.state, ride.loads, on("7:01"), on("7:02"), at_start=False)
    assert (found.boarded, found.doors_used, found.tap) == ((7, True, "full") if counts else (0, False, None))
    assert found.load == (20 if clock == "7:02:01" else 25)


# R2: every tap of the driver's is kept for 10 minutes, for what he said at each stop.
def test_r2_his_taps_are_kept_for_ten_minutes():
    ride = Ride(counter=False).driver("half", "7:00").driver("full", "7:01")
    assert [len(ride.look(clock).loads.tapped) for clock in ("7:10", "7:10:01", "7:11", "7:11:01")] == [2, 1, 1, 0]


# --- A broken counter ---

# TC163, R2: impossible: a negative count, a sum below -5, or one above twice the capacity; the limits themselves are not.
# ORBIT uses the driver's tap, and the record says what is wrong and since when, for the manager.
@pytest.mark.parametrize(("boarded", "alighted", "load"), [
    (0, 25, 0), (0, 26, None), (70, 0, 90), (71, 0, None), (-1, 0, None), (0, -1, None), (5, -1, None), (-1, 5, None)])
def test_tc163_impossible_numbers(boarded, alighted, load):
    assert (COUNTER_LOWEST_SUM, COUNTER_MOST_CAPACITIES) == (-5, 2)
    ride = leaving_kdoj().driver("full", "7:00").at("klg", "7:01").count(boarded, alighted, "7:01:30")
    if load is None:
        assert (ride.load, ride.fault) == ((45, DRIVER), ("impossible", "07:01:30"))
    else:
        assert (ride.load, ride.fault) == ((load, COUNTER), NOTHING)


# TC163, R2: a sum that was impossible stays so when later messages bring it back between the limits; but a
# message that was only late puts it right.
def test_tc163_impossible_stays_impossible():
    ride = leaving_kdoj().at("klg", "7:01").count(0, 60, "7:01:20")
    assert ride.count(45, 0, "7:01:40").fault == ("impossible", "07:01:20")
    assert ride.count(44, 0, "7:01:50", sent="7:01:10").fault == NOTHING
    assert ride.load == (49, COUNTER)


# TC163, R2: with no known start only a negative count is impossible: the sum may be anything.
def test_tc163_impossible_with_no_known_start():
    ride = Ride().at("klg", "7:01").count(0, 40, "7:01:10")
    assert (ride.load, ride.fault) == (NOTHING, NOTHING)
    assert ride.count(0, -1, "7:01:20").fault == ("impossible", "07:01:20")


# TC163, R2: silent: 3 minutes with no message, and another stop reached since the last one. Neither is enough alone.
def test_tc163_silent():
    assert timedelta(minutes=3) == COUNTER_SILENT_FOR
    ride = leaving_kdoj().at("klg", "7:01").count(8, 0, "7:01").at("kdse", "7:03")
    assert (ride.look("7:03:59").load, ride.fault) == ((28, COUNTER), NOTHING)
    assert (ride.look("7:04").load, ride.fault) == (NOTHING, ("silent", "07:01:00"))
    ride = leaving_kdoj().at("klg", "7:01").count(8, 0, "7:01")
    for minute in range(2, 11):
        assert (ride.at("klg", f"7:{minute}").load, ride.fault) == ((28, COUNTER), NOTHING)
    assert ride.at("kdse", "7:11").fault == ("silent", "07:01:00")


# TC163, R2: a counter that never spoke is silent too, 3 minutes after ORBIT began to listen, and never "0 people".
def test_tc163_a_counter_that_never_spoke():
    ride = Ride()
    for stop, clock in (("kdoj", "6:59"), ("kdoj", "7:00"), ("klg", "7:01")):
        assert (ride.at(stop, clock).load, ride.fault) == (NOTHING, NOTHING)
    assert (ride.at("kdse", "7:03").load, ride.fault) == (NOTHING, ("silent", "06:58:50"))
    assert ride.driver("full", "7:03").load == (45, DRIVER)


# TC163, R2: it works again with the first message after the bus reaches KDOJ. Neither speaking again on the road nor
# getting back is enough by itself.
def test_tc163_a_silent_counter_works_again_at_kdoj():
    ride = leaving_kdoj().at("klg", "7:01").at("kdse", "7:03").look("7:04")
    silent = ("silent", "06:59:00")
    assert (ride.load, ride.fault) == (NOTHING, silent)
    assert (ride.count(5, 0, "7:04:10").load, ride.fault) == (NOTHING, silent)
    assert (ride.arrives("7:06").load, ride.fault) == (NOTHING, silent)
    assert (ride.count(0, 30, "7:06:20").load, ride.fault) == ((0, COUNTER), NOTHING)
    assert ride.count(12, 0, "7:06:40").load == (12, COUNTER)


# TC163, R2: the silence is noticed when the counter speaks again, with no tick in between.
def test_tc163_the_silence_is_noticed_without_a_tick():
    ride = leaving_kdoj().at("klg", "7:01")
    assert ride.count(5, 0, "7:01:30").fault == NOTHING
    ride.at("kdse", "7:03")
    assert ride.count(5, 0, "7:05").fault == ("silent", "07:01:30")


# TC163, R2: a late message from the stay the sum started at doesn't mend a counter that went silent after it, though
# it speaks again.
def test_tc163_a_late_message_does_not_mend_it():
    ride = leaving_kdoj().at("klg", "7:01").at("kdse", "7:03").count(0, 0, "7:04")
    since, until, start_by = ride.loads.stay
    ride.loads = replace(ride.loads, stay=Stay(since + 0 * SECOND, until, start_by))      # equal, not the same object
    assert ride.count(5, 0, "7:04:10", sent="6:58").fault == ("silent", "06:59:00")


# TC163, R2: an impossible number at KDOJ doesn't mend a silent counter, and the next good one there doesn't
# either: some of the people who got on were not counted. The one after the next cycle does.
def test_tc163_only_a_good_message_mends_it():
    ride = leaving_kdoj().at("klg", "7:01").at("kdse", "7:03").at("kdoj", "7:06").count(-3, 0, "7:06:10")
    assert (ride.load, ride.fault) == (NOTHING, ("impossible", "07:06:10"))
    assert ride.count(12, 0, "7:06:20").fault == ("impossible", "07:06:10")
    assert ride.at("cluster_t08", "7:07").at("kdoj", "7:08").count(0, 0, "7:08:10").load == (0, COUNTER)


# TC163, R2: broken once, the first reason stays: a counter that gave impossible numbers and then dies.
def test_tc163_the_first_fault_stays():
    ride = leaving_kdoj().at("klg", "7:01").count(0, 60, "7:01").at("kdse", "7:03").at("cp", "7:06")
    assert ride.fault == ("impossible", "07:01:00")


# TC163, R2: with no GPS either, nobody can tell a dead counter from a parked bus, so it isn't called broken; but after 3
# minutes its old number is not used, and the driver's is. It is used again once the counter speaks.
def test_tc163_a_quiet_counter_with_no_gps():
    ride = leaving_kdoj().driver("full", "7:01")
    assert ride.look("7:01:59").load == (20, COUNTER)
    assert (ride.look("7:02").load, ride.fault) == ((45, DRIVER), NOTHING)
    assert ride.count(0, 0, "7:02:30").load == (20, COUNTER)


# TC163, R2: a counter whose clock is 3 minutes slow or more is silent as well: its people would land in the wrong cycle.
def test_tc163_a_slow_clock():
    ride = Ride().at("kdoj", "7:00")
    for stop, clock, sent in (("kdoj", "7:02", "6:58"), ("klg", "7:03", "6:59"), ("kdse", "7:04", "7:00")):
        ride.at(stop, clock).count(5, 0, clock, sent=sent)
    assert (ride.load, ride.state.counter_fault) == (NOTHING, "silent")


# TC163, R2: a fast clock is no better than the time a message came in.
def test_tc163_a_fast_clock():
    ride = leaving_kdoj().count(5, 0, "7:00", sent="7:20").at("klg", "7:01").at("kdse", "7:02:59")
    assert (ride.load, ride.look("7:03").fault) == ((25, COUNTER), ("silent", "07:00:00"))


# TC163, R2: a bus whose fleet record says it has no counter is never "broken", and a stray message gives no number.
def test_tc163_no_counter_is_not_a_broken_one():
    ride = Ride(counter=False).at("kdoj", "7:00").count(20, 0, "7:00").count(-1, 0, "7:00:10").at("klg", "7:01")
    assert (ride.at("kdse", "7:20").load, ride.fault, ride.loads.counter) == (NOTHING, NOTHING, None)


# --- The taps ---

# TC130, R2: a tap counts for 10 minutes, a driver's or a rider's, from when it was made.
def test_tc130_a_tap_runs_out():
    assert timedelta(minutes=10) == TAP_KEPT_FOR
    for ride in (Ride(counter=False).driver("full", "7:00"), Ride(counter=False).rider("a", "full", "7:00"),
                 Ride(counter=False).driver("full", "7:05", sent="7:00")):
        assert (ride.look("7:10").load[0], ride.look("7:10:01").load) == (45, NOTHING)
    assert (ride.loads.driver, ride.loads.riders) == (None, {})
    # A phone whose clock is fast: the time it came in counts.
    ride = Ride(counter=False).rider("a", "full", "7:00", sent="8:00")
    assert (ride.look("7:10").load[0], ride.look("7:10:01").load) == (45, NOTHING)


# TC130, R2: it counts only until the bus turns, at T08 and at KDOJ. One made after the turn counts, one from before it
# that comes in later does not.
def test_tc130_a_tap_is_gone_when_the_bus_turns():
    ride = Ride(counter=False).at("kdoj", "7:00").driver("full", "7:01").rider("a", "full", "7:01")
    assert ride.at("cluster_t08", "7:02").load == NOTHING
    assert ride.driver("full", "7:02:10", sent="7:01:59").load == NOTHING
    assert ride.driver("half", "7:02:20", sent="7:02").load == (22, DRIVER)
    assert ride.at("cluster_t08", "7:03").at("cluster_t02", "7:04").load == (22, DRIVER)
    assert ride.driver("full", "7:04:10").load == (45, DRIVER)
    assert ride.at("kdoj", "7:05").load == NOTHING


# TC130, R2: no known direction, or one that is only just known, takes no tap away; and GPS that drops and comes back
# with the same one doesn't either.
def test_tc130_no_direction_is_not_a_turn():
    ride = Ride(counter=False).at("klg", "7:01").driver("full", "7:01")
    assert ride.state.direction is None
    assert ride.at("cluster_t08", "7:02").load == (45, DRIVER)
    assert ride.look("7:05").state.direction is None
    assert (ride.load, ride.at("cluster_t08", "7:06").load) == ((45, DRIVER), (45, DRIVER))


# TC130, R2: the latest tap per person counts, not the last to come in.
def test_tc130_the_latest_tap_counts():
    ride = Ride(counter=False).driver("full", "7:05").driver("half", "7:06", sent="7:04")
    assert ride.load == (45, DRIVER)
    assert ride.driver("half", "7:06", sent="7:05").load == (22, DRIVER)
    ride = Ride(counter=False).rider("a", "full", "7:05").rider("a", "half", "7:06", sent="7:04")
    assert ride.load == (45, RIDERS)
    assert ride.rider("a", "empty", "7:07").load == (0, RIDERS)


# TC130, S8: the middle one of the riders' taps; with an even number, the fuller of the two in the middle.
@pytest.mark.parametrize(("levels", "load"), [
    (["empty"], 0), (["empty", "full"], 45), (["half", "empty"], 22), (["full", "empty", "empty"], 0),
    (["full", "half", "empty"], 22), (["full", "full", "half", "empty"], 45), (["empty", "half", "empty", "empty"], 0)])
def test_tc130_s8_the_middle_tap(levels, load):
    ride = Ride(counter=False)
    for token, level in enumerate(levels):
        ride.rider(f"rider-{token}", level, "7:00")
    assert ride.load == (load, RIDERS)


# S9: a token stays in the Bus Agent: not in the record, the message, or anything printed; and it is gone when the tap is.
def test_s9_a_token_stays_inside():
    ride = Ride(counter=False).at("kdoj", "7:00").rider("token-xyz", "full", "7:00").rider("token-2", "half", "7:01")
    printed = (repr(ride.state), str(ride.state.to_dict()), repr(ride.loads), repr(ride.tracking))
    assert not any("token" in text for text in printed)
    assert set(ride.look("7:10:01").loads.riders) == {"token-2"}
    assert ride.rider("token-3", "half", "7:10:02").at("cluster_t08", "7:10:30").loads.riders == {}


# R2, S8: a driver's tap and a counter's message are hearing from the bus, each in its own place; a rider's tap is not.
def test_r2_s8_who_was_heard():
    ride = Ride().rider("a", "full", "7:00")
    assert (ride.state.last_heard_at, ride.tracking.heard_at) == (None, {})
    assert ride.count(0, 0, "7:01").state.last_heard_at == on("7:01")
    assert not_heard_from(ride.tracking.heard_at.get("driver_device"), on("7:01"))
    ride.driver("half", "7:02").rider("a", "half", "7:03")
    assert ride.state.last_heard_at == on("7:02")
    assert ride.tracking.heard_at == {"door_counter": on("7:01"), "driver_device": on("7:02")}


# --- All together ---

# R2: a time with no zone is campus time, and any two zones can be mixed.
def test_r2_time_zones():
    ride = leaving_kdoj()
    utc, naive = on("7:01").astimezone(UTC), on("7:01").replace(tzinfo=None)
    for sent, received in ((utc, naive), (naive, utc)):
        ride.state, ride.tracking, ride.loads = receive_count(
            ride.state, ride.tracking, ride.loads, DoorCount(8, 0, sent, received), TIMETABLE, CAMPUS)
        assert ride.load == (28, COUNTER)
    for now in (utc, naive):
        assert refresh_load(ride.state, ride.tracking, ride.loads, now)[0] == ride.state


# R2: nothing changes in place: a new message gives a new memory.
def test_r2_the_memory_is_frozen():
    ride = leaving_kdoj()
    before = ride.loads
    ride.rider("a", "full", "7:00").count(5, 0, "7:00")
    assert (len(before.counter.counts), before.riders) == (1, {})
    for thing, name in ((before, "stop"), (before.counter, "heard_at"), (Tap("half", on("7:00"), on("7:00")), "level"),
                        (DoorCount(1, 0, on("7:00"), on("7:00")), "boarded")):
        with pytest.raises(FrozenInstanceError):
            setattr(thing, name, None)
    for mapping in (before.counter.counts, ride.loads.counter.counts, ride.loads.riders, Ride().loads.riders,
                    Ride().loads.counter.counts):
        with pytest.raises(TypeError):
            mapping["x"] = None


EVENTS = st.one_of(
    st.tuples(st.just("at"), st.sampled_from(["kdoj", "klg", "kdse", "cluster_t02", "cluster_t08"])),
    st.tuples(st.just("count"), st.integers(-2, 60), st.integers(-2, 60)),
    st.tuples(st.just("count"), st.integers(0, 20), st.integers(0, 20)),
    st.tuples(st.just("driver"), st.sampled_from(sorted(TAP_SHARES))),
    st.tuples(st.just("rider"), st.sampled_from("abc"), st.sampled_from(sorted(TAP_SHARES))),
    st.tuples(st.just("look")))


# R2, TC163: for any mix of messages, taps and times: a load is never negative and always has its source; a broken counter is
# never the source, nor is a bus's missing one; a fault always has its time; and the sum of an unbroken counter that has
# seen KDOJ is the load.
@given(st.lists(st.tuples(EVENTS, st.integers(0, 400), st.integers(0, 200)), max_size=25), st.booleans())
def test_r2_property_a_load_has_a_source_that_works(events, counter):
    ride, now = Ride(counter=counter), on("7:00")
    for (what, *arguments), later, delay in events:
        now += later * SECOND
        clock, sent = (f"{t.hour}:{t.minute}:{t.second}" for t in (now, now - delay * SECOND))
        late = {"sent": sent} if what in ("count", "driver", "rider") else {}
        getattr(ride, what)(*arguments, clock, **late)
        s = ride.state
        assert (s.load is None) == (s.load_source is None)
        assert s.load is None or s.load >= 0
        assert (s.counter_fault is None) == (s.counter_fault_since is None)
        assert s.counter_fault in (None, *COUNTER_FAULTS)
        if s.counter_fault or not counter:
            assert s.load_source != COUNTER
        if s.load_source == COUNTER:
            memory = ride.loads.counter
            assert memory.sum_from is not None
            assert s.load == max(0, sum(c.change for c in memory.counts.values())) <= 90
        if s.load_source == RIDERS:
            assert ride.loads.driver is None
