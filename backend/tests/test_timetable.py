"""Tests for the timetable file and its loader (Block 2 Tasks 5 and 5b; R15, S2, TC137, R13).

The shipped file, config/timetable.json, is checked against module 07 in test_shipped_data.py.
Here the loader's checks are exercised on the small network: on files written to a temporary
folder, and on copies of its timetable, changed one thing at a time.
"""

import json
import re
from dataclasses import FrozenInstanceError, replace

import pytest

from route_map.campus_graph import build_graph, load_paths
from route_map.timetable import (
    DIRECTIONS,
    Departure,
    Timetable,
    TimetableError,
    empty_run,
    format_time,
    load_timetable,
    parse_time,
)
from small_network import ROUTES_FILE, TIMETABLE_FILE, small

# The small, frozen network in place of config/ (tests/small_network.py).
build_graph, load_paths, load_timetable = small(build_graph), small(load_paths), small(load_timetable)

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri")
# The small timetable's two Jalan Amal buses: when they leave KDOJ on a weekday (07, v22).
LEAVES_KDOJ = {"E2": "7:10 8:10 9:10 · 11:15 12:15 13:15* 14:15 · 16:45 17:45",
               "E4": "7:30 8:30 9:30 · 11:45 12:45* 13:45* 14:45 · 17:15 18:15"}
# The travel times a via_n24 outbound leg and the loop after it use (placeholders).
N24_OUT_AND_LOOP = ("kdoj->klg 3, klg->kdse 3, kdse->cp 6, cp->n24 4, n24->ktc 3, "
                    "ktc->cluster_t02 4, cluster_t02->cluster_t08 3, cluster_t08->cluster_t02 3")


def _sheet(row):
    """A sheet's row as "HH:MM" times."""
    times = [t for t in row.split() if t != "·"]
    return [f"{int(t.rstrip('*').split(':')[0]):02d}:{t.rstrip('*').split(':')[1]}" for t in times]


def _hhmm(legs):
    return [format_time(d.at) for d in legs]


OUT = dict(direction="outbound", start=0, start_stop="kdoj", end=7, end_stop="cluster_t08")
BACK = dict(direction="return", start=8, start_stop="cluster_t02", end=14, end_stop="kdoj")


def _run(at, leg=None, variant="via_n24", days="weekday", **changes):
    return {"days": days, "path_variant": variant, **(leg or OUT), **changes, "at": at}


def _write(tmp_path, runs, no_service=None, buses=None):
    data = {
        "effective_from": "2027-03-01",
        "service_days": {"weekday": list(WEEKDAYS), "weekday_not_friday": list(WEEKDAYS[:4]),
                         "weekend": ["sat", "sun"]},
        "buses": buses or {"E1": {"corridor_id": "E", "runs": runs}},
    }
    if no_service is not None:
        data["no_service"] = no_service
    path = tmp_path / "timetable.json"
    path.write_text(json.dumps(data))
    return path


def _problems(path, routes=None):
    """The problems the loader lists, one a line; every line starts with the file's name, left
    out here."""
    with pytest.raises(TimetableError) as caught:
        load_timetable(path, routes) if routes else load_timetable(path)
    lines = str(caught.value).splitlines()
    assert all(line.startswith(f"{path.name}: ") for line in lines)
    return [line.removeprefix(f"{path.name}: ") for line in lines]


# --- Swap the file and the legs follow (data, not code) ---

# R15: another file, other legs, no code change.
def test_r15_swap_the_file_and_the_legs_follow(tmp_path):
    t = load_timetable(_write(tmp_path, [_run(["06:00", "07:00"]), _run(["06:30"], BACK),
                                         _run(["08:00"], days="weekend")]))
    assert t.effective_from == "2027-03-01"
    assert [(d.start_stop, format_time(d.at), d.end_stop, format_time(d.arrives_at))
            for d in t.on("tue")] == [("kdoj", "06:00", "cluster_t08", "06:26"),
                                      ("cluster_t02", "06:30", "kdoj", "06:53"),
                                      ("kdoj", "07:00", "cluster_t08", "07:26")]
    assert _hhmm(t.on("sun")) == ["08:00"]
    assert t.no_service == ()


# --- The drive between two legs ---

# R13: the drive from where one leg ended to the next visit to a stop, along the path and
# round the cycle: T08 -> T02 the 3-min loop; KDOJ -> T02 the outbound time (23 / 24);
# already there is 0; T08 -> KDOJ the loop and the way home; CP on the way home -> T02 round
# through KDOJ (12 + 23).
@pytest.mark.parametrize(("variant", "end", "stop", "minutes"), [
    ("via_n24", 7, "cluster_t02", 3), ("via_n24", 14, "cluster_t02", 23),
    ("via_jalan_amal", 14, "cluster_t02", 24), ("via_n24", 14, "kdoj", 0),
    ("via_n24", 0, "kdoj", 0), ("via_n24", 7, "kdoj", 26), ("via_n24", 11, "cluster_t02", 35),
    ("weekend_k9_10_via_n24", 6, "kolej_9_10", 0), ("weekend_k9_10_via_n24", 9, "kolej_9_10", 35),
])
def test_r13_empty_run_along_the_cycle(variant, end, stop, minutes):
    assert empty_run(build_graph("E"), load_paths("E")[variant], end, stop) == minutes


# R13: a path that is not a cycle never gets back to a stop behind the bus (whichever way
# its first and last stop names sort: a ... d and z ... x).
def test_r13_empty_run_on_an_open_path(tmp_path):
    routes = _four_stop_routes(tmp_path)
    g, paths = build_graph("E", routes), load_paths("E", routes)
    assert empty_run(g, paths["p"], 1, "c") == 2
    assert empty_run(g, paths["p"], 3, "b") is None
    assert empty_run(g, paths["q"], 2, "y") is None


def _four_stop_routes(tmp_path):
    routes = tmp_path / "routes.json"
    hops = [("a", "b", 1), ("b", "c", 2), ("c", "d", 4), ("z", "y", 1), ("y", "x", 1)]
    routes.write_text(json.dumps({"E": {
        "edges": [{"from": u, "to": v, "minutes": m} for u, v, m in hops],
        "paths": {"p": ["a", "b", "c", "d"], "q": ["z", "y", "x"]},
        "directions": {"p": {"outbound": [0, 3]}, "q": {"outbound": [0, 2]}}}}))
    return routes


# --- The loader's checks ---

# R15, direction of travel (point 2): every leg's start and end lie inside its own direction's
# stretch (the routes file's `directions`). A leg that crosses the turn is a real mistake
# and refuses the file, whichever way it says it runs.
@pytest.mark.parametrize(("variant", "direction", "start", "end", "stretch"), [
    ("via_n24", "outbound", 0, 8, "0 to 7"),          # KDOJ -> T02 on the way home
    ("via_n24", "outbound", 0, 14, "0 to 7"),         # the whole cycle
    ("via_n24", "return", 0, 14, "7 to 14"),
    ("via_n24", "return", 6, 14, "7 to 14"),          # from T02 on the way out
    ("via_jalan_amal", "return", 6, 9, "7 to 14"),    # T02 outbound to KTC going home
    ("weekend_k9_10_via_n24", "outbound", 5, 7, "0 to 6"),   # KTC -> K9/10 -> KTC
    ("weekend_k9_10_via_n24", "return", 5, 12, "6 to 12"),
])
def test_direction_a_leg_that_crosses_the_turn_is_refused(tmp_path, variant, direction, start, end,
                                                          stretch):
    stops = load_paths("E")[variant]
    leg = dict(direction=direction, start=start, start_stop=stops[start], end=end, end_stop=stops[end])
    assert _problems(_write(tmp_path, [_run(["07:00"], leg, variant=variant)])) == [
        f"E1 run 1 ({variant} {start}->{end}): the leg crosses the turn: {variant} runs {direction} "
        f"only from position {stretch}"]


# R15, direction of travel: a leg exactly on its stretch, at either end, loads; both legs hold
# the stop where the bus turns (T08 on a weekday, K9/10 at weekends).
@pytest.mark.parametrize(("variant", "direction", "start", "end"), [
    ("via_n24", "outbound", 0, 7), ("via_n24", "return", 8, 14), ("via_n24", "outbound", 3, 4),
    ("via_n24", "return", 7, 14),          # from T08: in the return stretch too (Samy, 19 Dec 2026)
    ("weekend_k9_10_via_n24", "outbound", 0, 6), ("weekend_k9_10_via_n24", "return", 6, 12),
])
def test_direction_a_leg_inside_its_stretch_loads(tmp_path, variant, direction, start, end):
    stops = load_paths("E")[variant]
    leg = dict(direction=direction, start=start, start_stop=stops[start], end=end, end_stop=stops[end])
    d = load_timetable(_write(tmp_path, [_run(["07:00"], leg, variant=variant)])).departures[0]
    assert (d.direction, d.start, d.end) == (direction, start, end)


# R15, direction of travel: a path whose routes-file entry has no stretch for a leg's direction
# (an open path that only runs one way) refuses that leg.
def test_direction_a_leg_on_a_path_that_never_runs_that_way_is_refused(tmp_path):
    routes = _four_stop_routes(tmp_path)
    leg = dict(direction="return", start=0, start_stop="a", end=3, end_stop="d")
    assert _problems(_write(tmp_path, [_run(["07:00"], leg, variant="p")]), routes) == [
        "E1 run 1 (p 0->3): p never runs return"]


# TC158: the timetable's words and the route map's are one tuple (a departure carries one of them).
def test_direction_the_timetable_uses_the_route_maps_words():
    from route_map.campus_graph import DIRECTIONS as ROUTE_MAP_DIRECTIONS
    assert DIRECTIONS is ROUTE_MAP_DIRECTIONS == ("outbound", "return")


# R15: every path_variant must be a path in the routes file.
def test_r15_an_unknown_path_variant_is_refused(tmp_path):
    assert _problems(_write(tmp_path, [_run(["07:00"], variant="via_moon")])) == [
        "E1 run 1 (via_moon 0->7): via_moon is not a Bus E path in the routes file"]


# R15: start and end must be real positions on the path, start before end: 0 -> 7 and
# 8 -> 14 on a 15-stop cycle are fine; a start of -1, an end of 15, a leg that ends where
# it starts or goes backwards is refused. (Direction of travel: each leg now runs in its
# own direction's stretch, so 8 -> 14 and 13 -> 14 are `return`; 0 -> 14, which crosses the
# turn, is refused in the test after this one.)
@pytest.mark.parametrize(("start", "end", "ok"), [
    (0, 7, True), (8, 14, True), (13, 14, True), (-1, 7, False),
    (8, 15, False), (0, 99, False), (7, 7, False), (8, 7, False),
])
def test_r15_start_and_end_must_be_a_stretch_of_road(tmp_path, start, end, ok):
    path_stops = load_paths("E")["via_n24"]
    leg = dict(direction="outbound" if start < 8 else "return", start=start, end=end,
               start_stop=path_stops[start % 15], end_stop=path_stops[end % 15])
    path = _write(tmp_path, [_run(["07:00"], leg)])
    if ok:
        d = load_timetable(path).departures[0]
        assert (d.start, d.end) == (start, end)
    else:
        assert _problems(path) == [
            f"E1 run 1 (via_n24 {start}->{end}): positions {start} -> {end} are not a stretch of road "
            f"on a path of 15 stops"]


# R15: start_stop and end_stop must name the stops at those positions (8 is T02, 7 is T08).
@pytest.mark.parametrize(("changes", "problem"), [
    ({"start_stop": "kdoj"}, "position 8 is cluster_t02, not kdoj"),
    ({"end_stop": "cluster_t08"}, "position 14 is kdoj, not cluster_t08"),
])
def test_r15_stop_names_must_match_the_positions(tmp_path, changes, problem):
    assert _problems(_write(tmp_path, [_run(["07:00"], BACK, **changes)])) == [
        f"E1 run 1 (via_n24 8->14): {problem}"]


# S2: a bus can't start or end where it doesn't stop: an E5 (KDOJ-only) leg from KLG, or one
# ending at KDSE, is refused.
@pytest.mark.parametrize(("leg", "stop"), [
    (dict(start=1, start_stop="klg", end=7, end_stop="cluster_t08"), "klg"),
    (dict(direction="return", start=8, start_stop="cluster_t02", end=12, end_stop="kdse"), "kdse"),
])
def test_s2_a_kdoj_only_bus_cannot_start_or_end_where_it_does_not_stop(tmp_path, leg, stop):
    path = _write(tmp_path, [_run(["07:00"], dict(OUT, **leg), variant="via_n24_kdoj_only")])
    assert _problems(path) == [
        f"E1 run 1 (via_n24_kdoj_only {leg['start']}->{leg['end']}): the bus does not call at {stop}"]


# R15: a leg runs outbound or return; anything else is refused.
def test_r15_direction_must_be_outbound_or_return(tmp_path):
    assert DIRECTIONS == ("outbound", "return")
    assert _problems(_write(tmp_path, [_run(["07:00"], direction="inbound")])) == [
        "E1 run 1 (via_n24 0->7): direction 'inbound' is not one of outbound, return"]


# R15: a run's times are in time order; a repeat or a step back is refused.
@pytest.mark.parametrize("times", [["08:00", "07:00"], ["07:00", "07:00"]])
def test_r15_times_must_be_in_time_order(tmp_path, times):
    assert f"E1 run 1 (via_n24 0->7): times are not in time order: {times}" in _problems(
        _write(tmp_path, [_run(times)]))


# R15: a leg should not start before the previous leg has ended plus the 3-min T08 -> T02
# loop: out at 07:00, at T08 07:26, so T02 at 07:29 fits and 07:28 is one minute short. The
# timetable wins (Samy, 17 Dec 2026): the file loads, with a warning naming the bus, both
# legs, the shortfall and every travel time the drive used.
def test_r15_an_overlap_that_fails_by_one_minute(tmp_path):
    assert load_timetable(_write(tmp_path, [_run(["07:00"]), _run(["07:29"], BACK)])).warnings == ()
    t = load_timetable(_write(tmp_path, [_run(["07:00"]), _run(["07:28"], BACK)]))
    assert _hhmm(t.departures) == ["07:00", "07:28"]
    assert t.warnings == (
        "E1 leaves cluster_t02 at 07:28, 1 min short: its 07:00 leg from kdoj reaches cluster_t08 "
        f"at 07:26, then 3 min to cluster_t02 (07:29); travel times used: {N24_OUT_AND_LOOP} "
        "(mon, tue, wed, thu, fri)",)


# R15: an evening that starts at T02 after a leg home: the empty run KDOJ -> T02 is the
# outbound time to the first T02 (23 min), not round the loop: home 15:23, T02 15:46. The
# warning lists the leg home and the empty run, segment by segment.
@pytest.mark.parametrize(("at", "ok"), [("15:46", True), ("15:45", False)])
def test_r15_the_empty_run_to_the_cluster_must_fit(tmp_path, at, ok):
    t = load_timetable(_write(tmp_path, [_run(["15:00"], BACK), _run([at], BACK)]))
    assert _hhmm(t.departures) == ["15:00", at]
    if ok:
        assert t.warnings == ()
    else:
        assert t.warnings == (
            "E1 leaves cluster_t02 at 15:45, 1 min short: its 15:00 leg from cluster_t02 reaches "
            "kdoj at 15:23, then 23 min to cluster_t02 (15:46); travel times used: "
            "cluster_t02->ktc 4, ktc->n24 3, n24->cp 4, cp->kdse 6, kdse->klg 3, klg->kdoj 3, "
            "kdoj->klg 3, klg->kdse 3, kdse->cp 6, cp->n24 4, n24->ktc 3, ktc->cluster_t02 4 "
            "(mon, tue, wed, thu, fri)",)


# R15: the shortfall is minutes, whatever the clock says: out at 00:00 (at T08 00:26), then
# T02 at 00:01 is 28 minutes short (00:29).
def test_r15_the_shortfall_is_counted_in_minutes(tmp_path):
    (warning,) = load_timetable(_write(tmp_path, [_run(["00:00"]), _run(["00:01"], BACK)])).warnings
    assert warning.startswith("E1 leaves cluster_t02 at 00:01, 28 min short: ")


# R15: two outbound legs in a row: the bus must get home first (T08 -> T02 -> KDOJ, 26 min):
# at T08 07:26, so KDOJ 07:52 fits and 07:51 is one minute short.
def test_r15_two_outbound_legs_need_the_drive_home_between(tmp_path):
    assert load_timetable(_write(tmp_path, [_run(["07:00", "07:52"])])).warnings == ()
    (warning,) = load_timetable(_write(tmp_path, [_run(["07:00", "07:51"])])).warnings
    assert warning.startswith(
        "E1 leaves kdoj at 07:51, 1 min short: its 07:00 leg from kdoj reaches cluster_t08 at "
        f"07:26, then 26 min to kdoj (07:52); travel times used: {N24_OUT_AND_LOOP}, cluster_t02->ktc 4,")


# R15: the shortfall is found across runs, on the days both run, against the leg just
# before it that day (Friday has no 07:30 leg, so its 07:31 follows the 07:00 and fits).
def test_r15_overlaps_are_found_across_runs_on_the_days_both_run(tmp_path):
    runs = [_run(["07:00"]), _run(["07:30"], BACK, days="weekday_not_friday"), _run(["07:31"], BACK)]
    (warning,) = load_timetable(_write(tmp_path, runs)).warnings
    assert warning.startswith(
        "E1 leaves cluster_t02 at 07:31, 45 min short: its 07:30 leg from cluster_t02 reaches kdoj "
        "at 07:53, then 23 min to cluster_t02 (08:16); travel times used: cluster_t02->ktc 4,")
    assert warning.endswith("ktc->cluster_t02 4 (mon, tue, wed, thu)")


# R15: the timetable wins over guessed travel times (Samy, 17 Dec 2026): one more minute on
# a Jalan Amal segment (CP -> Jalan Amal 4 -> 5, a test copy of routes.json) puts every E2 and
# E4 "leaves KDOJ" -> "leaves Cluster T02" pair one minute short. UTM's file still loads, with
# one warning per pair naming the segment, and nothing else is flagged.
def test_r15_a_longer_travel_time_warns_and_the_official_timetable_still_loads(tmp_path):
    routes = json.loads(ROUTES_FILE.read_text())
    (edge,) = [e for e in routes["E"]["edges"] if (e["from"], e["to"]) == ("cp", "jalan_amal_1")]
    edge["minutes"] += 1
    longer = tmp_path / "routes.json"
    longer.write_text(json.dumps(routes))
    t = load_timetable(TIMETABLE_FILE, longer)
    assert len(t.departures) == 114
    pairs = [re.match(r"(E\d) leaves cluster_t02 at (\S+), 1 min short: its (\S+) leg from kdoj ", w)
             for w in t.warnings]
    assert all(pairs)
    assert sorted((m[1], m[3]) for m in pairs) == sorted(
        (bus, out) for bus in ("E2", "E4") for out in _sheet(LEAVES_KDOJ[bus]))
    assert all(parse_time(m[2]) - parse_time(m[3]) == 30 for m in pairs)
    assert all("cp->jalan_amal_1 5," in w for w in t.warnings)
    assert (
        "E2 leaves cluster_t02 at 18:15, 1 min short: its 17:45 leg from kdoj reaches cluster_t08 at "
        "18:13, then 3 min to cluster_t02 (18:16); travel times used: kdoj->klg 3, klg->kdse 3, "
        "kdse->cp 6, cp->jalan_amal_1 5, jalan_amal_1->ktc 4, ktc->cluster_t02 4, "
        "cluster_t02->cluster_t08 3, cluster_t08->cluster_t02 3 (mon, tue, wed, thu, fri)") in t.warnings


# R15: two legs of one bus starting at once is a mistake in the file, not a travel-time
# question: refused, on the days both run (still refused however generous the travel times).
def test_r15_a_leg_starting_with_the_previous_leg_is_refused(tmp_path):
    runs = [_run(["07:00"]), _run(["07:00"], BACK, days="weekday_not_friday")]
    assert _problems(_write(tmp_path, runs)) == [
        "E1 has two legs starting at 07:00: from kdoj and from cluster_t02 (mon, tue, wed, thu)"]


# R15: a leg whose path never reaches the next leg's start is refused (an open path, no way
# round): a leg a -> d, then one from b.
def test_r15_a_bus_that_cannot_get_to_its_next_start_is_refused(tmp_path):
    routes = _four_stop_routes(tmp_path)
    leg = dict(direction="outbound", start=0, start_stop="a", end=3, end_stop="d")
    runs = [_run(["07:00"], leg, variant="p"),
            _run(["08:00"], dict(leg, start=1, start_stop="b"), variant="p")]
    assert _problems(_write(tmp_path, runs), routes) == [
        "E1 leaves b at 08:00, but its 07:00 leg from a reaches d at 07:07 and p never gets to b "
        "from there (mon, tue, wed, thu, fri)"]


# R15: two buses leaving together is no clash: legs are per bus.
def test_r15_different_buses_never_clash(tmp_path):
    buses = {b: {"corridor_id": "E", "runs": [_run(["07:00"])]} for b in ("E1", "E2")}
    assert len(load_timetable(_write(tmp_path, [], buses=buses)).departures) == 2


# R15 (07): no leg starts inside a no-service window on a day it runs: 12:40 and 13:59 on a
# Friday are refused; 14:00 (service runs again) and 12:39 are not; a Monday-to-Thursday
# run may leave inside Friday's window.
@pytest.mark.parametrize(("at", "days", "ok"), [
    ("12:39", "weekday", True), ("12:40", "weekday", False), ("13:59", "weekday", False),
    ("14:00", "weekday", True), ("13:00", "weekday_not_friday", True), ("13:00", "weekend", True),
])
def test_r15_no_leg_starts_inside_a_no_service_window(tmp_path, at, days, ok):
    window = [{"days": ["fri"], "from": "12:40", "to": "14:00"}]
    path = _write(tmp_path, [_run([at], BACK, days=days)], no_service=window)
    if ok:
        assert _hhmm(load_timetable(path).departures) == [at]
    else:
        assert _problems(path) == [
            f"E1 leaves cluster_t02 at {at} on ['fri'], inside the no-service window 12:40-14:00"]


# R15: a no-service window must end after it starts.
@pytest.mark.parametrize("to", ["12:40", "12:00"])
def test_r15_a_no_service_window_must_end_after_it_starts(tmp_path, to):
    window = [{"days": ["fri"], "from": "12:40", "to": to}]
    assert _problems(_write(tmp_path, [], no_service=window)) == [
        "no_service window 1: 'from' is not before 'to'"]


# R15: days are named mon ... sun, in service_days and in no-service windows; a run names
# one of the service_days.
def test_r15_days_must_be_real_days(tmp_path):
    path = _write(tmp_path, [_run(["07:00"], days="holidays")],
                  no_service=[{"days": ["fri", "friday"], "from": "12:40", "to": "14:00"}])
    data = json.loads(path.read_text())
    data["service_days"]["weekend"] = ["sat", "sunday"]
    path.write_text(json.dumps(data))
    week = "mon, tue, wed, thu, fri, sat, sun"
    assert _problems(path) == [
        f"service_days weekend: ['sunday'] are not days ({week})",
        f"no_service window 1: ['friday'] are not days ({week})",
        "E1 run 1 (via_n24 0->7): days 'holidays' is not in service_days",
    ]


# R15: the loader lists every problem in the file, not just the first, and loads nothing.
def test_r15_every_problem_is_listed(tmp_path):
    runs = [_run(["07:00"], days="holidays"), _run(["07:00"], variant="via_moon"),
            _run(["07:00"], end=15), _run(["07:00"], BACK, start_stop="cp"),
            _run(["07:00"], dict(OUT, start=1, start_stop="klg"), variant="via_n24_kdoj_only"),
            _run(["07:00"], direction="up"), _run(["08:00", "07:10"]), _run(["07:10"], BACK)]
    assert _problems(_write(tmp_path, runs)) == [
        "E1 run 1 (via_n24 0->7): days 'holidays' is not in service_days",
        "E1 run 2 (via_moon 0->7): via_moon is not a Bus E path in the routes file",
        "E1 run 3 (via_n24 0->15): positions 0 -> 15 are not a stretch of road on a path of 15 stops",
        "E1 run 4 (via_n24 8->14): position 8 is cluster_t02, not cp",
        "E1 run 5 (via_n24_kdoj_only 1->7): the bus does not call at klg",
        "E1 run 6 (via_n24 0->7): direction 'up' is not one of outbound, return",
        "E1 run 7 (via_n24 0->7): times are not in time order: ['08:00', '07:10']",
        "E1 has two legs starting at 07:10: from kdoj and from cluster_t02 (mon, tue, wed, thu, fri)",
    ]


# --- Times ---

# R15: times are "HH:MM", 24-hour, as minutes after midnight, and back.
@pytest.mark.parametrize(("text", "minutes"), [
    ("00:00", 0), ("07:05", 425), ("10:30", 630), ("19:45", 1185), ("23:59", 1439),
])
def test_r15_times_are_minutes_after_midnight(text, minutes):
    assert parse_time(text) == minutes
    assert format_time(minutes) == text


# R15: anything else is refused, not guessed at.
@pytest.mark.parametrize("text", ["24:00", "7:00", "07:60", "07:5", "07:005", "0700", "07:00 ", "noon"])
def test_r15_a_time_that_is_not_hh_mm_is_refused(tmp_path, text):
    with pytest.raises(TimetableError, match="is not a time"):
        parse_time(text)
    with pytest.raises(TimetableError, match="is not a time"):
        load_timetable(_write(tmp_path, [_run([text])]))


# --- Mistakes that used to load without a word (Stage 4, decision 8; Samy, 22 Dec 2026) ---

SECTIONS = "effective_from, service_days, buses, no_service, notes"
RUN_FIELDS = "days, path_variant, direction, start, start_stop, end, end_stop, at, note"


def _small():
    return json.loads(TIMETABLE_FILE.read_text())


def _save(tmp_path, data):
    path = tmp_path / "timetable.json"
    path.write_text(json.dumps(data))
    return path


# R15: Stage 4's own case. E1 leaves KDOJ at 12:45 every weekday, Friday included. Spelt right,
# no_service refuses it; misspelt, the file used to load and the Friday rule was gone.
def test_r15_a_misspelt_no_service_does_not_drop_the_friday_rule(tmp_path):
    data = _small()
    data["buses"]["E1"]["runs"][0]["at"] = ["07:00", "12:45"]
    assert _problems(_save(tmp_path, data)) == [
        "E1 leaves kdoj at 12:45 on ['fri'], inside the no-service window 12:40-14:00"]
    data["no_servce"] = data.pop("no_service")
    assert _problems(_save(tmp_path, data)) == [f"'no_servce' is not a section ({SECTIONS})"]


# R15: a misspelt name is refused in every part of the file: the file itself, a bus, a run and
# a no-service window. Each line says where.
def test_r15_a_misspelt_name_is_refused_wherever_it_is(tmp_path):
    data = _small()
    data["Notes"] = data.pop("notes")
    data["buses"]["E2"]["color"] = "blue"
    data["buses"]["E3"]["runs"][1]["nte"] = data["buses"]["E3"]["runs"][1].pop("note")
    data["no_service"][0]["Note"] = "Friday"
    assert _problems(_save(tmp_path, data)) == [
        f"'Notes' is not a section ({SECTIONS})",
        "no_service window 1: 'Note' is not a field (days, from, to, note)",
        "E2: 'color' is not a field (corridor_id, runs, note)",
        f"E3 run 2 (via_n24 0->7): 'nte' is not a field ({RUN_FIELDS})"]


# R15: names starting with _ are for people and 'note' is allowed, in every part of the file;
# they change nothing.
def test_r15_notes_and_names_for_people_are_allowed(tmp_path):
    data = _small()
    for part in (data["buses"]["E1"], data["buses"]["E1"]["runs"][0], data["no_service"][0]):
        part["note"] = part["_todo"] = "for people"
    data["_todo"] = "for people"
    assert load_timetable(_save(tmp_path, data)) == load_timetable()


# R15: a name the file needs and does not have is listed, not a crash, and nothing that
# follows from it is listed as well (no "weekday is not in service_days" for every run).
@pytest.mark.parametrize("section", ["effective_from", "service_days", "buses"])
def test_r15_a_missing_section_is_listed(tmp_path, section):
    data = _small()
    del data[section]
    assert _problems(_save(tmp_path, data)) == [f"no '{section}'"]


# R15: the same inside a bus and a run. The rest of the bus and of the run is still checked.
def test_r15_a_missing_field_is_listed_and_the_rest_still_checked(tmp_path):
    runs = [_run(["7:00"], days="holidays", direction="up"), _run(["07:00"]), _run(["07:00"])]
    del runs[0]["start"]
    del runs[1]["days"], runs[1]["at"]
    del runs[2]["direction"]
    buses = {"E1": {"corridor_id": "E", "runs": runs}, "E2": {"runs": [_run(["8:00"])]},
             "E3": {"corridor_id": "E"}}
    assert _problems(_write(tmp_path, [], buses=buses)) == [
        "E1 run 1: no 'start'",
        "E1 run 1: days 'holidays' is not in service_days",
        "E1 run 1: direction 'up' is not one of outbound, return",
        "E1 run 1: '7:00' is not a time (HH:MM, 00:00 to 23:59)",
        "E1 run 2 (via_n24 0->7): no 'days'",
        "E1 run 2 (via_n24 0->7): no 'at'",
        "E1 run 3 (via_n24 0->7): no 'direction'",
        "E2: no 'corridor_id'",
        "E2 run 1 (via_n24 0->7): '8:00' is not a time (HH:MM, 00:00 to 23:59)",
        "E3: no 'runs'"]


# R15: the run is named by its place in the list even when what it runs can't be shown.
@pytest.mark.parametrize("field", ["path_variant", "start", "end"])
def test_r15_a_run_without_its_path_or_positions_is_named_by_number(tmp_path, field):
    runs = [_run(["07:00"]), _run(["08:00"], BACK)]
    del runs[1][field]
    assert _problems(_write(tmp_path, runs)) == [f"E1 run 2: no '{field}'"]


# R15: a no-service window with a missing or misspelt field is refused; what it does have is
# still checked, and windows are counted from 1.
def test_r15_a_no_service_window_needs_its_fields(tmp_path):
    windows = [{"days": ["fri"], "from": "12:40", "to": "14:00"},
               {"dayz": ["fri"], "from": "12:40", "to": "14:0"}, {"days": ["friday"], "to": "2pm"},
               {"days": ["fri"], "from": "12:40"}]
    assert _problems(_write(tmp_path, [_run(["07:00"])], no_service=windows)) == [
        "no_service window 2: 'dayz' is not a field (days, from, to, note)",
        "no_service window 2: no 'days'",
        "no_service window 2: '14:0' is not a time (HH:MM, 00:00 to 23:59)",
        "no_service window 3: no 'from'",
        "no_service window 3: ['friday'] are not days (mon, tue, wed, thu, fri, sat, sun)",
        "no_service window 3: '2pm' is not a time (HH:MM, 00:00 to 23:59)",
        "no_service window 4: no 'to'"]


# R15: an empty list of days is refused, in a no-service window and in a set of days. Before, the first
# dropped the Friday rule and the second every trip that uses the set, without a word.
@pytest.mark.parametrize("days", [[], None])
def test_r15_an_empty_list_of_days_is_refused(tmp_path, days):
    data = _small()
    data["no_service"][0]["days"] = days
    data["service_days"]["weekend"] = days
    assert _problems(_save(tmp_path, data)) == [
        "service_days weekend: no days (the list is empty)",
        "no_service window 1: no days (the list is empty)"]


# R15: a bus on a route the routes file does not have is listed with everything else.
def test_r15_a_bus_on_an_unknown_route_is_refused(tmp_path):
    data = _small()
    data["buses"]["E1"]["corridor_id"] = "F"
    data["buses"]["E2"]["runs"][0]["at"] = ["7:10"]
    assert _problems(_save(tmp_path, data)) == [
        "E1: corridor_id 'F' is not a route in the routes file",
        "E2 run 1 (via_jalan_amal 0->7): '7:10' is not a time (HH:MM, 00:00 to 23:59)"]


# R15: a bus listed twice is refused. Before, the last list won: here E1 would lose its leg.
def test_r15_a_bus_listed_twice_is_refused(tmp_path):
    path = _write(tmp_path, [_run(["07:00"])])
    once = path.read_text()
    twice = once.replace('"buses": {', '"buses": {"E1": {"corridor_id": "E", "runs": []}, ')
    assert twice != once
    path.write_text(twice)
    assert _problems(path) == ["buses 'E1' is listed more than once"]


# R15: a run with no times is refused. Before, its trips just vanished (106 legs, not 114).
@pytest.mark.parametrize("times", [[], None])
def test_r15_a_run_with_no_times_is_refused(tmp_path, times):
    data = _small()
    data["buses"]["E1"]["runs"][0]["at"] = times
    assert _problems(_save(tmp_path, data)) == ["E1 run 1 (via_n24 0->7): no times ('at' is empty)"]


# R15: Stage 4's own case: two mistakes in one file give two lines, each saying where. Before,
# the bad time stopped the check and did not say which bus it was on.
def test_r15_two_mistakes_give_two_lines(tmp_path):
    data = _small()
    data["buses"]["E1"]["runs"][0]["at"][0] = "7:00"
    data["buses"]["E2"]["runs"][0]["direction"] = "outbond"
    assert _problems(_save(tmp_path, data)) == [
        "E1 run 1 (via_n24 0->7): '7:00' is not a time (HH:MM, 00:00 to 23:59)",
        "E2 run 1 (via_jalan_amal 0->7): direction 'outbond' is not one of outbound, return"]


# R15: two mistakes in one run give two lines too: both stop names, and the turn.
def test_r15_every_mistake_in_a_run_is_listed(tmp_path):
    run = _run(["07:00"], dict(OUT, start_stop="klg", end=8, end_stop="cp"))
    assert _problems(_write(tmp_path, [run])) == [
        "E1 run 1 (via_n24 0->8): position 0 is kdoj, not klg",
        "E1 run 1 (via_n24 0->8): position 8 is cluster_t02, not cp",
        "E1 run 1 (via_n24 0->8): the leg crosses the turn: via_n24 runs outbound only from "
        "position 0 to 7"]


# R13, R15: a bad routes file stops the timetable, whatever is wrong in it.
def test_r13_a_bad_routes_file_stops_the_timetable(tmp_path):
    routes = json.loads(ROUTES_FILE.read_text())
    routes["E"]["edges"][0]["minutes"] = -3
    bad = tmp_path / "routes.json"
    bad.write_text(json.dumps(routes))
    with pytest.raises(ValueError, match="^routes.json: route E: segment 1 .*: minutes -3 is not"):
        load_timetable(routes_file=bad)


# --- The loaded values can't be changed by accident ---

# no requirement: kills `frozen=True -> False` on the dataclasses; a loaded timetable is read-only
def test_loaded_values_are_frozen():
    t = load_timetable()
    d = t.departures[0]
    leg = Departure("E9", "E", "via_n24", "outbound", 0, "kdoj", 7, "cluster_t08", 1, 2, frozenset())
    for obj, field in [(t, "effective_from"), (d, "at"), (t.no_service[0], "start"), (leg, "days")]:
        with pytest.raises(FrozenInstanceError):
            setattr(obj, field, None)
    assert isinstance(t, Timetable)


# R3: two paths in one day are never picked between silently.
def test_r3_two_paths_in_a_day_are_refused():
    timetable = load_timetable()
    legs = [d for d in timetable.on("mon") if d.bus_id == "E1"]
    mixed = replace(timetable, departures=(*legs, replace(legs[0], path_variant="via_jalan_amal")))
    with pytest.raises(ValueError) as caught:
        mixed.path_variant("E1", "mon")
    assert str(caught.value) == "E1 runs more than one path on mon: via_jalan_amal, via_n24"
