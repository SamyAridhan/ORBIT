"""Tests about the real data in config/: Bus E's stops, road, travel times, timetable, fleet and
class schedule (Block 3; docs_modules/02 "Bus E's real stops and road"; 07; tracker 3.28).

**When the data changes, this is the file that needs new numbers.** The tests of the code run on a
small frozen network (small_network.py) and don't move.

Every expected value is written out here from the modules and Samy's decisions, never copied from
what the program says: the stops from 02's table (KLG from Samy's message of 24 Dec 2026), the road
and the minutes from 02 and the brief of 24 Dec 2026, the leave times from 07's sheets. The rest is
worked out from those by hand.
"""

import json
import random
from dataclasses import replace
from datetime import datetime, timedelta
from itertools import combinations, pairwise

import networkx as nx
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from agents.bus_agent import arrival_minutes, starting_state
from agents.bus_departures import Watch, departures
from agents.bus_load import (
    DoorCount,
    Tap,
    receive_count,
    receive_driver_tap,
    receive_rider_tap,
    refresh_load,
    starting_loads,
)
from agents.bus_timetable import arrival, refresh_with_timetable
from agents.bus_tracking import Fix, Tracking, receive
from agents.stop_agent import (
    SignalType,
    add_initial_signal,
    apply_signal,
    build_stop_state,
    left_behind_by_departure,
    new_signal_book,
    record_departure,
    waiting_count,
)
from config.thresholds import PLACE_KEPT_FOR, STOP_READINGS
from contracts.departure import CAMPUS_TIME
from demand.expected_rule import NO_EXPECTED_STOP_IDS
from demand.schedule_model import (
    CLASS_SCHEDULE_FILE,
    ScheduleError,
    boarding_stops,
    load_schedule_model,
)
from route_map.campus import load_campus
from route_map.campus_graph import (
    ROUTES_FILE,
    both_ways_pairs,
    build_corridor_e_graph,
    direction_finder,
    get_eta,
    load_calls_at,
    load_directions,
    load_paths,
    minutes_along,
)
from route_map.data_file import read_data_file
from route_map.fleet import FLEET_FILE, ROLES, Bus, PeakPeriod, WaitingSpot, load_fleet
from route_map.stops import STOPS_FILE, Stop, distance_m, load_stops
from route_map.timetable import (
    TIMETABLE_FILE,
    WEEK,
    NoService,
    format_time,
    load_timetable,
    parse_time,
)

OUT, RET = "outbound", "return"
N24, JA, E5, WEEKEND = "via_n24", "via_jalan_amal", "via_n24_kdoj_only", "weekend_k9_10_via_n24"

# --- What the modules and the brief say ---

# 02's table: ID, name, position, circle. KLG is OpenStreetMap's point, which Samy chose.
STOPS_02 = {s.stop_id: s for s in (
    Stop("kdoj", "KDOJ", 1.5755777, 103.619678, 80),
    Stop("klg", "KLG", 1.57257, 103.62084, 80),
    Stop("kdse_boys", "KDSE (boys)", 1.5680599, 103.6245776, 80),
    Stop("kdse", "KDSE", 1.5666244, 103.6270271, 80),
    Stop("pku", "PKU", 1.5585183, 103.6277156, 80),
    Stop("ktf_1", "KTF 1", 1.5579596, 103.6296758, 80),
    Stop("ktf_2", "KTF 2", 1.5590384, 103.6313271, 100),
    Stop("meranti", "Meranti", 1.559423, 103.6327846, 80),
    Stop("cp", "CP", 1.5596991, 103.6347539, 100),
    Stop("ktdi", "KTDI", 1.5627121, 103.6365757, 80),
    Stop("n24", "N24", 1.5626438, 103.6391773, 80),
    Stop("p19", "P19", 1.560404, 103.6415172, 80),
    Stop("jalan_amal_1", "Jalan Amal 1", 1.5612124, 103.6366122, 80),
    Stop("jalan_amal_2", "Jalan Amal 2", 1.5609848, 103.6394018, 80),
    Stop("electrical", "Electrical", 1.5583152, 103.6402972, 80),
    Stop("ktc_a", "KTC A", 1.554784, 103.6482129, 100),
    Stop("ktc_b", "KTC B", 1.5553366, 103.6465375, 80),
    Stop("ktc_c", "KTC C", 1.5551522, 103.6445915, 80),
    Stop("ktc_d", "KTC D", 1.5565689, 103.6425893, 80),
    Stop("kolej_9", "K9", 1.5586569, 103.6491731, 80),
    Stop("kolej_10", "K10", 1.5605172, 103.6488142, 80),
    Stop("cluster_t02", "Cluster T02", 1.56442, 103.6533449, 80),
    Stop("cluster_t06", "Cluster T06", 1.5625253, 103.6557588, 80),
    Stop("cluster_t08", "Cluster T08", 1.5601057, 103.6557846, 80),
)}

# The road (02, the brief). A bus takes the ring or Jalan Amal going out, and neither going home.
TO_CP = "kdoj klg kdse_boys kdse pku ktf_1 ktf_2 meranti cp".split()
TO_KTC = "electrical ktc_d ktc_c ktc_b ktc_a".split()
RING, SHORTCUT = "ktdi n24 p19".split(), "jalan_amal_1 jalan_amal_2".split()
CLUSTER = "cluster_t02 cluster_t06 cluster_t08 cluster_t02".split()
FROM_KTC = ("ktc_a ktc_b ktc_c ktc_d electrical cp meranti ktf_2 ktf_1 pku kdse kdse_boys klg "
            "kdoj").split()
PATHS = {
    N24: (*TO_CP, *RING, *TO_KTC, *CLUSTER, *FROM_KTC),
    JA: (*TO_CP, *SHORTCUT, *TO_KTC, *CLUSTER, *FROM_KTC),
    WEEKEND: (*TO_CP, *RING, *TO_KTC, "kolej_9", "kolej_10", "kolej_9", *FROM_KTC),
}
PATHS[E5] = PATHS[N24]
# Every segment is 1 minute but these.
LONGER = {("klg", "kdse_boys"): 3, ("kdse_boys", "klg"): 3, ("kdse", "pku"): 3, ("pku", "kdse"): 3,
          ("electrical", "cp"): 2, ("ktc_a", "cluster_t02"): 4, ("cluster_t02", "ktc_a"): 4,
          ("cluster_t08", "cluster_t02"): 2, ("ktc_a", "kolej_9"): 2, ("kolej_9", "ktc_a"): 2}
# Position of the last stop going out, first going home, start of the leg home, end of the cycle.
TURNS = {N24: (19, 18, 20, 34), E5: (19, 18, 20, 34), JA: (18, 17, 19, 33), WEEKEND: (18, 18, 18, 33)}
LEG = {N24: (26, 22), E5: (26, 22), JA: (25, 22), WEEKEND: (23, 21)}     # minutes out, minutes home

STOPS, CAMPUS, P, S = load_stops(), load_campus(), load_paths("E"), load_directions("E")
FIND = direction_finder()


# --- The stops ---

# R3, R15: the 24 stops are where Samy placed them, each with its circle.
def test_r3_the_stops_are_where_samy_placed_them():
    assert len(STOPS_02) == 24
    assert load_stops() == STOPS_02


# R3: a position is at one stop at a time. The only circles of one path that overlap are KTF 2
# and Meranti's, by 12 m: there the nearest stop wins.
def test_r3_only_ktf_2_and_meranti_overlap():
    overlaps = {}
    for path in PATHS.values():
        for a, b in combinations(sorted(set(path)), 2):
            here, there = STOPS[a], STOPS[b]
            room = (distance_m(here.lat, here.lng, there.lat, there.lng)
                    - here.geofence_radius_m - there.geofence_radius_m)
            if room < 0:
                overlaps[a, b] = -room
    assert overlaps == {("ktf_2", "meranti"): pytest.approx(12, abs=1)}


# --- The road ---

# TC137, R15: the four paths, stop by stop.
def test_tc137_the_paths_are_the_real_road():
    assert load_paths("E") == PATHS
    assert [len(PATHS[v]) for v in (N24, JA, E5, WEEKEND)] == [35, 34, 35, 34]


# R13, R15: 41 segments with 02's travel times, and nothing on the map that no bus drives.
def test_r13_every_segment_and_its_minutes():
    hops = {hop for path in PATHS.values() for hop in pairwise(path)}
    assert len(hops) == 41
    assert dict(nx.get_edge_attributes(build_corridor_e_graph(), "base_time")) == {
        hop: LONGER.get(hop, 1) for hop in hops}


# TC192, R15: where each path turns: T06 and T08 on a weekday, and K10 at weekends, are in both
# stretches.
def test_tc192_where_each_path_turns():
    assert load_directions("E") == {
        variant: {OUT: (0, last), RET: (first, end)} for variant, (last, first, _, end) in TURNS.items()}
    for variant, (last, first, _, end) in TURNS.items():
        shared = ("kolej_10",) if variant == WEEKEND else ("cluster_t06", "cluster_t08")
        assert (PATHS[variant][first : last + 1], PATHS[variant][end]) == (shared, "kdoj")


# S2: an E5 drives past KLG, KDSE (boys) and KDSE both ways, and calls everywhere else. The others
# call at every stop they pass.
def test_s2_what_each_path_calls_at():
    skipped = {"klg", "kdse_boys", "kdse"}
    assert load_calls_at("E") == {
        variant: frozenset(path) - (skipped if variant == E5 else set()) for variant, path in PATHS.items()}
    graph, calls = build_corridor_e_graph(), load_calls_at("E")[E5]
    for stop in skipped:
        assert {get_eta(graph, PATHS[E5], at, stop, calls) for at in range(35)} == {None}


# R13, TC137: 02's totals: to T08 and to CP, round the whole cycle, home from T02, and to K10 and back.
def test_r13_02s_totals():
    graph = build_corridor_e_graph()
    minutes = {variant: [minutes_along(graph, path, a, b) for a, b in ((0, 8), (0, last), (0, end), (home, end))]
               for variant, path in PATHS.items() for last, _, home, end in [TURNS[variant]]}
    assert minutes == {N24: [12, 26, 50, 22], E5: [12, 26, 50, 22], JA: [12, 25, 49, 22],
                       WEEKEND: [12, 23, 44, 21]}
    assert (get_eta(graph, PATHS[N24], 0, "cluster_t02"), get_eta(graph, PATHS[JA], 0, "cluster_t02")) == (24, 23)


# R3, R15: ORBIT keeps a bus's place for less than the shortest drive between two visits to one stop
# (K9, K10 and back to K9: 2 min). Otherwise a bus could come back to a stop with ORBIT none the wiser.
def test_r3_the_place_is_kept_for_less_than_the_shortest_way_back():
    shortest = min(sum(road.minutes((a + k) % n) for k in range(b - a))
                   for road in CAMPUS.roads.values() for n in [len(road.path) - 1]
                   for a in range(n) for b in range(a + 1, a + n)
                   if road.path[a] == road.path[b % n])
    assert shortest == 2
    assert timedelta(minutes=shortest) > PLACE_KEPT_FOR


# --- Which way a student is going ---

# TC157: no stop and destination fit both ways through different visits; and 128 of the 552 pairs have
# no direction. The 128 is Chatty's count on another copy; the same pairs are worked out here a second
# way, from the paths written out above.
def test_tc157_the_pairs_that_fit_both_ways_and_neither():
    assert both_ways_pairs(P, S) == []
    unknown = {(a, b) for a in STOPS_02 for b in STOPS_02 if a != b and FIND("E", a, b) is None}
    assert len(unknown) == 128
    # The same by reading the road: b comes after a before the bus turns, or on the way home.
    ahead = {(path[i], path[j]) for variant, path in PATHS.items() for last, first, _, end in [TURNS[variant]]
             for lo, hi in ((0, last), (first, end)) for i in range(lo, hi) for j in range(i + 1, hi + 1)}
    assert unknown == {(a, b) for a in STOPS_02 for b in STOPS_02 if a != b} - ahead


# TC157, TC192, TC193: the pairs the brief and the test cases name, and a few the road settles.
@pytest.mark.parametrize(("stop", "destination", "direction"), [
    ("kdse_boys", "klg", RET), ("kdse_boys", "cluster_t02", OUT),
    ("cluster_t06", "kdoj", RET), ("cluster_t06", "cluster_t08", RET), ("cluster_t08", "kdoj", RET),
    ("cluster_t02", "cluster_t06", OUT), ("cluster_t02", "cluster_t08", OUT), ("cluster_t02", "kdoj", RET),
    ("kolej_10", "kdoj", RET), ("kolej_9", "kolej_10", OUT), ("kolej_9", "kdoj", RET),
    ("cp", "cluster_t02", OUT), ("cp", "kdoj", RET), ("electrical", "cp", RET), ("p19", "electrical", OUT),
    ("n24", "kdoj", None), ("ktdi", "kdoj", None), ("p19", "kdoj", None),
    ("jalan_amal_1", "kdoj", None), ("jalan_amal_2", "kdoj", None),
    ("n24", "jalan_amal_1", None), ("cluster_t08", "kolej_10", None),
])
def test_tc157_the_direction_of_a_student(stop, destination, direction):
    assert FIND("E", stop, destination) == direction


# --- The timetable: UTM Fleet's sheets of 5 Oct 2026 (07) ---

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri")
PATH_OF = {   # 07: which bus runs which path; E5 on its KDOJ-only variant
    "E1": N24, "E3": N24, "E5": E5, "E2": JA, "E4": JA,
}
# 07 (v22), weekday sheets, both columns, as printed: "leaves KDOJ", "leaves Cluster T02".
SHEET_07 = {
    "E1": ("7:00 8:00 9:00 · 11:00 12:00 13:00* 14:00 · 16:30 17:30",
           "7:30 8:30 9:30 · 11:30 12:30 13:30* 14:30 · 16:00 17:00 18:00"),
    "E2": ("7:10 8:10 9:10 · 11:15 12:15 13:15* 14:15 · 16:45 17:45",
           "7:40 8:40 9:40 · 11:45 12:45* 13:45* 14:45 · 16:15 17:15 18:15"),
    "E3": ("7:20 8:20 9:20 · 11:30 12:30 13:30* 14:30 · 17:00 18:00",
           "7:50 8:50 9:50 · 12:00 13:00* 14:00 15:00 · 16:30 17:30 18:30"),
    "E4": ("7:30 8:30 9:30 · 11:45 12:45* 13:45* 14:45 · 17:15 18:15",
           "8:00 9:00 10:00 · 12:15 13:15* 14:15 15:15 · 16:45 17:45 18:45"),
    "E5": ("7:40 8:40 · 10:00 11:00 · 15:15 16:15 · 17:30",
           "8:10 9:10 · 10:30 11:30 · 15:45 · 17:00 18:00"),
}
# 07 (v22), weekend sheets: "leaves KDOJ", "leaves K9/10".
WEEKEND_07 = {
    "E1": ("7:30 9:00 11:00 13:00 15:00 17:00", "8:00 9:30 11:30 13:30 15:30 17:30"),
    "E2": ("8:00 10:00 12:00 14:00 16:00 18:00", "8:30 10:30 12:30 14:30 16:30 18:30"),
}
FRIDAY_GAP = ("12:40", "14:00")


def _sheet(row, friday=False):
    """07's row as "HH:MM" times; on a Friday, without the `*` ones."""
    times = [t for t in row.split() if t != "·" and not (friday and t.endswith("*"))]
    return [f"{int(t.rstrip('*').split(':')[0]):02d}:{t.rstrip('*').split(':')[1]}" for t in times]


def _legs(t, day, bus, start_stop):
    return [format_time(d.at) for d in t.on(day) if d.bus_id == bus and d.start_stop == start_stop]


# R15: the timetable is data: it loads from config/timetable.json and says which semester.
# 90 legs Monday to Thursday, 80 on Friday (10 `*`), 24 each weekend day (E1 and E2). Every leg
# fits its bus's drive, so there is no warning.
def test_r15_the_shipped_timetable_loads():
    t = load_timetable()
    assert TIMETABLE_FILE.name == "timetable.json"
    assert t.effective_from == "2026-10-12"
    assert len(t.departures) == 114
    assert [len(t.on(day)) for day in WEEK] == [90, 90, 90, 90, 80, 24, 24]
    assert t.warnings == ()


# R15: Monday to Thursday, every leg is 07's sheet, both columns, nothing more.
@pytest.mark.parametrize("day", WEEKDAYS[:4])
def test_r15_weekday_legs_are_07s_sheets(day):
    t = load_timetable()
    assert {d.bus_id for d in t.on(day)} == set(SHEET_07)
    for bus, (from_kdoj, from_cluster) in SHEET_07.items():
        assert _legs(t, day, bus, "kdoj") == _sheet(from_kdoj)
        assert _legs(t, day, bus, "cluster_t02") == _sheet(from_cluster)


# R15 (07): on Friday every `*` leg is gone and every other leg runs; no Friday leg starts
# in the 12:40-14:00 gap.
def test_r15_friday_is_07s_sheets_without_the_starred_legs():
    t = load_timetable()
    for bus, (from_kdoj, from_cluster) in SHEET_07.items():
        assert _legs(t, "fri", bus, "kdoj") == _sheet(from_kdoj, friday=True)
        assert _legs(t, "fri", bus, "cluster_t02") == _sheet(from_cluster, friday=True)
    gap = [parse_time(x) for x in FRIDAY_GAP]
    assert [d for d in t.on("fri") if gap[0] <= d.at < gap[1]] == []
    assert t.no_service == (NoService(frozenset({"fri"}), 760, 840),)


# R15 (07): a Friday where one leg runs and the other doesn't: E2 leaves KDOJ at 12:15, but
# its 12:45 from the Cluster doesn't run (Monday it does).
def test_r15_friday_e2_1215_runs_and_its_1245_does_not():
    t = load_timetable()
    friday = [(d.start_stop, format_time(d.at)) for d in t.on("fri") if d.bus_id == "E2"]
    assert ("kdoj", "12:15") in friday
    assert ("cluster_t02", "12:45") not in friday
    assert ("cluster_t02", "12:45") in [(d.start_stop, format_time(d.at))
                                        for d in t.on("mon") if d.bus_id == "E2"]


# R15 (07): every leg is one column: "leaves KDOJ" is outbound KDOJ -> T08, "leaves Cluster T02" is
# return T02 -> KDOJ, at weekends KDOJ -> K10 and back; each at its place on its own path.
def test_r15_every_leg_is_one_column_with_its_direction():
    shapes = {(d.path_variant, d.direction, d.start, d.start_stop, d.end, d.end_stop)
              for d in load_timetable().departures}
    assert shapes == {
        (N24, OUT, 0, "kdoj", 19, "cluster_t08"), (N24, RET, 20, "cluster_t02", 34, "kdoj"),
        (E5, OUT, 0, "kdoj", 19, "cluster_t08"), (E5, RET, 20, "cluster_t02", 34, "kdoj"),
        (JA, OUT, 0, "kdoj", 18, "cluster_t08"), (JA, RET, 19, "cluster_t02", 33, "kdoj"),
        (WEEKEND, OUT, 0, "kdoj", 18, "kolej_10"), (WEEKEND, RET, 18, "kolej_10", 33, "kdoj"),
    }


# TC137, R13: E1 / E3 / E5 run via N24, E2 / E4 via Jalan Amal, every weekday leg; E5 on the
# KDOJ-only variant of its road.
def test_tc137_which_bus_runs_which_path():
    for day in WEEKDAYS:
        for d in load_timetable().on(day):
            assert d.path_variant == PATH_OF[d.bus_id]
            assert d.corridor_id == "E"


# R3: a bus's path on a day, from its legs; None when it doesn't run.
def test_r3_the_path_a_bus_runs_on_a_day():
    t = load_timetable()
    for bus in PATH_OF:
        for day in WEEK:
            weekend = WEEKEND if bus in ("E1", "E2") else None
            assert t.path_variant(bus, day) == (PATH_OF[bus] if day in WEEKDAYS else weekend)
    assert t.path_variant("S1", "mon") is None


# R13: a leg reaches its end after the plain driving time along its stretch of path
# (placeholders: 26 / 25 min to T08, 22 back from T02, 23 out and 21 back at weekends).
def test_r13_a_leg_arrives_after_its_driving_time():
    for d in load_timetable().departures:
        out, back = LEG[d.path_variant]
        assert d.arrives_at == d.at + (out if d.direction == OUT else back)


# R15 (07): an evening that starts at T02: E1-E4 leave the Cluster at 16:00, 16:15, 16:30,
# 16:45 with no leg from KDOJ in between their afternoon and that; each runs empty from
# KDOJ first (E1: home at 14:52, 24 min to T02).
def test_r15_the_evening_starts_at_the_cluster():
    t = load_timetable()
    for bus, first in [("E1", "16:00"), ("E2", "16:15"), ("E3", "16:30"), ("E4", "16:45")]:
        evening = [d for d in t.on("mon") if d.bus_id == bus and d.at >= parse_time("15:30")]
        assert (evening[0].start_stop, format_time(evening[0].at)) == ("cluster_t02", first)
    e1 = [d for d in t.on("mon") if d.bus_id == "E1"]
    before = e1[[d.at for d in e1].index(parse_time("16:00")) - 1]
    assert (before.end_stop, format_time(before.arrives_at)) == ("kdoj", "14:52")


# R15 (02): a bus leaves the Cluster 30 min after KDOJ. With the 2 min round from T08 to T02 that is 28
# min of driving via N24 (E1: out 17:30, T08 17:56, back 18:00) and 27 via Jalan Amal (E2: out
# 17:45, T08 18:10, back 18:15).
@pytest.mark.parametrize(("bus", "out", "at_t08", "back", "to_spare"), [
    ("E1", "17:30", "17:56", "18:00", 2), ("E2", "17:45", "18:10", "18:15", 3)])
def test_r15_the_drive_fits_between_two_legs(bus, out, at_t08, back, to_spare):
    legs = {(d.start_stop, format_time(d.at)): d for d in load_timetable().on("mon") if d.bus_id == bus}
    assert format_time(legs["kdoj", out].arrives_at) == at_t08
    assert parse_time(back) - parse_time(at_t08) - 2 == to_spare
    assert ("cluster_t02", back) in legs


# R15 (07): at weekends E1 and E2 run KDOJ -> K10 via CP - N24 - KTC and back; nothing else.
@pytest.mark.parametrize("day", ["sat", "sun"])
def test_r15_weekend_is_e1_and_e2_to_k10(day):
    t = load_timetable()
    assert {d.path_variant for d in t.on(day)} == {WEEKEND}
    assert {d.bus_id for d in t.on(day)} == set(WEEKEND_07)
    for bus, (from_kdoj, from_k10) in WEEKEND_07.items():
        assert _legs(t, day, bus, "kdoj") == _sheet(from_kdoj)
        assert _legs(t, day, bus, "kolej_10") == _sheet(from_k10)


# R15 (07): a weekend E2 leg: it leaves K10 at 08:30 and is home at KDOJ at 08:51.
def test_r15_a_weekend_e2_leg():
    leg = next(d for d in load_timetable().on("sat")
               if d.bus_id == "E2" and d.start_stop == "kolej_10" and d.at == parse_time("08:30"))
    assert (leg.direction, leg.end_stop, format_time(leg.arrives_at)) == (RET, "kdoj", "08:51")
    assert leg.days == frozenset({"sat", "sun"})


# R15 (07): E6 doesn't run this semester and the night trips were F2's: no E6, and no Bus E
# leg after E4's 18:45 from the Cluster.
def test_r15_e6_is_not_in_the_file():
    t = load_timetable()
    assert "E6" not in json.loads(TIMETABLE_FILE.read_text())["buses"]
    assert all(d.bus_id != "E6" for d in t.departures)
    assert max((d.at, d.bus_id) for d in t.departures) == (parse_time("18:45"), "E4")


# S2: a leg's start is a timing point: "scheduled to leave stop X at time T".
def test_s2_a_leg_start_reads_as_a_scheduled_leave_time():
    first_from_cluster = next(d for d in load_timetable().on("mon") if d.start_stop == "cluster_t02")
    assert (first_from_cluster.bus_id, first_from_cluster.start_stop,
            format_time(first_from_cluster.at)) == ("E1", "cluster_t02", "07:30")


# R15: legs come in time order, ties by bus (E1 and E5 both leave at 11:00).
def test_r15_legs_are_in_time_order():
    t = load_timetable()
    assert [d.at for d in t.departures] == sorted(d.at for d in t.departures)
    assert [d.bus_id for d in t.on("mon") if d.at == parse_time("11:00")] == ["E1", "E5"]


# --- The fleet: Samy's default (17 Dec 2026) ---

# R15: the fleet is data: it loads from config/fleet.json, with nothing missing or guessed
# beyond the placeholders its notes name (no warnings).
def test_r15_the_shipped_fleet_loads():
    assert FLEET_FILE.name == "fleet.json"
    assert load_fleet().warnings == ()
    assert ROLES == ("scheduled", "spare")


# R15 (Samy, 17 Dec 2026): E1-E5 scheduled on Bus E, as the timetable runs them; one separate
# spare, S1, with no 'serves' (Samy, 18 Dec 2026), so it serves every route: today, Bus E; no E6.
def test_r15_e1_to_e5_are_scheduled_and_s1_is_the_one_spare():
    assert "serves" not in json.loads(FLEET_FILE.read_text())["buses"][-1]
    fleet = load_fleet()
    assert [b.bus_id for b in fleet.with_role("scheduled")] == ["E1", "E2", "E3", "E4", "E5"]
    assert {b.corridor_id for b in fleet.with_role("scheduled")} == {"E"}
    assert fleet.with_role("spare") == [
        Bus("S1", "spare", None, 28, 45, True, frozenset({"E"}),
            (WaitingSpot("morning_peak", "kdoj"), WaitingSpot("evening_peak", "cluster_t02")))]
    assert fleet.with_role("driver") == []


# R4: every bus has 28 seats (the placeholder default; no bus gives its own number).
def test_r4_every_shipped_bus_has_28_seats():
    assert json.loads(FLEET_FILE.read_text())["seats_default"] == 28
    assert {b.seats for b in load_fleet().buses} == {28}


# R2: every bus has a door counter, the spare too (Samy, 23 Dec 2026: required for the full
# system; the demo runs this way). An assumption: as far as we know UTM has none today.
def test_r2_every_shipped_bus_has_a_door_counter():
    assert {b.has_door_counter for b in load_fleet().buses} == {True}


# R2: every bus holds 45, seats plus standing room (a placeholder; no bus gives its own number).
def test_r2_every_shipped_bus_has_a_capacity_of_45():
    assert json.loads(FLEET_FILE.read_text())["capacity_default"] == 45
    assert {b.capacity for b in load_fleet().buses} == {45}


# R9: control points and peak periods (02's sketch): KDOJ and Cluster T02 on Bus E; peaks
# 07:00-09:30 and 16:30-18:15, Monday to Friday.
def test_r9_control_points_and_peak_periods():
    fleet = load_fleet()
    assert fleet.control_points == {"E": ("kdoj", "cluster_t02")}
    assert fleet.peak_periods == (PeakPeriod("morning_peak", frozenset(WEEKDAYS), 420, 570),
                                  PeakPeriod("evening_peak", frozenset(WEEKDAYS), 990, 1095))


# R6: the spare has a drive time from each waiting spot to every stop where a Bus E leg starts, and each
# is the drive along Bus E's road (02): to T02 24, home from it 22, to K10 23, T02 to K10 4 + 2 + 1.
def test_r6_the_spare_can_reach_every_bus_e_start_from_each_spot():
    fleet = load_fleet()
    assert fleet.drive_minutes == {"kdoj": {"kdoj": 0, "cluster_t02": 24, "kolej_10": 23},
                                   "cluster_t02": {"kdoj": 22, "cluster_t02": 0, "kolej_10": 7}}
    starts = {d.start_stop for d in load_timetable().departures}
    for spot in fleet.bus("S1").waiting_spots:
        assert set(fleet.drive_minutes[spot.stop]) == starts


# --- The class schedule ---

# (baseline, peak multiplier, weekend) from the brief; KDOJ, KLG, KDSE, T02, T08 and N24 as before.
NUMBERS = {
    OUT: {"kdoj": (3, 6, 2), "klg": (2, 5, 1), "kdse_boys": (2, 5, 1), "kdse": (2, 5, 1),
          "pku": (1, 3, 1), "ktf_1": (1, 3, 1), "ktf_2": (1, 3, 1), "meranti": (1, 3, 1),
          "ktdi": (1, 1, 1), "n24": (1, 1, 1), "p19": (1, 1, 1), "electrical": (1, 1, 1),
          "ktc_a": (1, 1, 1), "ktc_b": (1, 1, 1), "ktc_c": (1, 1, 1), "ktc_d": (1, 1, 1),
          "cluster_t02": (0, 1, 0), "kolej_9": (0, 1, 0)},
    RET: {"cluster_t06": (2, 5, 0), "cluster_t08": (2, 5, 0), "cluster_t02": (3, 6, 0),
          "ktc_a": (1, 4, 1), "ktc_b": (1, 4, 1), "ktc_c": (1, 4, 1), "ktc_d": (1, 4, 1),
          "electrical": (2, 4, 1), "meranti": (1, 1, 1), "ktf_2": (1, 1, 1), "ktf_1": (1, 1, 1),
          "pku": (1, 1, 1), "kdse": (1, 1, 1), "kdse_boys": (1, 1, 1), "klg": (1, 1, 1),
          "kolej_9": (0, 1, 1), "kolej_10": (0, 1, 1)},
}
MODEL = load_schedule_model()
JALAN_AMAL_AND_CP = {"cp", "jalan_amal_1", "jalan_amal_2"}


# R15: the class-schedule pattern is data: it loads from config/class_schedule.json, with a
# number for every stop and direction where people board (no warnings).
def test_r15_the_class_schedule_has_the_numbers_of_the_brief():
    assert MODEL.warnings == ()
    assert {key: (p.baseline, p.peak_multiplier, p.weekend) for key, p in MODEL.patterns.items()} == {
        (stop, "E", way): numbers for way, stops in NUMBERS.items() for stop, numbers in stops.items()}
    assert all(set(p.windows) == set(WEEKDAYS) for p in MODEL.patterns.values())


# R1, TC192: where people board, per direction: every stop with a number, and CP and Jalan Amal. Nobody
# boards at T06, T08 or K10 going out (a bus there is the bus home), nor at KDOJ going home.
def test_r1_boarding_stops_per_direction():
    assert boarding_stops() == {"E": {OUT: frozenset(NUMBERS[OUT]) | JALAN_AMAL_AND_CP,
                                      RET: frozenset(NUMBERS[RET]) | {"cp"}}}


# TC108: no expected at CP or either Jalan Amal stop, either way, at a peak or not, any day. All three
# are really stops of the route: a stop that is renamed can't quietly start getting a number.
@pytest.mark.parametrize("stop", ["cp", "jalan_amal_1", "jalan_amal_2", "CP", "Jalan_Amal_2"])
@given(direction=st.sampled_from([OUT, RET]),
       when=st.datetimes(min_value=datetime(2026, 1, 1), max_value=datetime(2028, 12, 31)))
def test_tc108_cp_and_jalan_amal_get_no_number(stop, direction, when):
    assert MODEL.expected(stop, "E", direction, when) is None
    assert stop.lower() in STOPS
    assert NO_EXPECTED_STOP_IDS == JALAN_AMAL_AND_CP


# TC192, R15: nobody boards at T06 going out, so a number for it is refused; so are the ring's going home.
@pytest.mark.parametrize(("direction", "stop"), [
    (OUT, "cluster_t06"), (OUT, "cluster_t08"), (OUT, "kolej_10"), (RET, "n24"), (RET, "ktdi"), (RET, "p19")])
def test_tc192_a_number_where_nobody_boards_is_refused(tmp_path, direction, stop):
    data = json.loads(CLASS_SCHEDULE_FILE.read_text())
    data["routes"]["E"][direction]["stops"][stop] = {"baseline": 1, "peak_multiplier": 1, "weekend": 1}
    copy = tmp_path / "class_schedule.json"
    copy.write_text(json.dumps(data))
    with pytest.raises(ScheduleError, match=f"{direction} {stop}"):
        load_schedule_model(copy)


# R1, R10: expected is never negative and never None for a stop, route and direction where
# people board, at any time on any day.
@given(key=st.sampled_from(sorted(MODEL.patterns)),
       when=st.datetimes(min_value=datetime(2026, 1, 1), max_value=datetime(2028, 12, 31)))
def test_r1_r10_property_expected_is_a_whole_number_0_or_more_where_people_board(key, when):
    found = MODEL.expected(*key, when)
    assert isinstance(found, int)
    assert found >= 0


# R1, R10: no stop is at its peak inside Friday's no-service gap, 12:40 up to 14:00 (Friday 25 Dec 2026).
def test_r1_r10_nothing_peaks_inside_fridays_no_service_gap():
    for minute in range(parse_time(FRIDAY_GAP[0]), parse_time(FRIDAY_GAP[1])):
        when = datetime(2026, 12, 25, minute // 60, minute % 60)
        for key, pattern in MODEL.patterns.items():
            assert MODEL.expected(*key, when) == pattern.baseline, (key, when)


# R1: "about 20 people normally wait at KDOJ for Bus E going to the Cluster at 7:45 on a Tuesday"
# (3 x 6 = 18). And after the 8:00 lecture, at 8:55, people wait to go home: at Electrical and KTC A
# (2 x 4 and 1 x 4), and at T06 (2 x 5), where nobody waits at weekends.
def test_r1_a_tuesday_morning():
    assert MODEL.expected("kdoj", "E", OUT, datetime(2026, 12, 22, 7, 45)) == 18
    after = datetime(2026, 12, 22, 8, 55)
    assert [MODEL.expected(stop, "E", RET, after) for stop in ("electrical", "ktc_a", "cluster_t06")] == [8, 4, 10]
    assert MODEL.expected("cluster_t06", "E", RET, datetime(2026, 12, 26, 8, 55)) == 0


# TC105, R10: 40 app signals at KDOJ on a quiet Saturday are flagged against the shipped number; at the
# Tuesday peak they are not.
def test_tc105_forty_signals_at_kdoj_on_a_quiet_saturday_are_flagged():
    flagged = [build_stop_state("kdoj", "E", waiting_app=40, direction=OUT,
                                expected=MODEL.expected("kdoj", "E", OUT, when)).flagged
               for when in (datetime(2026, 12, 26, 10, 0), datetime(2026, 12, 22, 7, 45))]
    assert flagged == [True, False]


# --- The files ---

# R15: every shipped file reads as plain JSON does, key order included.
@pytest.mark.parametrize("path", [TIMETABLE_FILE, ROUTES_FILE, FLEET_FILE, CLASS_SCHEDULE_FILE, STOPS_FILE],
                         ids=lambda p: p.name)
def test_r15_the_shipped_files_read_as_plain_json(path):
    assert json.dumps(read_data_file(path)) == json.dumps(json.loads(path.read_text()))


# --- A bus on the real road ---

EVERY = timedelta(seconds=10)
FLEET = load_fleet()


class Drive:
    """A bus sending its position every 10 seconds, as it drives the real road in straight lines from
    stop to stop. ``noise`` is the GPS error in metres (one standard deviation, each way)."""

    def __init__(self, variant, seed=0, noise=0.0):
        self.road = CAMPUS.road("E", variant)
        self.state = replace(starting_state(FLEET.bus("E1")), path_variant=variant)
        self.tracking, self.now = Tracking(), datetime(2026, 12, 23, 10, 0, tzinfo=CAMPUS_TIME)
        self.random, self.noise = random.Random(seed), noise
        self.end = len(self.road.path) - 1

    def hop(self, index):
        """The stops at position ``index`` of the path and at the next one."""
        return (STOPS[stop] for stop in (self.road.path[index], self.road.path[min(index + 1, self.end)]))

    def send(self, index, share=0.0):
        """One position, ``share`` of the way from position ``index`` of the path to the next."""
        here, there = self.hop(index)
        lat, lng = (a + (b - a) * share + self.random.gauss(0, self.noise / 111_195)
                    for a, b in ((here.lat, there.lat), (here.lng, there.lng)))
        self.now += EVERY
        self.state, self.tracking = receive(
            self.state, self.tracking, Fix("paj_gps", lat, lng, self.now, self.now), CAMPUS)
        return self

    def at(self, *indexes):
        for index in indexes:
            for _ in range(STOP_READINGS):
                self.send(index)
        return self

    def cycle(self, stops_at):
        """The whole path once, stopping for 30 seconds where ``stops_at`` says so and driving past the
        other stops. Yields, per reading: the position it last passed, and whether the direction ORBIT
        gives is right (``None`` when it gives none)."""
        for index in range(self.end):
            for _ in range(3 if stops_at(index) else 0):
                yield index, self.send(index).is_right(index)
            readings = self.road.minutes(index) * 6
            for k in range(readings):
                yield index, self.send(index, k / readings).is_right(index, k / readings)

    def is_right(self, index, share=0.0):
        """Whether the direction is right for a bus really there. Between the first and the last stop
        the two stretches share, either is. Within the next stop's circle (and the noise) the bus may
        already count as there."""
        here, there = self.hop(index)
        to_go = (1 - share) * distance_m(here.lat, here.lng, there.lat, there.lng)
        there_too = to_go <= there.geofence_radius_m + 2 * self.noise
        (_, last_out), (first_home, _) = self.road.stretches[OUT], self.road.stretches[RET]
        fine = set()
        for k in {index, (index + there_too) % self.end}:
            fine |= {OUT} if k < first_home else {OUT, RET} if k <= last_out else {RET}
        return None if self.state.direction is None else self.state.direction in fine

    def eta(self, target, direction=None):
        return arrival_minutes(self.state, CAMPUS, target, direction)

    @property
    def where(self):
        return self.state.position, self.state.path_index, self.state.direction


# TC173, R13: halfway from KTC A to T02 (4 min), T02 is 2 min away and KTC A is not "0 min away": the
# bus is there again on its way home, after T06, T08 and T02: 2 + 1 + 1 + 2 + 4 = 10.
def test_tc173_halfway_from_ktc_a_to_t02():
    bus = Drive(N24).at(0, 16)
    assert (bus.where, bus.eta("ktc_a"), bus.eta("cluster_t02")) == (("ktc_a", 16, OUT), 0, 4)
    bus.send(16, 0.5).send(16, 0.5)
    assert bus.state.at_stop is False
    assert bus.eta("cluster_t02") == pytest.approx(2, abs=0.01)
    assert bus.eta("ktc_a") == pytest.approx(10, abs=0.01)


# TC175, R3, R13: first heard at KTC A: the stop is known, the direction is not, and there are no
# arrival times. Then KTC B: going home. (Then T02 instead: going out.)
@pytest.mark.parametrize(("variant", "at_a", "then", "where"), [
    (N24, 21, 22, ("ktc_b", 22, RET)), (JA, 20, 21, ("ktc_b", 21, RET)), (WEEKEND, 20, 21, ("ktc_b", 21, RET)),
    (N24, 16, 17, ("cluster_t02", 17, OUT)), (WEEKEND, 16, 17, ("kolej_9", 17, OUT))])
def test_tc175_first_heard_at_ktc_a(variant, at_a, then, where):
    bus = Drive(variant).at(at_a)
    assert (bus.where, bus.state.at_stop) == (("ktc_a", None, None), True)
    assert {bus.eta(stop) for stop in STOPS} == {None}
    assert bus.at(then).where == where


# TC192, S4, R13: a student at T06 picks KDOJ: going home. A bus at P19 on its way out is 10 minutes away:
# Electrical, KTC D, C, B, A (5 x 1), T02 (4), T06 (1).
def test_tc192_a_bus_on_its_way_out_comes_to_t06_for_someone_going_home():
    going = FIND("E", "cluster_t06", "kdoj")
    bus = Drive(N24).at(0, 11)
    assert (going, bus.where) == (RET, ("p19", 11, OUT))
    assert bus.eta("cluster_t06", going) == 10


# TC193, R13: an E2 on its way home at KTC A. Its next stops are KTC B, C, D, Electrical, CP: 6 min to
# CP, 18 to KDOJ. It never comes to N24 or Jalan Amal, and a student at N24 who picks KDOJ is direction
# unknown.
def test_tc193_an_e2_going_home_passes_neither_n24_nor_jalan_amal():
    bus = Drive(JA).at(19, 20)
    assert (bus.where, bus.state.next_stop) == (("ktc_a", 20, RET), "ktc_b")
    ahead = ["ktc_b", "ktc_c", "ktc_d", "electrical", "cp", "kdoj"]
    assert [bus.eta(stop, RET) for stop in ahead] == [1, 2, 3, 4, 6, 18]
    for stop in ("n24", "ktdi", "p19", "jalan_amal_1", "jalan_amal_2"):
        assert (bus.eta(stop), bus.eta(stop, RET)) == (None, None)
    assert FIND("E", "n24", "kdoj") is None


# R3, TC177: every path, stop by stop, on the real coordinates: at each stop the right visit of it.
@pytest.mark.parametrize("variant", sorted(PATHS))
def test_r3_every_stop_of_every_path(variant):
    bus, road = Drive(variant), CAMPUS.road("E", variant)
    end = len(road.path) - 1
    for index, stop in enumerate(road.path):
        assert bus.at(index).where == (stop, index % end, road.direction(index % end))


# R3, TC174: a whole drive with GPS noise, stopping at 3 stops in 5 and driving past the rest: the
# direction is right in at least 99 of 100 readings. The wrong ones may only be just after the turn,
# before a second stop on the way home has counted: as far as KTC B. (Chatty's 200 drives of each path:
# 99.3%.) The seeds are fixed, so a red test is a change in the code or the data.
@pytest.mark.parametrize("noise", [10, 25])
@pytest.mark.parametrize("variant", sorted(PATHS))
def test_r3_tc174_a_noisy_drive_past_some_of_the_stops(variant, noise):
    road, seen = CAMPUS.road("E", variant), []
    for seed in range(5):
        bus, dice = Drive(variant, seed, noise), random.Random(seed)
        stops_at = [k == 0 or dice.random() < 0.6 for k in range(len(road.path))]
        seen += bus.cycle(stops_at.__getitem__)
    wrong = [index for index, is_right in seen if is_right is False]
    ktc_b_home = len(road.path) - 1 - 12
    assert road.path[ktc_b_home] == "ktc_b"
    assert set(wrong) <= set(range(road.stretches[OUT][1], ktc_b_home + 1))
    assert len(wrong) <= 0.01 * len(seen)
    assert sum(is_right is None for _, is_right in seen) <= 0.01 * len(seen)


# R3, TC177: a bus that calls at every stop is never given the wrong direction, whatever the noise does.
@settings(max_examples=12, deadline=None)
@given(variant=st.sampled_from(sorted(PATHS)), seed=st.integers(0, 10**6))
def test_r3_a_bus_that_stops_everywhere_is_always_right(variant, seed):
    bus = Drive(variant, seed, noise=10)
    for index, is_right in bus.cycle(lambda _: True):
        assert is_right is not False, index


# --- The timetable's wait and estimate (Block 3 task 3) ---

TIMETABLE = load_timetable()
MONDAY = datetime(2026, 12, 21, tzinfo=CAMPUS_TIME)


def _on(day, clock):
    """A time in the week of Monday 21 Dec 2026."""
    return MONDAY + timedelta(days=WEEK.index(day), minutes=parse_time(clock))


def _bus(day, clock, bus, *indexes):
    """A bus with live GPS that has just been at those positions of its path, the last one now."""
    drive = Drive(TIMETABLE.path_variant(bus, day))
    drive.state = replace(drive.state, bus_id=bus)
    drive.now = _on(day, clock) - EVERY * STOP_READINGS * len(indexes)
    drive.at(*indexes)
    assert (drive.now, drive.state.path_index, drive.state.at_stop) == (_on(day, clock), indexes[-1], True)
    return drive


def _arrival(drive, target, direction):
    found = arrival(drive.state, drive.tracking, TIMETABLE, drive.now, CAMPUS, target, direction)
    assert found is None or (found.approximate, found.due) == (False, None)
    return found and found.minutes


# TC190, R13: the brief's table: the time until its trip leaves, and the drive. E1 is home at 9:52 and leaves at
# 11:00: at 10:00 KLG is 61 min away, not 1; at 11:02, still there, 1. E3 is at the Cluster at 12:56 on a
# Friday, and its next trip leaves at 14:00. The last three are not in the brief: at 15:50 E1 is at T02 for its 16:00
# (its 14:30 was home at 14:52); so is E2 at KDOJ on a Friday for its 14:15, after its 12:15; and at 15:10 E1 is
# at KDOJ, and comes to KTC A with the 16:00 from T02, before its 16:30 from KDOJ.
@pytest.mark.parametrize(("day", "clock", "bus", "at", "target", "direction", "minutes"), [
    ("mon", "06:40", "E1", (0,), "klg", OUT, 21), ("mon", "08:02", "E1", (0,), "klg", OUT, 1),
    ("mon", "08:52", "E1", (0,), "klg", OUT, 9), ("mon", "10:00", "E1", (0,), "klg", OUT, 61),
    ("mon", "11:02", "E1", (0,), "klg", OUT, 1), ("mon", "15:10", "E1", (0,), "klg", OUT, 81),
    ("mon", "07:28", "E1", (19, 20), "ktc_a", RET, 6), ("fri", "13:00", "E3", (19, 20), "ktc_a", RET, 64),
    ("sat", "07:53", "E1", (18,), "ktc_a", RET, 10),
    ("mon", "15:50", "E1", (19, 20), "ktc_a", RET, 14), ("fri", "13:30", "E2", (0,), "klg", OUT, 46),
    ("mon", "15:10", "E1", (0,), "ktc_a", RET, 54)])
def test_tc190_a_parked_bus_on_the_real_timetable(day, clock, bus, at, target, direction, minutes):
    assert _arrival(_bus(day, clock, bus, *at), target, direction) == minutes


# TC190, R13 (Samy's "turn yes", 24 Dec 2026): the wait ahead of a bus on its way out counts too: T02 at 7:28
# for its 7:30, K10 at 7:54 for its 8:00, and T02 at 12:58 on a Friday for its 14:00. Late, it doesn't wait.
@pytest.mark.parametrize(("day", "clock", "bus", "at", "drive_only", "minutes"), [
    ("mon", "07:12", "E1", (0, 8), 20, 22), ("mon", "07:20", "E1", (0, 8), 20, 20),
    ("sat", "07:45", "E1", (0, 10), 12, 18), ("fri", "12:42", "E3", (0, 8), 20, 82)])
def test_tc190_the_wait_at_the_turn_on_the_real_timetable(day, clock, bus, at, drive_only, minutes):
    drive = _bus(day, clock, bus, *at)
    assert (drive.eta("ktc_a", RET), _arrival(drive, "ktc_a", RET)) == (drive_only, minutes)


# TC190, TC204, R13 (Samy, 24 Dec 2026): someone at the start of the bus's next leg is told when it leaves, not when
# it pulls in: T02 at 7:30, and at 14:00 on a Friday; K10 at 8:00. Late, it doesn't wait. On its way out it only
# passes T02. With no trip left from there: no arrival time.
@pytest.mark.parametrize(("day", "clock", "bus", "at", "target", "direction", "drive_only", "minutes"), [
    ("mon", "07:12", "E1", (0, 8), "cluster_t02", RET, 16, 18), ("mon", "07:12", "E1", (0, 8), "cluster_t02", OUT, 12, 12),
    ("mon", "07:20", "E1", (0, 8), "cluster_t02", RET, 16, 16), ("fri", "12:56", "E3", (18, 19), "cluster_t02", RET, 2, 64),
    ("sat", "07:45", "E1", (0, 10), "kolej_10", RET, 9, 15), ("mon", "18:27", "E1", (0, 8), "cluster_t02", RET, 16, None)])
def test_tc190_tc204_when_the_bus_leaves_the_turn(day, clock, bus, at, target, direction, drive_only, minutes):
    drive = _bus(day, clock, bus, *at)
    assert (drive.eta(target, direction), _arrival(drive, target, direction)) == (drive_only, minutes)


# TC204, R13: Monday 18:30, E1 is parked at KDOJ and its last trip is done: no arrival time for any stop.
def test_tc204_after_the_last_trip_on_the_real_timetable():
    drive = _bus("mon", "18:30", "E1", 0)
    assert {_arrival(drive, stop, way) for stop in STOPS for way in (OUT, RET)} == {None}


# TC205, R13: E1 waits at KDOJ for its 11:00, parked 60 m from the pin with 25 m of GPS error, for 7 minutes:
# KLG keeps the wait the whole time. By at_stop alone it seems to have left in most of these waits. (Chatty's
# 200 waits: 178.) The seeds are fixed.
def test_tc205_parked_away_from_the_pin_on_the_real_road():
    seemed_gone = 0
    for seed in range(20):
        dice, drive, kdoj = random.Random(seed), _bus("mon", "10:00", "E1", 0), STOPS["kdoj"]
        out_of_circle = False
        for _ in range(42):
            drive.now += EVERY
            lat, lng = (60 + dice.gauss(0, 25)) / 111_195, dice.gauss(0, 25) / 111_195
            fix = Fix("paj_gps", kdoj.lat + lat, kdoj.lng + lng, drive.now, drive.now)
            drive.state, drive.tracking = receive(drive.state, drive.tracking, fix, CAMPUS)
            to_go = (_on("mon", "11:00") - drive.now) / timedelta(minutes=1)
            assert _arrival(drive, "klg", OUT) == pytest.approx(to_go + 1)
            out_of_circle |= not drive.state.at_stop
        seemed_gone += out_of_circle
    assert seemed_gone >= 10


# TC134, R3, R13, S2: the brief's table with no live position: the place, the time due and the minutes. E5 drives
# past KLG, and doesn't run on a Saturday. At T08 at 7:26 the bus is still on its outbound leg.
@pytest.mark.parametrize(("day", "clock", "bus", "place", "target", "direction", "expected"), [
    ("mon", "06:40", "E1", None, "klg", OUT, ("07:01", 21)),
    ("mon", "07:05", "E1", ("kdse", 3, 1), "kdoj", OUT, ("07:00", 0)),
    ("mon", "07:06", "E1", ("kdse", 3, 2 / 3), "kdoj", OUT, ("08:00", 54)),
    ("mon", "07:10", "E1", ("ktf_2", 6, 1), "cp", OUT, ("07:12", 2)),
    ("mon", "07:10", "E1", ("ktf_2", 6, 1), "ktc_a", RET, ("07:34", 24)),
    ("mon", "07:10", "E1", ("ktf_2", 6, 1), "cluster_t08", RET, ("07:26", 16)),
    ("mon", "07:27", "E1", ("cluster_t08", 19, 0.5), "ktc_a", RET, ("07:34", 7)),
    ("mon", "10:00", "E1", ("kdoj", 0, None), "klg", OUT, ("11:01", 61)),
    ("mon", "15:10", "E1", None, "ktc_a", RET, ("16:04", 54)),
    ("mon", "18:30", "E1", None, "klg", OUT, None),
    ("mon", "07:45", "E5", ("kdse", 3, 1), "klg", OUT, None),
    ("fri", "13:00", "E3", ("cluster_t02", 20, None), "ktc_a", RET, ("14:04", 64)),
    ("sat", "10:00", "E5", None, "cp", OUT, None)])
def test_tc134_the_estimate_on_the_real_timetable(day, clock, bus, place, target, direction, expected):
    start = replace(starting_state(FLEET.bus(bus)), path_variant=TIMETABLE.path_variant(bus, day))
    now = _on(day, clock)
    state, tracking = refresh_with_timetable(start, Tracking(), TIMETABLE, now, CAMPUS)
    if place is None:
        assert state == start
    else:
        assert (state.position, state.path_index, state.segment_left) == (*place[:2], pytest.approx(place[2]))
        assert (state.position_source, state.at_stop) == ("timetable", None)
    found = arrival(state, tracking, TIMETABLE, now, CAMPUS, target, direction)
    assert (found and (f"{found.due:%H:%M}", found.minutes, found.approximate)) == (expected and (*expected, True))


# --- How full E1 is on a Monday morning (Block 3 task 4) ---

#: What E1's door counter sends, (boarded, alighted), from the brief: out with the 7:00, home with the 7:30.
DOORS = {"06:59": (20, 0), "07:01": (8, 0), "07:04": (4, 0), "07:05": (13, 0), "07:20": (0, 5), "07:24": (0, 10),
         "07:25": (10, 18), "07:26": (8, 12), "07:29": (12, 0), "07:41": (0, 5), "07:53": (0, 27), "07:59": (12, 0)}


def _where(now):
    """E1 by the timetable, 6:55 to 8:05: the position it last passed, and the share of the way to the next."""
    road, minutes = CAMPUS.road("E", N24), (now - _on("mon", "07:00")) / timedelta(minutes=1)
    for start, end, leaves in ((0, 20, 0), (20, 34, 30), (0, 20, 60)):
        for index in range(start, end):
            share = (minutes - leaves - road.drive(start, index)) / road.minutes(index)
            if 0 <= share < 1:
                return index, share
    return (20 if 28 <= minutes < 30 else 0), 0.0


def _morning(doors, start="06:55", dead_from="09:00", no_gps=("09:00", "09:00"), taps=(), has_counter=True):
    """E1's Monday from ``start`` to 8:05, as ORBIT hears it: a position every 10 seconds, the doors 20 seconds after
    the minute, a sign of life every minute until the counter is ``dead_from``, and the ``taps``, ``(clock, who, level)``.
    Gives what the record says from each moment it changes: ``{"07:01:20": (28, "door_counter", None)}``, the last being
    the counter's fault and since when."""
    bus = replace(FLEET.bus("E1"), has_door_counter=has_counter)
    drive, loads = Drive(N24), starting_loads(bus)
    drive.now, says, before = _on("mon", start) - EVERY, {}, None
    quiet, dead = [_on("mon", clock) for clock in no_gps], _on("mon", dead_from)
    doors = {_on("mon", clock) + 2 * EVERY: people for clock, people in doors.items()}
    while drive.now < _on("mon", "08:05"):
        if quiet[0] <= drive.now + EVERY < quiet[1]:
            drive.now += EVERY
        else:
            drive.send(*_where(drive.now + EVERY))
        now = drive.now
        state, tracking = refresh_with_timetable(drive.state, drive.tracking, TIMETABLE, now, CAMPUS)
        state, loads = refresh_load(state, tracking, loads, now)
        people = doors.get(now, (0, 0) if now.second == 40 else None)
        if people is not None and now < dead:
            state, tracking, loads = receive_count(state, tracking, loads, DoorCount(*people, now, now), TIMETABLE, CAMPUS)
        for clock, who, level in taps:
            tap = Tap(level, now, now)
            if _on("mon", clock) == now and who == "driver":
                state, tracking, loads = receive_driver_tap(state, tracking, loads, tap, CAMPUS)
            elif _on("mon", clock) == now:
                state, tracking, loads = receive_rider_tap(state, tracking, loads, who, tap, CAMPUS)
        drive.state, drive.tracking, since = state, tracking, state.counter_fault_since
        now_says = (state.load, state.load_source, since and f"{state.counter_fault} since {since:%H:%M:%S}")
        if now_says != before:
            says[f"{now:%H:%M:%S}"] = before = now_says
    return says


def _counted(loads):
    return {clock: (load, "door_counter", None) for clock, load in loads.items()}


NOTHING_YET = {"06:55:00": (None, None, None)}
UP_TO_KDSE = NOTHING_YET | _counted({"06:55:40": 0, "06:59:20": 20, "07:01:20": 28, "07:04:20": 32, "07:05:20": 45})


# TC130, R2: the brief's table. The bus is full at KDSE; the sum goes on through T06, where the direction turns; at KDOJ it
# starts again: 0, not -2, and 12, not 10.
def test_tc130_e1s_monday_by_the_door_counter():
    assert _morning(DOORS) == UP_TO_KDSE | _counted(
        {"07:20:20": 40, "07:24:20": 30, "07:25:20": 22, "07:26:20": 18, "07:29:20": 30, "07:41:20": 25,
         "07:52:40": 0, "07:59:20": 12})


# R2: ORBIT starts at 7:10: the counter's sum means nothing until the bus is back at KDOJ.
def test_r2_orbit_starts_while_the_bus_is_on_the_road():
    assert _morning(DOORS, start="07:10") == {"07:10:00": (None, None, None)} | _counted({"07:52:40": 0, "07:59:20": 12})


# R2: 6 people on at KDOJ at 7:54, no GPS from 7:55 to 7:58, 12 more at 7:59: 6 the whole time, then 18.
def test_r2_gps_drops_while_the_bus_stands_at_kdoj():
    says = _morning(DOORS | {"07:54": (6, 0)}, no_gps=("07:55", "07:58"))
    assert list(says.items())[-3:] == list(_counted({"07:52:40": 0, "07:54:20": 6, "07:59:20": 18}).items())


# TC163, R2: the counter dies after 7:06 at KDSE: 45 for 3 minutes more, then silent, still so at KDOJ at 7:54 and 8:00.
# The driver taps full at KTC A at 7:20: that is the load until the bus turns at T06.
def test_tc163_the_counter_dies_on_the_way():
    silent = "silent since 07:05:40"
    assert _morning(DOORS, dead_from="07:06") == UP_TO_KDSE | {"07:08:40": (None, None, silent)}
    assert _morning(DOORS, dead_from="07:06", taps=[("07:20", "driver", "full")]) == UP_TO_KDSE | {
        "07:08:40": (None, None, silent), "07:20:00": (45, "driver_tap", silent), "07:25:00": (None, None, silent)}


# TC163, R2: 60 people "get off" at PKU at 7:08. The counter works again at KDOJ: 0, and 12 at 7:59.
def test_tc163_an_impossible_number_on_the_way():
    assert _morning(DOORS | {"07:08": (0, 60)}) == UP_TO_KDSE | {
        "07:08:20": (None, None, "impossible since 07:08:20")} | _counted({"07:52:40": 0, "07:59:20": 12})


# TC163, R2: the counter is dead all day: no load at 6:55 and 7:00, silent once the bus is at KLG, and never 0.
def test_tc163_the_counter_is_dead_all_day():
    assert _morning(DOORS, dead_from="06:00") == NOTHING_YET | {"07:01:00": (None, None, "silent since 06:55:00")}


# TC130, R2, D1: a bus with no counter: the brief's table of taps. The driver's half beats rider A's full; both have run out
# after 7:16; then the fuller one of two riders, the middle one of three, and nothing once the bus turns at T06.
def test_tc130_e1s_monday_by_taps():
    taps = [("07:03", "A", "full"), ("07:06", "driver", "half"), ("07:17", "A", "half"), ("07:18", "B", "full"),
            ("07:19", "C", "full")]
    assert _morning(DOORS, has_counter=False, taps=taps) == NOTHING_YET | {
        "07:03:00": (45, "rider_taps", None), "07:06:00": (22, "driver_tap", None), "07:16:10": (None, None, None),
        "07:17:00": (22, "rider_taps", None), "07:18:00": (45, "rider_taps", None), "07:25:00": (None, None, None)}


# --- When a bus has left a stop (Block 3 task 5) ---

class Run:
    """A bus on the real road on one day, from ``start``, and all that ORBIT hears of it: a position every ``every``
    seconds, in straight lines at 30 km/h; the door counter's sign of life at 40 seconds past each minute; and
    what ``door`` and ``tap`` say, there and then. ``phase`` moves the positions by that many seconds. Each reported departure is kept with when it was reported.

    ``gps`` and ``counter`` switch the two off and on; ``off_pin`` parks the bus that many metres north of the pin
    while it stands; ``noise`` is the GPS error in metres."""

    def __init__(self, start, bus="E1", day="mon", at=0, every=10, phase=0, has_counter=True, noise=0.0, seed=0):
        self.midnight, self.seconds = _on(day, "00:00"), 60 * parse_time(start)
        self.road = CAMPUS.road("E", TIMETABLE.path_variant(bus, day))
        record = replace(FLEET.bus(bus), has_door_counter=has_counter)
        self.state = replace(starting_state(record), path_variant=TIMETABLE.path_variant(bus, day))
        self.tracking, self.loads, self.watch = Tracking(), starting_loads(record), Watch()
        self.place, self.every, self.phase, self.noise, self.dice = at, every, phase, noise, random.Random(seed)
        self.gps = self.counter = True
        self.off_pin, self.reports = 0, []

    @property
    def now(self):
        return self.midnight + timedelta(seconds=self.seconds)

    def _look(self):
        self.state, self.tracking, self.loads, self.watch, reports = departures(
            self.state, self.tracking, self.loads, self.watch, TIMETABLE, self.now, CAMPUS)
        self.reports += [(self.now, facts) for facts in reports]

    def _send(self, lat, lng):
        lat, lng = (degrees + self.dice.gauss(0, self.noise) / 111_195 for degrees in (lat, lng))
        self.state, self.tracking = receive(
            self.state, self.tracking, Fix("paj_gps", lat, lng, self.now, self.now), CAMPUS)

    def _pass(self, seconds, here, there):
        """That many seconds go by, on the way from one point to another."""
        began, end = self.seconds, self.seconds + seconds
        while self.seconds < end:
            self.seconds = min(end, *(self.seconds + every - (self.seconds - phase) % every
                                      for every, phase in ((self.every, self.phase), (60, 40))))
            share = (self.seconds - began) / seconds
            if self.gps and self.seconds % self.every == self.phase:
                self._send(*(a + (b - a) * share for a, b in zip(here, there, strict=True)))
            self.state, self.tracking = refresh_with_timetable(
                self.state, self.tracking, TIMETABLE, self.now, CAMPUS)
            self.state, self.loads = refresh_load(self.state, self.tracking, self.loads, self.now)
            self._look()
            if self.seconds % 60 == 40:
                self.door(0, 0)

    def _point(self, place):
        stop = CAMPUS.stops[self.road.path[place % (len(self.road.path) - 1)]]
        return stop.lat, stop.lng

    def stand(self, until):
        """Wait here until the clock says ``until``; a number is that many seconds."""
        lat, lng = self._point(self.place)
        here = lat + self.off_pin / 111_195, lng
        self._pass(until if isinstance(until, int) else _seconds(until) - self.seconds, here, here)
        return self

    def drive(self, to, by=None):
        """Drive to position ``to`` of the path, past the stops between; there ``by`` that time, or at 30 km/h."""
        hops = [(self._point(k), self._point(k + 1)) for k in range(self.place, to)]
        metres = [distance_m(*a, *b) for a, b in hops]
        whole = sum(metres) / 30 * 3.6 if by is None else _seconds(by) - self.seconds
        for (here, there), length in zip(hops, metres, strict=True):
            self._pass(whole * length / sum(metres), here, there)
        self.place = to
        return self

    def door(self, on, off):
        """The doors close: that many got on and off."""
        if self.counter:
            self.state, self.tracking, self.loads = receive_count(
                self.state, self.tracking, self.loads, DoorCount(on, off, self.now, self.now), TIMETABLE, CAMPUS)
            self._look()
        return self

    def tap(self, level):
        """The driver taps how full the bus is."""
        self.state, self.tracking, self.loads = receive_driver_tap(
            self.state, self.tracking, self.loads, Tap(level, self.now, self.now), CAMPUS)
        return self

    def hears(self, **what):
        """From now on: ``gps`` or ``counter`` is heard, or not; ``off_pin``; or it is at another ``place`` of the path."""
        vars(self).update(what)
        return self

    @property
    def left(self):
        """What was reported: ``("klg", "0700-outbound", True, 12)``, the stop, the trip, full, and got on."""
        assert all(facts.departed_at <= heard for heard, facts in self.reports)
        return [(f.stop_id, f.departure_id.split("-", 2)[2], f.left_full, f.boarded) for _, f in self.reports]

    @property
    def trips(self):
        return [report[:2] for report in self.left]

    @property
    def when(self):
        return [f"{facts.departed_at:%H:%M:%S}" for _, facts in self.reports]


def _seconds(clock):
    minutes, _, seconds = clock.partition("/")
    return 60 * parse_time(minutes) + int(seconds or 0)


def _is_about(found, clock):
    """Whether a time is that one, or one reading later: just after leaving the bus is still in the stop's circle."""
    hours, minutes, seconds = map(int, found.split(":"))
    return 0 <= 3600 * hours + 60 * minutes + seconds - _seconds(clock) <= 10


def _out_on_the_seven_o_clock(run):
    """Row 1 of the brief's table, from 6:45: KDOJ, KLG and KDSE with its doors, to KTF 1."""
    run.stand("06:58").door(30, 0).stand("07:00").drive(1, "07:01").stand("07:01/30").door(12, 0).stand("07:01/40")
    return run.drive(3).stand(20).door(3, 0).stand(10)


# TC191, R2, R3: row 1: E1 leaves KDOJ at 7:00 with 30 on board, takes 12 at KLG and is full: 42 of 45. It drives past
# KDSE (boys) and PKU, full. At KTF 1 ten get off. (The question to the driver comes with task 6.)
def test_r3_r2_a_full_bus_that_drives_past():
    run = _out_on_the_seven_o_clock(Run("06:45")).drive(5).stand(20).door(1, 10).stand(10).drive(6).stand(10)
    trip = "0700-outbound"
    assert run.left == [("kdoj", trip, False, 30), ("klg", trip, True, 12), ("kdse_boys", trip, True, 0),
                        ("kdse", trip, True, 3), ("pku", trip, True, 0), ("ktf_1", trip, False, 1)]
    assert run.reports[0][1].departure_id == "E1-20261221-0700-outbound"
    assert _is_about(run.when[0], "07:00") and _is_about(run.when[1], "07:01/40")


def _waiting(stop, people, clock, day="mon"):
    """The Stop Agent's book for people on the way out who began to wait at one stop at one time."""
    book = new_signal_book(stop, "E", OUT)
    for token in "abcdefgh"[:people]:
        book = add_initial_signal(book, token, _on(day, clock))
    return book


def _told(book, run):
    """The book once it has heard of every departure from its stop."""
    for _, facts in run.reports:
        if (facts.stop_id, facts.direction) == (book.stop_id, book.direction):
            book = record_departure(book, facts)
    return book


# TC191, R5: rows 2 and 3: six students wait at PKU when the full bus drives past: all six are still in the count, and
# a tap is held against this trip. So too with no counter, when the driver taps "full" at KDSE. That the driver
# is then asked whether he left people behind comes later (task 6).
@pytest.mark.parametrize("has_counter", [True, False])
def test_tc191_a_full_bus_drives_past_six_students(has_counter):
    run = Run("06:45", has_counter=has_counter)
    _out_on_the_seven_o_clock(run)
    run = (run if has_counter else run.tap("full")).drive(5)
    assert run.left[-1] == ("pku", "0700-outbound", True, 0)
    book = _told(_waiting("pku", 6, "07:02"), run)
    assert (waiting_count(book), len(book.departures)) == (6, 1)
    book = apply_signal(book, "a", SignalType.STILL_WAITING, _on("mon", "07:06"))
    assert left_behind_by_departure(book) == {"E1-20261221-0700-outbound": 1}


# R3: row 4: E1 comes to KDOJ at 9:51 and parks 60 m from the pin, with readings up to 90 m from it, until 11:00: it
# has left once, at 11:00, on the 11:00.
def test_r3_parked_an_hour_away_from_the_pin():
    run = Run("09:40", at=30).drive(34, "09:51").hears(off_pin=60, noise=12)
    assert run.stand("11:00").left[4:] == []
    run.drive(35)
    assert (run.left[4:], run.when[4:]) == ([("kdoj", "1100-outbound", False, 0)], ["11:00:00"])


# R3: row 5: out on the 7:00, round the Cluster, and home from T02 at 7:30: who gets on at T06 and T08 goes home, so they
# are the 7:30's, though the bus is there before it.
def test_r3_round_the_cluster():
    run = Run("06:55").stand("07:00").drive(17, "07:24").stand(20)
    for place in (18, 19, 20):
        run.drive(place).stand(20)
    run.stand("07:30").drive(21, "07:34").stand(20).drive(22).stand(20)
    assert run.trips[-5:] == [("cluster_t02", "0700-outbound"), ("cluster_t06", "0730-return"),
                              ("cluster_t08", "0730-return"), ("cluster_t02", "0730-return"), ("ktc_a", "0730-return")]
    assert _is_about(run.when[-2], "07:30")


# R3: rows 6 and 7: Friday. After E2's 12:15 no trip home comes next, so T06 and T08 get no report; E3's 12:30 is
# followed by the 14:00 from T02.
@pytest.mark.parametrize(("bus", "leaves", "expected"), [
    ("E2", "12:15", []), ("E3", "12:30", [("cluster_t06", "1400-return"), ("cluster_t08", "1400-return")])])
def test_r3_the_cluster_on_a_friday(bus, leaves, expected):
    run = Run(leaves, bus, "fri").stand(60)
    turn = run.road.path.index("cluster_t02")
    for place in range(turn, turn + 4):
        run.drive(place).stand(20)
    left_t02 = run.trips.index(("cluster_t02", f"{leaves.replace(':', '')}-outbound"))
    assert run.trips[left_t02 + 1:] == expected


# R3: row 8: Saturday: E1 leaves K10, the turn, at 8:00: on the trip home.
def test_r3_k10_on_a_saturday():
    run = Run("07:50", day="sat", at=17).drive(18).stand("08:00").drive(19).stand(20)
    assert run.road.path[18] == "kolej_10"
    assert run.trips[-1] == ("kolej_10", "0800-return")


# R3, R2: row 9: E1 drives empty from KDOJ at 15:33 to T02, for the 16:00 from there. On the way it is on no trip. It
# leaves T02 with 20 people, and ORBIT knows within a minute.
def test_r3_empty_to_t02_for_the_evening_trip():
    run = Run("14:50", at=33).drive(34).hears(place=0).stand("15:33").drive(17).stand("15:59").door(20, 0).stand("16:00")
    assert run.left == []
    run.hears(place=20).drive(21, "16:03")
    assert run.left == [("cluster_t02", "1600-return", False, 20)]
    heard, facts = run.reports[0]
    assert _on("mon", "16:00") <= facts.departed_at <= heard <= _on("mon", "16:01")


# R3: row 10: E1's next trip from KDOJ is the 11:00: leaving at 10:20 it is empty; from 10:50 to 11:30 it is on that
# trip; after that the 12:00 is nearer, and still too far away.
@pytest.mark.parametrize(("leaves", "trips"), [
    ("10:20", []), ("10:51", ["1100-outbound"]), ("11:29", ["1100-outbound"]), ("11:31", [])])
def test_r3_which_trip_a_bus_leaves_kdoj_on(leaves, trips):
    run = Run("10:10").stand(leaves).drive(1).stand(20)
    assert [trip for stop, trip in run.trips if stop == "kdoj"] == trips


# R3: row 11: the 7:00 leaves at 7:28 and is stuck at KLG until 7:58: still the 7:00.
def test_r3_a_late_bus_keeps_its_trip():
    run = Run("06:50").stand("07:28").drive(1).stand("07:58").drive(2)
    assert run.trips == [("kdoj", "0700-outbound"), ("klg", "0700-outbound")]


# R3: row 12: E5 drives past KLG, KDSE (boys) and KDSE without calling there: no report for them.
def test_r3_e5_calls_at_kdoj_and_pku_only():
    run = Run("07:30", "E5").stand("07:40").drive(4).stand(20).drive(5).stand(20)
    assert run.trips == [("kdoj", "0740-outbound"), ("pku", "0740-outbound")]


# R2: row 13: full from 42 of 45; and at 38 when the driver taps "full".
@pytest.mark.parametrize(("people", "level", "full"), [(41, None, False), (42, None, True), (38, "full", True)])
def test_r2_full_from_42(people, level, full):
    run = Run("06:45").stand("06:59").door(people, 0)
    run = (run.tap(level) if level else run).stand("07:00").drive(1).stand(20)
    assert run.left == [("kdoj", "0700-outbound", full, people)]


# R2, D1: row 14: with no counter the driver's tap at a stop is for that stop alone: full, don't know, not full.
def test_r2_a_tap_is_for_the_stop_it_was_made_at():
    run = Run("06:45", has_counter=False).stand("06:59").tap("full").stand("07:00").drive(1).stand(40).drive(5)
    run = run.stand(20).tap("half").stand(20).drive(6).stand(20)
    full = {stop: full for stop, _, full, _ in run.left}
    assert [full[stop] for stop in ("kdoj", "klg", "ktf_1")] == [True, None, False]


# R2: row 15: the counter says 0 at 6:58 and dies; 30 people get on. "Don't know", never "had room", also for the load.
def test_r2_a_counter_that_died_just_before():
    run = Run("06:45").stand("06:58").door(0, 0).hears(counter=False).stand("07:00").drive(1, "07:01").stand(5)
    assert (run.left, run.state.load, run.state.left_full) == ([("kdoj", "0700-outbound", None, None)], None, None)


# TC166, R3: row 16: no live position from 6:56 to 7:06 while the 7:00 leaves: nothing is reported, and the five students
# waiting at KDOJ are still waiting. That the app then says live tracking is off comes later.
def test_tc166_no_live_position_no_departure():
    run = Run("06:45").stand("06:56").hears(gps=False).stand("07:00").drive(1, "07:01").stand(40)
    run.drive(3, "07:05").stand("07:06").hears(gps=True).drive(5).stand(30).drive(6)
    assert not {"kdoj", "klg", "kdse_boys", "kdse"} & {stop for stop, _ in run.trips}
    assert waiting_count(_told(_waiting("kdoj", 5, "06:50"), run)) == 5


# R3, R2: row 17: a reading every 15 seconds; the bus passes KTF 1 between two of them, on its way from PKU to KTF 2: KTF 1 is
# reported with the time worked out from the travel times. Nobody got on.
def test_r3_a_stop_passed_between_two_readings():
    run = Run("06:45", every=15, phase=13).stand("07:00").drive(4).stand("07:06").drive(6, "07:06/40").stand(30)
    passed = run.trips.index(("ktf_1", "0700-outbound"))
    assert (run.left[passed][3], run.when[passed]) == (0, "07:06:20")


# --- Where the door counter's sum starts (Block 3 task 5) ---

def _comes_home(quiet_from=None, no_gps_from=None):
    """E1 on its way home on the 9:30: 20 people on board, counted since KDOJ at 9:00; at KDOJ at 9:51."""
    run = Run("08:50", at=33).drive(34).hears(place=0).stand("08:59").door(20, 0).stand("09:00")
    run.drive(1, "09:03").hears(gps=no_gps_from is None).drive(17, "09:25").drive(20).stand("09:30")
    if quiet_from:
        run.drive(28, quiet_from).hears(counter=False)
    return run.drive(34, "09:51")


# R2: rows 1 and 2: ORBIT sees the bus come to KDOJ at 9:51. When it hears the counter within 3 minutes the sum starts at 0;
# when it first hears it at 9:57, some may have got on uncounted.
@pytest.mark.parametrize(("wakes", "loads"), [("09:51", (0, 25)), ("09:53", (0, 25)), ("09:57", (None, None))])
def test_r2_the_bus_is_seen_coming_to_kdoj(wakes, loads):
    run = Run("09:40", at=30).hears(counter=False).drive(34, "09:51").stand(wakes).hears(counter=True).door(0, 20)
    assert run.stand(60).state.load == loads[0]
    assert run.stand("10:55").door(25, 0).stand(60).state.load == loads[1]


# R2: row 3: ORBIT starts again at 10:58 with 15 people on board whom nobody counts any more; 20 more get on.
def test_r2_orbit_starts_again_at_kdoj():
    assert Run("10:58").stand(30).door(20, 0).stand(30).state.load is None


# R2: rows 4 and 5: in the morning the bus is empty until its first trip, at 7:00: a counter that wakes before that starts
# at 0, one that wakes at 7:01 doesn't.
@pytest.mark.parametrize(("wakes", "load"), [("06:50", 30), ("07:01", None)])
def test_r2_the_first_trip_of_the_day(wakes, load):
    run = Run("06:45").hears(counter=False).stand(wakes).hears(counter=True)
    assert run.stand(60).door(30, 0).stand(10).state.load == load


# R2: rows 6 and 7: no GPS from 9:04 to 9:58, so nobody sees the bus come home. The counter kept talking: the sum goes on, 20
# off and 25 on. If it was quiet from 9:40 as well, nobody knows what happened at the doors.
@pytest.mark.parametrize(("quiet_from", "load"), [(None, 25), ("09:40", None)])
def test_r2_no_gps_on_the_way_to_kdoj(quiet_from, load):
    run = _comes_home(quiet_from, no_gps_from="09:03").stand(20).door(0, 20).stand("09:58")
    run.hears(gps=True, counter=True).stand("10:55").door(25, 0).stand(60)
    assert run.state.load == load


# R2: row 8: the bus is switched off while it waits at KDOJ, GPS and counter: that is one stay, and the sum goes on.
def test_r2_switched_off_while_it_waits_at_kdoj():
    run = _comes_home().stand(20).door(0, 20).stand("09:55").hears(gps=False, counter=False).stand("10:50")
    assert run.hears(gps=True, counter=True).stand("10:55").door(25, 0).stand(60).state.load == 25


# --- A whole day (Block 3 task 5) ---

def _whole_day(bus, day, seed):
    """One bus's whole day by the real timetable, on the real road, with 10 m of GPS error: 25 to 36 km/h, it stands at
    3 stops in 5 and drives past the rest, and comes home or drives empty between its trips. Gives the drive as ORBIT
    saw it, and what really happened: ``(stop, trip, when it left, got on, full)``."""
    dice = random.Random(seed)
    legs = [leg for leg in TIMETABLE.on(day) if leg.bus_id == bus]
    run = Run("06:40", bus, day, noise=10, seed=seed)
    path, end, truth, load = run.road.path, len(run.road.path) - 1, [], 0

    def go(to):
        run.drive(to, _clock(run.seconds + _metres(run.road, run.place, to) / dice.uniform(7, 10)))

    def leave(trip, seconds, on=0, off=0):
        nonlocal load
        off, on = min(off, load), min(on, 45 - load + min(off, load))
        load += on - off
        run.stand(seconds - 5)
        if on or off:
            run.door(on, off)
        run.stand(5)
        note(trip, on)

    def note(trip, on=0):
        if trip and path[run.place % end] in run.road.calls_at:
            truth.append((path[run.place % end], trip, run.seconds, on, load >= 42))

    def trip_of(leg):
        return f"{leg.at // 60:02}{leg.at % 60:02}-{leg.direction}"

    for number, leg in enumerate(legs):
        before = legs[number - 1] if number else None
        start = leg.start + end * (run.place > leg.start) if run.place % end != leg.start else run.place
        round_the_cluster = before is not None and before.direction == OUT and 0 < start - run.place <= 2
        while run.place < start:                # empty to the trip's start; or from T08 to T02, on the trip home already
            if round_the_cluster:
                leave(trip_of(leg), 30, dice.choice([0, 5, 15]), 45)
            elif load:
                leave(None, 60, 0, load)
            go(run.place + 1)
        waits = max(30, int(60 * leg.at + dice.uniform(0, 60) - run.seconds))
        leave(trip_of(leg), waits, dice.choice([5, 20, 40]), 45 if leg.start in (0, end) else 0)
        last = run.place + leg.end - leg.start
        after = legs[number + 1] if number + 1 < len(legs) else None
        while run.place < last:
            go(run.place + 1)
            if run.place == last:
                break
            trip = trip_of(leg)
            if run.road.direction(run.place % end) != leg.direction:
                trip = trip_of(after) if after and after.start > run.place % end else None
            if path[run.place % end] in run.road.calls_at and dice.random() < 0.6:
                leave(trip, dice.randrange(20, 45), dice.choice([0, 3, 8, 15]) if trip else 0, dice.choice([0, 2, 5]))
            else:
                note(trip)
        run.hears(place=run.place % end)
    return run.stand(300), truth


def _metres(road, start, to):
    stops = [CAMPUS.stops[road.path[k % (len(road.path) - 1)]] for k in range(start, to + 1)]
    return sum(distance_m(a.lat, a.lng, b.lat, b.lng) for a, b in pairwise(stops))


def _clock(seconds):
    return f"{int(seconds) // 3600:02}:{int(seconds) // 60 % 60:02}/{int(seconds) % 60}"


# R3, R2: a whole day on the real road and timetable, compared with what the bus really did: every departure is found,
# once, in order, on the right trip, none is made up, and how many got on and whether it was full are right. E1's
# Monday has 19 trips; E3's Friday the long wait round the prayers; E1's Saturday turns at K10.
@pytest.mark.parametrize(("bus", "day"), [("E1", "mon"), ("E3", "fri"), ("E1", "sat")])
def test_r3_r2_a_whole_day(bus, day):
    run, truth = _whole_day(bus, day, seed=1)
    assert run.left == [(stop, trip, full, on) for stop, trip, _, on, full in truth]
    late = [(heard - run.midnight).total_seconds() - left for (heard, _), (_, _, left, _, _) in zip(run.reports, truth, strict=True)]
    off_by = [(facts.departed_at - run.midnight).total_seconds() - left
              for (_, facts), (_, _, left, _, _) in zip(run.reports, truth, strict=True)]
    assert min(late) > 0 and max(late) <= 180
    assert -15 <= min(off_by) and max(off_by) <= 15
