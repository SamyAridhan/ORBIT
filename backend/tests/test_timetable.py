"""Tests for the timetable file and its loader (Block 2 Task 5; R15, S2).

The shipped file, config/timetable.json, holds the Oct 2026 driver sheets as module 07
gives them. The expected values here are written out from 07, independently of the file.
The loader's checks are exercised on small files written to a temporary folder (gate timing check: docstring only, not to be merged).
"""

import json
from dataclasses import FrozenInstanceError

import pytest

from route_map.timetable import (
    TIMETABLE_FILE,
    WEEK,
    Departure,
    NoService,
    Timetable,
    TimetableError,
    format_time,
    load_timetable,
    parse_time,
)

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri")
PATH_OF = {   # 07: which bus runs which path; E5 / E6 on their KDOJ-only variants
    "E1": "via_n24", "E3": "via_n24", "E5": "via_n24_kdoj_only",
    "E2": "via_jalan_amal", "E4": "via_jalan_amal", "E6": "via_jalan_amal_kdoj_only",
}
CYCLE = {"via_n24": 52, "via_n24_kdoj_only": 52, "via_jalan_amal": 54,   # placeholders
         "via_jalan_amal_kdoj_only": 54, "weekend_k9_10_via_n24": 46}
# 07, Monday to Thursday, every departure from KDOJ: morning peak (hourly 7:00-9:30; E5 / E6
# out after 8:40 / 8:50, then E5 10:00 and 11:00, E6 10:30), midday (hourly to 14:45),
# the two stated evening departures, and E6's 19:45.
MON_FROM_KDOJ = {
    "E1": ["07:00", "08:00", "09:00", "11:00", "12:00", "13:00", "14:00"],
    "E2": ["07:10", "08:10", "09:10", "11:15", "12:15", "13:15", "14:15"],
    "E3": ["07:20", "08:20", "09:20", "11:30", "12:30", "13:30", "14:30"],
    "E4": ["07:30", "08:30", "09:30", "11:45", "12:45", "13:45", "14:45"],
    "E5": ["07:40", "08:40", "10:00", "11:00", "15:15"],
    "E6": ["07:50", "08:50", "10:30", "15:00", "19:45"],
}
FRIDAY_GAP = ("12:40", "14:00")


def _hhmm(departures):
    return [format_time(d.at) for d in departures]


def _run(at, variant="via_n24", start=0, stop="kdoj", days="weekday"):
    return {"days": days, "path_variant": variant, "start": start, "start_stop": stop, "at": at}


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


def _problems(path):
    with pytest.raises(TimetableError) as caught:
        load_timetable(path)
    return str(caught.value).splitlines()


# --- The shipped file: the Oct 2026 sheets (07) ---

# R15: the timetable is data: it loads from config/timetable.json and says which semester.
def test_r15_the_shipped_timetable_loads():
    t = load_timetable()
    assert TIMETABLE_FILE.name == "timetable.json"
    assert t.effective_from == "2026-10-12"
    assert len(t.departures) == 46
    assert [len(t.on(day)) for day in WEEK] == [40, 40, 40, 40, 35, 6, 6]


# R15: Monday to Thursday, every departure from KDOJ is the 07 pattern, nothing more.
@pytest.mark.parametrize("day", WEEKDAYS[:4])
def test_r15_weekday_departures_from_kdoj_are_07s(day):
    t = load_timetable()
    for bus, times in MON_FROM_KDOJ.items():
        assert _hhmm(d for d in t.on(day) if d.bus_id == bus and d.start == 0) == times


# R15: E6's night trips from CP (07: 'from CP (FABU) 22:00, 23:00') start at CP on the way
# home (index 11); CP 20:00 and KDOJ 20:15 are not loaded (they clash with 19:45's cycle).
def test_r15_e6_night_trips_from_cp():
    t = load_timetable()
    from_cp = [d for d in t.on("mon") if d.bus_id == "E6" and d.start != 0]
    assert [(format_time(d.at), d.start, format_time(d.back_at)) for d in from_cp] == [
        ("22:00", 11, "22:12"), ("23:00", 11, "23:12")]
    assert "20:15" not in _hhmm(d for d in t.on("mon") if d.bus_id == "E6")


# R15 (07): E1 / E3 / E5 run via N24, E2 / E4 / E6 via Jalan Amal, every weekday departure;
# E5 and E6 on the KDOJ-only variants of those roads.
def test_r15_which_bus_runs_which_path():
    for day in WEEKDAYS:
        for d in load_timetable().on(day):
            assert d.path_variant == PATH_OF[d.bus_id]
            assert d.corridor_id == "E"


# R15: each departure is back at the end of its path one cycle later (52 / 54 / 46 min with
# today's placeholders, or the rest of the cycle from where it starts).
def test_r15_back_at_is_the_departure_plus_its_cycle():
    for d in load_timetable().departures:
        if d.start == 0:
            assert d.back_at == d.at + CYCLE[d.path_variant]


# R15 (07): Friday, no service 12:40-14:00 on all routes: no Friday departure falls in it.
def test_r15_no_friday_departure_falls_in_the_prayer_gap():
    gap = [parse_time(t) for t in FRIDAY_GAP]
    friday = load_timetable().on("fri")
    assert friday
    assert [d for d in friday if gap[0] <= d.at < gap[1]] == []
    monday = {(d.bus_id, d.at) for d in load_timetable().on("mon")}
    assert {(d.bus_id, d.at) for d in friday} == {
        (b, t) for b, t in monday if not gap[0] <= t < gap[1]}
    assert load_timetable().no_service == (NoService(frozenset({"fri"}), 760, 840),)


# R15 (07): at weekends only E1 runs, KDOJ -> K9/10 via CP - N24 - KTC; no E2 rows (its
# weekend sheet is missing).
@pytest.mark.parametrize("day", ["sat", "sun"])
def test_r15_weekend_is_e1_to_k9_10_only(day):
    weekend = load_timetable().on(day)
    assert {d.bus_id for d in weekend} == {"E1"}
    assert {d.path_variant for d in weekend} == {"weekend_k9_10_via_n24"}
    assert _hhmm(weekend) == ["07:30", "09:00", "11:00", "13:00", "15:00", "17:00"]
    assert all(d.back_at == d.at + 46 for d in weekend)


# R15: departures come in time order, ties by bus (E1 and E5 both leave at 11:00).
def test_r15_departures_are_in_time_order():
    t = load_timetable()
    assert [d.at for d in t.departures] == sorted(d.at for d in t.departures)
    assert [d.bus_id for d in t.on("mon") if d.at == parse_time("11:00")] == ["E1", "E5"]


# --- Swap the file and the departures follow (data, not code) ---

# R15: another file, other departures, no code change.
def test_r15_swap_the_file_and_the_departures_follow(tmp_path):
    t = load_timetable(_write(tmp_path, [_run(["06:00", "07:00"]), _run(["08:00"], days="weekend")]))
    assert t.effective_from == "2027-03-01"
    assert [(d.bus_id, format_time(d.at), format_time(d.back_at)) for d in t.on("tue")] == [
        ("E1", "06:00", "06:52"), ("E1", "07:00", "07:52")]
    assert _hhmm(t.on("sun")) == ["08:00"]
    assert t.no_service == ()


# --- The loader's checks ---

# R15: every path_variant must be a path in the routes file.
def test_r15_an_unknown_path_variant_is_refused(tmp_path):
    assert _problems(_write(tmp_path, [_run(["07:00"], variant="via_moon")])) == [
        "E1 via_moon from 0: via_moon is not a Bus E path in the routes file"]


# R15: a start must be a real position on the path with road ahead: 0 to 13 on a 15-stop
# cycle; -1, 14 (the cycle's last stop, nothing left to drive) and past the end are refused.
@pytest.mark.parametrize(("start", "stop", "ok"), [
    (-1, "kdoj", False), (0, "kdoj", True), (8, "cluster_t02", True),
    (13, "klg", True), (14, "kdoj", False), (15, "kdoj", False), (99, "kdoj", False),
])
def test_r15_a_start_must_be_a_position_with_road_ahead(tmp_path, start, stop, ok):
    path = _write(tmp_path, [_run(["07:00"], start=start, stop=stop)])
    if ok:
        assert load_timetable(path).departures[0].start == start
    else:
        assert _problems(path) == [
            f"E1 via_n24 from {start}: no road ahead of position {start} on a path of 15 stops"]


# R15: start_stop must name the stop at that position (11 is CP, not KDOJ; 0 is KDOJ, not CP).
@pytest.mark.parametrize(("start", "stop", "there"), [(11, "kdoj", "cp"), (0, "cp", "kdoj")])
def test_r15_start_stop_must_match_the_position(tmp_path, start, stop, there):
    assert _problems(_write(tmp_path, [_run(["07:00"], start=start, stop=stop)])) == [
        f"E1 via_n24 from {start}: position {start} is {there}, not {stop}"]


# R15: the checks hold on any routes file, an even-length path included: on a 4-stop path
# a start may be 0 to 2, and a departure from 0 drives all three hops.
@pytest.mark.parametrize(("start", "stop", "ok"), [(2, "c", True), (3, "d", False), (4, "d", False)])
def test_r15_start_and_cycle_on_a_four_stop_path(tmp_path, start, stop, ok):
    routes = tmp_path / "routes.json"
    hops = [("a", "b", 1), ("b", "c", 2), ("c", "d", 4)]
    routes.write_text(json.dumps({"E": {
        "edges": [{"from": u, "to": v, "minutes": m} for u, v, m in hops],
        "paths": {"p": ["a", "b", "c", "d"]}}}))
    path = _write(tmp_path, [_run(["07:00"], variant="p", stop="a"),
                             _run(["08:00"], variant="p", start=start, stop=stop)])
    if ok:
        t = load_timetable(path, routes)
        assert [(d.start, d.back_at - d.at) for d in t.departures] == [(0, 7), (2, 4)]
    else:
        with pytest.raises(TimetableError) as caught:
            load_timetable(path, routes)
        assert str(caught.value) == (
            f"E1 p from {start}: no road ahead of position {start} on a path of 4 stops")


# S2: a bus can't start where it doesn't stop: an E5 (KDOJ-only) from KLG is refused.
def test_s2_a_kdoj_only_bus_cannot_start_at_klg(tmp_path):
    path = _write(tmp_path, [_run(["07:00"], variant="via_n24_kdoj_only", start=1, stop="klg")])
    assert _problems(path) == ["E1 via_n24_kdoj_only from 1: the bus does not call at klg"]


# R15: a run's times are in time order; a repeat or a step back is refused.
@pytest.mark.parametrize("times", [["08:00", "07:00"], ["07:00", "07:00"]])
def test_r15_times_must_be_in_time_order(tmp_path, times):
    assert f"E1 via_n24 from 0: times are not in time order: {times}" in _problems(
        _write(tmp_path, [_run(times)]))


# R15: a bus can't leave before its previous departure is back: via N24 the cycle is 52
# min, so 07:52 after 07:00 is fine and 07:51 is refused, on every day both run.
def test_r15_a_bus_never_leaves_before_its_cycle_is_back(tmp_path):
    assert len(load_timetable(_write(tmp_path, [_run(["07:00", "07:52"])])).departures) == 2
    assert _problems(_write(tmp_path, [_run(["07:00", "07:51"])])) == [
        "E1 leaves at 07:51 (mon, tue, wed, thu, fri) before its 07:00 departure is back at 07:52"]


# R15: the clash is found across runs, on the days both run; a departure from part-way
# round the cycle is back sooner (CP on the way home, index 11, is 12 min from KDOJ).
def test_r15_cycle_clashes_are_found_across_runs(tmp_path):
    runs = [_run(["07:00"]), _run(["07:30"], days="weekday_not_friday"),
            _run(["09:00"], start=11, stop="cp"), _run(["09:12"])]
    assert _problems(_write(tmp_path, runs)) == [
        "E1 leaves at 07:30 (mon, tue, wed, thu) before its 07:00 departure is back at 07:52"]


# R15: two buses leaving together is no clash: a cycle is per bus.
def test_r15_different_buses_never_clash(tmp_path):
    buses = {b: {"corridor_id": "E", "runs": [_run(["07:00"])]} for b in ("E1", "E2")}
    assert len(load_timetable(_write(tmp_path, [], buses=buses)).departures) == 2


# R15: 07's E6 night times as stated clash with the full-cycle model (the clash in the
# report for Samy): CP 20:00 and KDOJ 20:15 both leave before 19:45 is back (20:39). The
# short CP trip between them (back 20:12) must not hide the second clash.
def test_r15_e6_night_as_07_states_it_clashes(tmp_path):
    runs = [_run(["19:45", "20:15"], variant="via_jalan_amal_kdoj_only"),
            _run(["20:00"], variant="via_jalan_amal_kdoj_only", start=11, stop="cp")]
    week = "(mon, tue, wed, thu, fri)"
    assert _problems(_write(tmp_path, runs)) == [
        f"E1 leaves at 20:00 {week} before its 19:45 departure is back at 20:39",
        f"E1 leaves at 20:15 {week} before its 19:45 departure is back at 20:39",
    ]


# R15 (07): no departure inside a no-service window on a day it runs: 12:40 and 13:59 on a
# Friday are refused; 14:00 (service runs again) and 12:39 are not; a Monday-to-Thursday
# run may leave inside Friday's window.
@pytest.mark.parametrize(("at", "days", "ok"), [
    ("12:39", "weekday", True), ("12:40", "weekday", False), ("13:59", "weekday", False),
    ("14:00", "weekday", True), ("13:00", "weekday_not_friday", True), ("13:00", "weekend", True),
])
def test_r15_no_departure_inside_a_no_service_window(tmp_path, at, days, ok):
    window = [{"days": ["fri"], "from": "12:40", "to": "14:00"}]
    path = _write(tmp_path, [_run([at], days=days)], no_service=window)
    if ok:
        assert _hhmm(load_timetable(path).departures) == [at]
    else:
        assert _problems(path) == [
            f"E1 leaves at {at} on ['fri'], inside the no-service window 12:40-14:00"]


# R15: a no-service window must end after it starts.
@pytest.mark.parametrize("to", ["12:40", "12:00"])
def test_r15_a_no_service_window_must_end_after_it_starts(tmp_path, to):
    window = [{"days": ["fri"], "from": "12:40", "to": to}]
    assert _problems(_write(tmp_path, [], no_service=window)) == [
        f"no_service 12:40-{to}: 'from' is not before 'to'"]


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
        f"no_service 12:40-14:00: ['friday'] are not days ({week})",
        "E1 via_n24 from 0: days 'holidays' is not in service_days",
    ]


# R15: the loader lists every problem in the file, not just the first, and loads nothing.
def test_r15_every_problem_is_listed(tmp_path):
    runs = [_run(["07:00"], days="holidays"), _run(["07:00"], variant="via_moon"),
            _run(["07:00"], start=14), _run(["07:00"], start=11),
            _run(["07:00"], variant="via_n24_kdoj_only", start=1, stop="klg"),
            _run(["09:00", "08:00"])]
    assert _problems(_write(tmp_path, runs)) == [
        "E1 via_n24 from 0: days 'holidays' is not in service_days",
        "E1 via_moon from 0: via_moon is not a Bus E path in the routes file",
        "E1 via_n24 from 14: no road ahead of position 14 on a path of 15 stops",
        "E1 via_n24 from 11: position 11 is cp, not kdoj",
        "E1 via_n24_kdoj_only from 1: the bus does not call at klg",
        "E1 via_n24 from 0: times are not in time order: ['09:00', '08:00']",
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


# --- The loaded values can't be changed by accident ---

# no requirement: kills `frozen=True -> False` on the four dataclasses; a loaded timetable is read-only
def test_loaded_values_are_frozen():
    t = load_timetable()
    d = t.departures[0]
    for obj, field in [(t, "effective_from"), (d, "at"), (t.no_service[0], "start"),
                       (Departure("E9", "E", "via_n24", 0, 1, 2, frozenset()), "days")]:
        with pytest.raises(FrozenInstanceError):
            setattr(obj, field, None)
    assert isinstance(t, Timetable)
