"""Tests for the trip ID, contracts.departure.make_departure_id (Block 3 task 1; R5, R15).

R5 records who was left behind against one departure, so the ID must be the same every time a
trip's ID is worked out, and never the same for two trips.
"""

import re
from datetime import UTC, date, datetime, time, timedelta

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from contracts.departure import (
    CAMPUS_TIME,
    DepartureFacts,
    campus_time,
    make_departure_id,
    on_campus_clock,
)
from route_map.timetable import WEEK, load_timetable

T0740 = datetime(2026, 12, 23, 7, 40)

bus_ids = st.from_regex(r"[A-Za-z0-9-]{1,6}", fullmatch=True)
minutes = st.datetimes(datetime(2020, 1, 1), datetime(2099, 12, 31)).map(
    lambda t: t.replace(second=0, microsecond=0))
trips = st.tuples(bus_ids, st.sampled_from(["outbound", "return"]), minutes, st.booleans())


def _id(trip):
    bus_id, direction, scheduled, extra = trip
    return make_departure_id(bus_id, direction, scheduled, extra=extra)


# R5: the format, written out: a timetable trip, and a spare's extra trip marked as one.
def test_r5_the_format_of_a_trip_id():
    assert make_departure_id("E1", "return", datetime(2026, 12, 23, 7, 30)) == "E1-20261223-0730-return"
    assert make_departure_id("S1", "outbound", datetime(2026, 12, 23, 7, 32), extra=True) == (
        "S1-20261223-0732-outbound-extra")


# R5: two different trips never get the same ID, and one trip always gets the same one. The
# examples are the near misses: only one thing differs, or a bus ID that ends like an ID.
@given(trips, trips)
@example(("E1", "outbound", T0740, False), ("E1", "return", T0740, False))
@example(("E1", "outbound", T0740, False), ("E1", "outbound", T0740, True))
@example(("E1", "outbound", T0740, False), ("E1", "outbound", T0740 + timedelta(days=1), False))
@example(("E1", "outbound", T0740, False), ("E1", "outbound", T0740 + timedelta(minutes=1), False))
@example(("E1", "outbound", T0740, False), ("E1-20261223-0740", "outbound", T0740, False))
def test_r5_different_trips_have_different_ids(a, b):
    assert (_id(a) == _id(b)) == (a == b)


# R5: only letters, digits and hyphens, so it is safe in JSON and in a message topic.
@given(trips)
def test_r5_a_trip_id_is_safe_in_a_topic(trip):
    assert re.fullmatch(r"[A-Za-z0-9-]+", _id(trip))


# R5, R15: over a whole week of the shipped timetable, every leg of every bus has its own ID.
def test_r5_every_leg_of_a_week_has_its_own_id():
    monday = date(2026, 12, 21)
    legs = [(d, leg) for k, day in enumerate(WEEK) for d in [monday + timedelta(days=k)]
            for leg in load_timetable().on(day)]
    ids = {make_departure_id(leg.bus_id, leg.direction,
                             datetime.combine(d, time(*divmod(leg.at, 60)))) for d, leg in legs}
    assert len(ids) == len(legs) > 100


# R5: the 7:40 that is told to leave at 7:35, and the 7:40 that leaves at 7:52, are both still
# the 7:40 trip: the ID comes from the schedule, the actual time is its own field.
@pytest.mark.parametrize("left_at", [T0740 - timedelta(minutes=5), T0740, datetime(2026, 12, 23, 7, 52, 13)])
def test_r5_an_early_or_late_trip_keeps_its_id(left_at):
    facts = DepartureFacts(departure_id=make_departure_id("E4", "outbound", T0740), bus_id="E4",
                           corridor_id="E", stop_id="kdoj", direction="outbound",
                           departed_at=left_at, left_full=False)
    assert facts.departure_id == "E4-20261223-0740-outbound"


# R5: the same moment gives the same ID in any time zone, by the campus clock (UTC+8): 7:30 on
# 23 Dec at UTM is 23:30 on 22 Dec in UTC. A time with no zone already is campus time.
def test_r5_the_id_uses_the_campus_clock():
    campus = datetime(2026, 12, 23, 7, 30, tzinfo=CAMPUS_TIME)
    for same in (campus, campus.astimezone(UTC), datetime(2026, 12, 23, 7, 30)):
        assert make_departure_id("E1", "return", same) == "E1-20261223-0730-return"
    assert on_campus_clock(campus).utcoffset() == timedelta(hours=8)


# R5: seconds mean an actual time was passed instead of the scheduled one; a bus ID that isn't
# safe in a topic and an unknown direction are refused too.
@pytest.mark.parametrize(("bad", "why"), [
    ({"scheduled": T0740.replace(second=1)}, "scheduled must be a whole minute, got 2026-12-23T07:40:01"),
    ({"scheduled": T0740.replace(microsecond=1)}, "scheduled must be a whole minute"),
    ({"bus_id": "E/1"}, "bus_id must be letters, digits and hyphens, got 'E/1'"),
    ({"bus_id": ""}, "bus_id must be letters, digits and hyphens, got ''"),
    ({"direction": "inbound"}, "direction must be one of outbound, return, got 'inbound'"),
])
def test_r5_a_trip_id_refuses_bad_parts(bad, why):
    good = {"bus_id": "E1", "direction": "return", "scheduled": T0740}
    with pytest.raises(ValueError, match=f"^{re.escape(why)}"):
        make_departure_id(**{**good, **bad})


# TC172, R3: any two times can be compared: a time with no zone is campus time.
def test_tc172_campus_time():
    naive = datetime(2026, 12, 23, 10, 0)
    aware = campus_time(naive)
    assert (aware.isoformat(), campus_time(aware)) == ("2026-12-23T10:00:00+08:00", aware)
    assert campus_time(datetime(2026, 12, 23, 2, 0, tzinfo=UTC)).isoformat() == "2026-12-23T10:00:00+08:00"
