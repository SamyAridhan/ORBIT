"""Tests for ORBIT's own schedule model, the ``expected`` number (Block 2 Task 7; R1, R10, R15,
TC105, TC108, TC160).

The shipped file, config/class_schedule.json, holds 02's sketch (lecture slots, the 20-minute
window before a lecture, KDOJ 3 and x6, KLG and KDSE 2 and x5) and placeholders Coddy invented
for the going-home side and the weekend (its notes list them). Tests on the shipped numbers
that a placeholder change could break pin a relation ("above the baseline", "less than 40 / 3")
rather than the number, except where the number itself is the point. The loader's checks are
exercised on copies of the file, changed one thing at a time and written to a temporary folder;
each test names the exact problem or warning it expects.

Nothing here runs the simulator: ``expected`` exists with the simulator switched off.
"""

import copy
import json
from dataclasses import FrozenInstanceError
from datetime import datetime

import pytest

from hypothesis import given
from hypothesis import strategies as st

from agents.stop_agent import add_initial_signal, build_stop_state, new_signal_book, record_departure
from config.thresholds import STRANGE_COUNT_MULTIPLIER
from contracts.departure import DepartureFacts
from demand.expected_rule import produces_expected
from demand.schedule_model import (
    WINDOWS,
    ScheduleError,
    ScheduleModel,
    StopPattern,
    boarding_stops,
    load_schedule_model,
)
from small_network import CLASS_SCHEDULE_FILE, ROUTES_FILE, small

# The small, frozen network in place of config/ (tests/small_network.py).
boarding_stops, load_schedule_model = small(boarding_stops), small(load_schedule_model)

SHIPPED = json.loads(CLASS_SCHEDULE_FILE.read_text())
MODEL = load_schedule_model()
OUT, RET = "outbound", "return"

# Monday 21 Dec 2026 to Sunday 27 Dec 2026, one date per day.
MON, TUE, WED, THU, FRI, SAT, SUN = (datetime(2026, 12, d) for d in range(21, 28))


def at(day, hhmm):
    """``day`` (a date above) at ``"HH:MM"``."""
    return day.replace(hour=int(hhmm[:2]), minute=int(hhmm[3:]))


def _data():
    return copy.deepcopy(SHIPPED)


def _write(tmp_path, data, name="class_schedule.json"):
    path = tmp_path / name
    path.write_text(json.dumps(data))
    return path


def _problems(tmp_path, data, **files):
    with pytest.raises(ScheduleError) as caught:
        load_schedule_model(_write(tmp_path, data), **files)
    return str(caught.value).splitlines()


def _stop(data, direction, stop):
    return data["routes"]["E"][direction]["stops"][stop]


# Every stop, route and direction where people board in the shipped routes file, and ORBIT
# produces an expected there (everything but CP and Jalan Amal).
BOARDING = sorted((stop, route, direction)
                  for route, by_direction in boarding_stops().items()
                  for direction, stops in by_direction.items()
                  for stop in stops if produces_expected(stop))


# --- The shipped file ---

# R15: the class-schedule pattern is data: it loads from config/class_schedule.json, with a
# number for every stop and direction where people board (no warnings).
def test_r15_the_shipped_class_schedule_loads_with_no_warnings():
    assert isinstance(MODEL, ScheduleModel)
    assert MODEL.warnings == ()
    assert all(set(p.windows) == {"mon", "tue", "wed", "thu", "fri"} for p in MODEL.patterns.values())
    assert sorted(MODEL.patterns) == BOARDING


# R15: 02's sketch, as the shipped file gives it: the colleges going to the Cluster.
def test_r15_the_shipped_file_keeps_02s_numbers_for_the_colleges():
    numbers = {stop: (p.baseline, p.peak_multiplier)
               for (stop, _, way), p in MODEL.patterns.items() if way == OUT and stop in ("kdoj", "klg", "kdse")}
    assert numbers == {"kdoj": (3, 6), "klg": (2, 5), "kdse": (2, 5)}


# R1: where people board, per direction, from the route map's own direction rule. T08 ends the
# outbound stretch, so nobody boards there going outbound; KDOJ ends the return stretch.
def test_r1_boarding_stops_per_direction_on_bus_e():
    assert boarding_stops() == {"E": {
        OUT: frozenset({"kdoj", "klg", "kdse", "cp", "n24", "jalan_amal", "ktc", "cluster_t02"}),
        RET: frozenset({"cluster_t08", "cluster_t02", "ktc", "n24", "jalan_amal", "cp", "kdse",
                        "klg", "kolej_9_10"}),
    }}


# R15: a loaded model can't be changed after the checks.
def test_r15_the_model_and_its_patterns_are_frozen():
    with pytest.raises(FrozenInstanceError):
        MODEL.warnings = ("x",)
    with pytest.raises(FrozenInstanceError):
        MODEL.patterns[("kdoj", "E", OUT)].baseline = 99


# --- None: where ORBIT produces no number ---

# TC108: no expected at CP or Jalan Amal, either way, at a peak or not, any day.
@pytest.mark.parametrize("stop", ["cp", "jalan_amal", "CP", "Jalan_Amal"])
@pytest.mark.parametrize("direction", [OUT, RET])
@pytest.mark.parametrize("when", [at(TUE, "07:45"), at(TUE, "08:55"), at(SAT, "10:00")])
def test_tc108_cp_and_jalan_amal_give_none(stop, direction, when):
    assert MODEL.expected(stop, "E", direction, when) is None


# TC160: a person whose direction is unknown gets no expected (ORBIT doesn't know which bus
# they want), even at the busiest stop at its peak.
@pytest.mark.parametrize("direction", [None, "sideways"])
def test_tc160_unknown_direction_gives_none(direction):
    assert MODEL.expected("kdoj", "E", direction, at(TUE, "07:45")) is None


# R1: none for a stop and direction where nobody can board (T08 outbound, KDOJ return), and
# none for a route or stop the model has no numbers for.
@pytest.mark.parametrize("key", [("cluster_t08", "E", OUT), ("kdoj", "E", RET),
                                 ("kdoj", "B", OUT), ("pku", "E", OUT), ("KDOJ", "E", OUT)])
def test_r1_no_number_where_nobody_boards_or_no_data(key):
    assert MODEL.expected(*key, at(TUE, "07:45")) is None


# --- The pattern ---

# R1 (the direction rule): going to the Cluster peaks before lectures at the colleges; going
# home peaks after lectures at the Cluster. KDOJ going out at 7:45 on a weekday is above its
# baseline; T02 going home at 7:45 is not at its peak.
def test_r1_kdoj_going_out_at_745_is_above_baseline_and_t02_going_home_is_not_at_peak():
    kdoj, t02 = MODEL.patterns[("kdoj", "E", OUT)], MODEL.patterns[("cluster_t02", "E", RET)]
    assert MODEL.expected("kdoj", "E", OUT, at(TUE, "07:45")) > kdoj.baseline
    assert MODEL.expected("cluster_t02", "E", RET, at(TUE, "07:45")) == t02.baseline
    assert t02.baseline < t02.baseline * t02.peak_multiplier


# R1: the example in the task: "about 20 people normally wait at KDOJ for Bus E going to the
# Cluster at 7:45 on a Tuesday" (3 x 6 = 18 on the shipped placeholders).
def test_r1_about_twenty_at_kdoj_at_745_on_a_tuesday():
    assert MODEL.expected("kdoj", "E", OUT, at(TUE, "07:45")) == 18


# R1: the window before a lecture is the 20 minutes before each slot: 07:40 up to, not
# including, 08:00 (and the same before every slot).
@pytest.mark.parametrize(("hhmm", "peak"), [("07:39", False), ("07:40", True), ("07:59", True),
                                            ("08:00", False), ("11:30", False), ("13:40", True),
                                            ("16:45", True), ("17:00", False)])
def test_r1_going_out_peaks_in_the_20_minutes_before_each_lecture(hhmm, peak):
    assert MODEL.expected("kdoj", "E", OUT, at(WED, hhmm)) == (18 if peak else 3)


# R1: going home peaks in the 20 minutes after each lecture ends (a lecture lasts 50 minutes):
# the 08:00 lecture's window is 08:50 up to, not including, 09:10.
@pytest.mark.parametrize(("hhmm", "peak"), [("08:49", False), ("08:50", True), ("09:09", True),
                                            ("09:10", False), ("12:55", True), ("17:55", True),
                                            ("18:10", False)])
def test_r1_going_home_peaks_in_the_20_minutes_after_each_lecture(hhmm, peak):
    assert MODEL.expected("cluster_t02", "E", RET, at(THU, hhmm)) == (18 if peak else 3)


# R1: the direction decides the window, not the stop: T02 going out (one stop, to T08) has
# no peak, and KDOJ's 09:05 (after a lecture, not before one) is not a peak going out.
def test_r1_each_direction_peaks_in_its_own_window():
    assert MODEL.expected("kdoj", "E", OUT, at(MON, "09:05")) == 3
    assert MODEL.expected("cluster_t02", "E", OUT, at(MON, "09:05")) == 0
    assert MODEL.expected("cluster_t02", "E", RET, at(MON, "09:05")) == 18


# R1: every weekday is a lecture day (Friday too); at weekends the number is flat and low,
# the same at a weekday peak time as at any other.
@pytest.mark.parametrize(("day", "expected"), [(MON, 18), (TUE, 18), (WED, 18), (THU, 18),
                                               (FRI, 18), (SAT, 2), (SUN, 2)])
def test_r1_lecture_days_and_the_weekend(day, expected):
    assert MODEL.expected("kdoj", "E", OUT, at(day, "07:45")) == expected
    assert MODEL.expected("kdoj", "E", OUT, at(day, "03:00")) == (3 if expected == 18 else 2)


# R1, R10: Friday has its own lecture slots (no 12:00 or 14:00 lecture: Friday prayers).
# Against the file's own numbers, so a placeholder change doesn't break it.
@pytest.mark.parametrize(("day", "hhmm", "key", "peak"), [
    (FRI, "12:55", ("cluster_t02", "E", RET), False),
    (FRI, "13:45", ("kdoj", "E", OUT), False),
    (FRI, "14:45", ("kdoj", "E", OUT), True),
    (FRI, "12:00", ("cluster_t02", "E", RET), True),    # after the 11:00 lecture
    (THU, "13:45", ("kdoj", "E", OUT), True),
    (THU, "12:55", ("cluster_t02", "E", RET), True),
])
def test_r1_r10_friday_has_its_own_lecture_slots(day, hhmm, key, peak):
    pattern = MODEL.patterns[key]
    at_peak = pattern.baseline * pattern.peak_multiplier
    assert at_peak > pattern.baseline
    assert MODEL.expected(*key, at(day, hhmm)) == (at_peak if peak else pattern.baseline)


# R1, R10: no stop is at its peak inside Friday's no-service gap, 12:40 up to 14:00.
def test_r1_r10_nothing_peaks_inside_fridays_no_service_gap():
    for minute in range(12 * 60 + 40, 14 * 60):
        when = FRI.replace(hour=minute // 60, minute=minute % 60)
        for key, pattern in MODEL.patterns.items():
            assert MODEL.expected(*key, when) == pattern.baseline, (key, when)


# R1: 0 is a real answer, different from None: nobody normally waits at T02 going home on a
# Sunday, and nobody at K9/10 on a weekday (Bus E goes there only at weekends).
def test_r1_zero_is_a_real_answer():
    assert MODEL.expected("cluster_t02", "E", RET, at(SUN, "13:00")) == 0
    assert MODEL.expected("kolej_9_10", "E", RET, at(TUE, "13:00")) == 0
    assert MODEL.expected("kolej_9_10", "E", RET, at(SAT, "13:00")) == 2


# R1, R10: expected is never negative and never None for a stop, route and direction where
# people board, at any time on any day (the shipped file).
@given(key=st.sampled_from(BOARDING),
       when=st.datetimes(min_value=datetime(2026, 1, 1), max_value=datetime(2028, 12, 31)))
def test_r1_r10_property_expected_is_a_whole_number_0_or_more_where_people_board(key, when):
    found = MODEL.expected(*key, when)
    assert isinstance(found, int)
    assert found >= 0


# TC108, R10: and CP and Jalan Amal never get one, at any time on any day.
@given(stop=st.sampled_from(["cp", "jalan_amal"]), direction=st.sampled_from([OUT, RET]),
       when=st.datetimes(min_value=datetime(2026, 1, 1), max_value=datetime(2028, 12, 31)))
def test_tc108_property_cp_and_jalan_amal_never_get_a_number(stop, direction, when):
    assert MODEL.expected(stop, "E", direction, when) is None


# --- TC105, end to end with the model ---

# TC105, R10: on a quiet Saturday the model gives a small expected at KDOJ, and 40 app
# signals there are flagged. The count is kept; nothing is triggered (the state only says so).
def test_tc105_forty_signals_at_kdoj_on_a_quiet_saturday_are_flagged():
    saturday = at(SAT, "10:00")
    expected = MODEL.expected("kdoj", "E", OUT, saturday)
    assert expected is not None
    assert expected < 40 / STRANGE_COUNT_MULTIPLIER
    state = build_stop_state("kdoj", "E", waiting_app=40, direction=OUT, expected=expected)
    assert state.flagged is True
    assert state.waiting_app == 40
    assert state.expected == expected


# TC105, R10: the same at the moment a bus leaves: the snapshot keeps the 40 and the flag.
def test_tc105_the_departure_snapshot_is_flagged_against_the_models_expected():
    saturday = at(SAT, "10:00")
    book = new_signal_book("kdoj", "E", OUT)
    for k in range(40):
        book = add_initial_signal(book, f"t{k}", saturday)
    facts = DepartureFacts(departure_id="E1-1000", bus_id="E1", corridor_id="E", stop_id="kdoj",
                           direction=OUT, departed_at=saturday, left_full=False)
    book = record_departure(book, facts, expected=MODEL.expected("kdoj", "E", OUT, saturday))
    assert book.departures["E1-1000"].waiting_at_departure == 40
    assert book.departures["E1-1000"].flagged_at_departure is True


# R10: the same 40 at a weekday peak (expected 18) are not strange: 40 is not more than 54.
def test_r10_forty_at_kdoj_at_a_weekday_peak_are_not_flagged():
    expected = MODEL.expected("kdoj", "E", OUT, at(TUE, "07:45"))
    assert build_stop_state("kdoj", "E", waiting_app=40, direction=OUT, expected=expected).flagged is False


# --- The loader: real mistakes refuse the file, listing every problem ---

# R15: a misspelt section, and a missing one, are refused; keys starting with '_' and the
# optional 'notes' are not sections the code needs.
def test_r15_unknown_and_missing_sections_are_refused(tmp_path):
    data = _data()
    data["lecture_slot"] = data.pop("lecture_slots")
    del data["routes"]
    sections = ("lecture_days, lecture_slots, lecture_minutes, before_lecture_minutes, "
                "after_lecture_minutes, routes, notes")
    assert _problems(tmp_path, data) == [
        f"class schedule: 'lecture_slot' is not a section ({sections})",
        "class schedule: no 'lecture_slots'",
        "class schedule: no 'routes'",
    ]


# R15: 'notes' is optional; '_about' is for people.
def test_r15_notes_are_optional(tmp_path):
    data = _data()
    del data["notes"]
    data["_anything"] = "for people"
    assert load_schedule_model(_write(tmp_path, data)).patterns == MODEL.patterns


# R15: a window length that is missing is listed once (no window can be built), and the rest of
# the file is still checked.
def test_r15_a_missing_window_length_is_listed_once(tmp_path):
    data = _data()
    del data["lecture_minutes"]
    _stop(data, OUT, "kdoj")["baseline"] = -1
    assert _problems(tmp_path, data) == [
        "class schedule: no 'lecture_minutes'",
        "routes E outbound kdoj: baseline -1 is not a whole number, 0 or more",
    ]


# R15: a window length must be a whole number of minutes, 0 or more.
@pytest.mark.parametrize("bad", [-1, -5, "20", 20.5, True, None])
@pytest.mark.parametrize("key", ["lecture_minutes", "before_lecture_minutes", "after_lecture_minutes"])
def test_r15_a_window_length_that_is_not_whole_minutes_is_refused(tmp_path, key, bad):
    data = _data()
    data[key] = bad
    assert _problems(tmp_path, data) == [f"{key}: {bad!r} is not a whole number of minutes, 0 or more"]


# R15: 0 minutes is allowed (no window, or lectures with no length): it is not negative.
def test_r15_zero_minutes_is_allowed(tmp_path):
    data = _data()
    data["lecture_minutes"] = data["before_lecture_minutes"] = 0
    model = load_schedule_model(_write(tmp_path, data))
    assert model.expected("kdoj", "E", OUT, at(TUE, "07:45")) == 3   # no window before
    assert model.expected("cluster_t02", "E", RET, at(TUE, "08:05")) == 18   # after 08:00 ends at once


# R15: a lecture slot that is not a time, and an unknown day, are refused; every problem is
# listed, not just the first.
def test_r15_bad_slots_and_days_are_refused(tmp_path):
    data = _data()
    data["lecture_slots"] = [{"days": ["mon", "sat"], "at": ["8:00", "09:00", "25:00"]}]
    data["lecture_days"] = ["mon", "tues", "sat", "funday"]
    assert _problems(tmp_path, data) == [
        "lecture_days: ['funday', 'tues'] are not days (mon, tue, wed, thu, fri, sat, sun)",
        "lecture_slots 1: '8:00' is not a time (HH:MM, 00:00 to 23:59)",
        "lecture_slots 1: '25:00' is not a time (HH:MM, 00:00 to 23:59)",
    ]


# R15: with no 'lecture_days' section, only the missing section is listed, not every list too.
def test_r15_missing_lecture_days_is_listed_once(tmp_path):
    data = _data()
    del data["lecture_days"]
    assert _problems(tmp_path, data) == ["class schedule: no 'lecture_days'"]


# R15: every lecture day has exactly one list of slots: a day with none is refused, by name.
def test_r15_a_lecture_day_with_no_slots_is_refused(tmp_path):
    data = _data()
    data["lecture_slots"][0]["days"] = ["mon", "wed"]
    assert _problems(tmp_path, data) == [
        "lecture_slots: tue is in lecture_days but has no list of lecture slots",
        "lecture_slots: thu is in lecture_days but has no list of lecture slots",
    ]


# R15: an empty list is a lecture day with no slots: refused too.
def test_r15_an_empty_list_of_slots_is_refused(tmp_path):
    data = _data()
    data["lecture_slots"][1]["at"] = []
    assert _problems(tmp_path, data) == [
        "lecture_slots 2: 'at' has no times; a day with no lectures is not in lecture_days"]


# R15: a day listed twice is refused, whether in two lists or twice in one.
@pytest.mark.parametrize("days", [["fri", "thu"], ["fri", "fri"]])
def test_r15_a_day_with_two_lists_of_slots_is_refused(tmp_path, days):
    data = _data()
    data["lecture_slots"][1]["days"] = days
    assert _problems(tmp_path, data) == [
        f"lecture_slots 2: {days[1]} already has a list of lecture slots"]


# R15: a list for a day that is not a lecture day (the weekend, or no day at all) is refused.
@pytest.mark.parametrize("day", ["sat", "funday"])
def test_r15_slots_for_a_day_that_is_not_a_lecture_day_are_refused(tmp_path, day):
    data = _data()
    data["lecture_slots"][1]["days"].append(day)
    assert _problems(tmp_path, data) == [f"lecture_slots 2: {day!r} is not in lecture_days"]


# R15: a list's fields: unknown and missing ones. The lists after a bad one are still checked.
def test_r15_a_slot_lists_fields_are_checked(tmp_path):
    data = _data()
    data["lecture_slots"] = [{"day": ["fri"], "at": ["08:00"]},
                             {"days": ["mon", "tue", "wed", "thu", "fri"], "at": ["noon"]}]
    assert _problems(tmp_path, data) == [
        "lecture_slots 1: 'day' is not a field (days, at, note)",
        "lecture_slots 1: no 'days'",
        "lecture_slots 2: 'noon' is not a time (HH:MM, 00:00 to 23:59)",
    ]


# R15: an unknown route is refused, and the routes after it are still checked.
def test_r15_an_unknown_route_is_refused(tmp_path):
    data = _data()
    data["routes"] = {"Z": {}, "E": data["routes"]["E"]}
    _stop(data, RET, "ktc")["weekend"] = -2
    assert _problems(tmp_path, data) == [
        "routes: 'Z' is not a route in the routes file",
        "routes E return ktc: weekend -2 is not a whole number, 0 or more",
    ]


# R15: an unknown direction is refused, and the directions after it are still checked.
def test_r15_an_unknown_direction_is_refused(tmp_path):
    data = _data()
    data["routes"]["E"] = {"inbound": {}, **data["routes"]["E"]}
    _stop(data, OUT, "klg")["peak_multiplier"] = 0
    assert _problems(tmp_path, data) == [
        "routes E: 'inbound' is not one of outbound, return",
        "routes E outbound klg: peak_multiplier 0 is not a whole number of at least 1",
    ]


# R15: a direction's fields: unknown, missing, or a window that is not one of the two.
def test_r15_a_directions_fields_are_checked(tmp_path):
    data = _data()
    data["routes"]["E"][OUT]["colour"] = "red"
    del data["routes"]["E"][OUT]["peaks"]
    data["routes"]["E"][RET]["peaks"] = "during_lectures"
    assert _problems(tmp_path, data) == [
        "routes E outbound: 'colour' is not a field (peaks, stops, note)",
        "routes E outbound: no 'peaks'",
        f"routes E return: peaks 'during_lectures' is not one of {', '.join(WINDOWS)}",
    ]


# R15: a direction with no stops is refused (a missing field, not missing data).
def test_r15_a_direction_with_no_stops_field_is_refused(tmp_path):
    data = _data()
    del data["routes"]["E"][RET]["stops"]
    assert _problems(tmp_path, data) == ["routes E return: no 'stops'"]


# TC108, R15: CP and Jalan Amal never get numbers: listing them is a mistake.
def test_tc108_cp_and_jalan_amal_in_the_file_are_refused(tmp_path):
    data = _data()
    numbers = {"baseline": 3, "peak_multiplier": 2, "weekend": 1}
    data["routes"]["E"][OUT]["stops"]["cp"] = numbers
    data["routes"]["E"][RET]["stops"]["jalan_amal"] = numbers
    why = "no expected is produced at CP or Jalan Amal (TC108); leave it out"
    assert _problems(tmp_path, data) == [f"routes E outbound cp: {why}", f"routes E return jalan_amal: {why}"]


# R15: a stop that is not on the route, and a stop where nobody boards that way (T08 going
# outbound, KDOJ going home), are refused.
def test_r15_unknown_stops_and_stops_where_nobody_boards_are_refused(tmp_path):
    data = _data()
    numbers = {"baseline": 1, "peak_multiplier": 1, "weekend": 1}
    data["routes"]["E"][OUT]["stops"].update({"kdojj": numbers, "cluster_t08": numbers})
    data["routes"]["E"][RET]["stops"]["kdoj"] = numbers
    assert _problems(tmp_path, data) == [
        "routes E outbound kdojj: 'kdojj' is not a stop on Bus E",
        "routes E outbound cluster_t08: nobody boards Bus E at cluster_t08 going outbound",
        "routes E return kdoj: nobody boards Bus E at kdoj going return",
    ]


# R15: a stop's fields: unknown and missing ones.
def test_r15_a_stops_fields_are_checked(tmp_path):
    data = _data()
    _stop(data, OUT, "kdoj")["base"] = 3
    del _stop(data, OUT, "klg")["weekend"]
    del _stop(data, OUT, "kdse")["peak_multiplier"]
    del _stop(data, RET, "ktc")["baseline"]
    assert _problems(tmp_path, data) == [
        "routes E outbound kdoj: 'base' is not a field (baseline, peak_multiplier, weekend, note)",
        "routes E outbound klg: no 'weekend'",
        "routes E outbound kdse: no 'peak_multiplier'",
        "routes E return ktc: no 'baseline'",
    ]


# R15: a baseline or weekend number must be a whole number, 0 or more (no negative people, no
# fractions, no true / false).
@pytest.mark.parametrize("bad", [-1, "3", 2.5, True])
@pytest.mark.parametrize("key", ["baseline", "weekend"])
def test_r15_a_negative_or_not_whole_number_is_refused(tmp_path, key, bad):
    data = _data()
    _stop(data, OUT, "kdoj")[key] = bad
    assert _problems(tmp_path, data) == [
        f"routes E outbound kdoj: {key} {bad!r} is not a whole number, 0 or more"]


# R15: a peak multiplier is a whole number of at least 1 (1 = no peak).
@pytest.mark.parametrize("bad", [0, -2, 1.5, False])
def test_r15_a_peak_multiplier_below_1_is_refused(tmp_path, bad):
    data = _data()
    _stop(data, RET, "cluster_t02")["peak_multiplier"] = bad
    assert _problems(tmp_path, data) == [
        f"routes E return cluster_t02: peak_multiplier {bad!r} is not a whole number of at least 1"]


# --- The loader: data that is only missing gives a warning ---

# R15: a stop where people board with no numbers loads with a warning; its expected is None.
def test_r15_a_boarding_stop_with_no_numbers_is_a_warning(tmp_path):
    data = _data()
    del data["routes"]["E"][OUT]["stops"]["kdoj"]
    model = load_schedule_model(_write(tmp_path, data))
    assert model.warnings == ("no numbers for kdoj on Bus E going outbound: expected is None there",)
    assert model.expected("kdoj", "E", OUT, at(TUE, "07:45")) is None
    assert model.expected("klg", "E", OUT, at(TUE, "07:45")) == 10


# R15: a whole direction missing: a warning for each stop where people board that way, in
# stop order; CP and Jalan Amal are not missing (they never get numbers).
def test_r15_a_missing_direction_warns_for_each_of_its_stops(tmp_path):
    data = _data()
    del data["routes"]["E"][RET]
    model = load_schedule_model(_write(tmp_path, data))
    assert model.warnings == tuple(
        f"no numbers for {stop} on Bus E going return: expected is None there"
        for stop in ("cluster_t02", "cluster_t08", "kdse", "klg", "kolej_9_10", "ktc", "n24"))


# R15: a route in the routes file with no numbers here (Bus B, a copy of Bus E's road) loads
# with a warning for each of its stops; Bus E is unchanged.
def test_r15_a_route_with_no_numbers_is_a_warning(tmp_path):
    routes = json.loads(ROUTES_FILE.read_text())
    routes["B"] = copy.deepcopy(routes["E"])
    model = load_schedule_model(CLASS_SCHEDULE_FILE, _write(tmp_path, routes, "routes.json"))
    assert len(model.warnings) == len(BOARDING)
    assert all("on Bus B going" in line for line in model.warnings)
    assert model.warnings[0] == "no numbers for cluster_t02 on Bus B going outbound: expected is None there"
    assert model.patterns == MODEL.patterns


# R15: a loaded pattern is what the file says, windows included (a smaller file, by hand).
def test_r15_a_pattern_holds_the_files_numbers_and_windows(tmp_path):
    data = _data()
    data["lecture_days"] = ["mon", "fri"]
    data["lecture_slots"] = [{"days": ["mon"], "at": ["10:00", "15:30"]}, {"days": ["fri"], "at": ["09:00"]}]
    data["lecture_minutes"], data["before_lecture_minutes"], data["after_lecture_minutes"] = 45, 15, 10
    model = load_schedule_model(_write(tmp_path, data))
    assert model.patterns[("kdoj", "E", OUT)] == StopPattern(
        3, 6, 2, {"mon": ((585, 600), (915, 930)), "fri": ((525, 540),)})
    assert model.patterns[("ktc", "E", RET)] == StopPattern(
        2, 4, 1, {"mon": ((645, 655), (975, 985)), "fri": ((585, 595),)})
