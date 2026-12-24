"""Tests for the reader the four data files share (route_map/data_file.py; R15): a name listed
twice is refused in the timetable, the routes, the fleet and the class schedule alike."""

import json

import pytest

from demand.schedule_model import ScheduleError, load_schedule_model
from route_map.campus_graph import load_edges
from route_map.data_file import missing_names, read_data_file, unknown_names, whole
from route_map.fleet import FleetError, load_fleet
from route_map.timetable import TimetableError, load_timetable
from small_network import CLASS_SCHEDULE_FILE, FLEET_FILE, ROUTES_FILE, TIMETABLE_FILE, small

# The small, frozen network in place of config/ (tests/small_network.py).
load_schedule_model, load_edges, load_fleet, load_timetable = map(
    small, (load_schedule_model, load_edges, load_fleet, load_timetable))

FILES = [TIMETABLE_FILE, ROUTES_FILE, FLEET_FILE, CLASS_SCHEDULE_FILE]


# R15: a good file reads as plain JSON does, key order included.
@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_r15_the_shipped_files_read_as_plain_json(path):
    assert json.dumps(read_data_file(path)) == json.dumps(json.loads(path.read_text()))


# R15: a name listed twice in one place is refused, wherever it is, all of them at once, each
# saying where (list entries counted from 1). The same name in two different places is fine.
def test_r15_every_name_listed_twice_is_named_with_its_place(tmp_path):
    path = tmp_path / "x.json"
    path.write_text('{"E": {"x": 1}, "B": {"x": 2}, "L": [{"x": 1}, {"x": [{}]}]}')
    assert read_data_file(path) == {"E": {"x": 1}, "B": {"x": 2}, "L": [{"x": 1}, {"x": [{}]}]}
    path.write_text('{"E": {"y": 1, "x": 1, "y": 2, "x": 3, "x": 4, "z": 5},'
                    ' "L": [{"a": 1}, {"a": {"b": 1, "b": 1}}], "M": 1, "M": 2}')
    with pytest.raises(ValueError) as caught:
        read_data_file(path)
    assert str(caught.value).splitlines() == [
        "x.json: 'M' is listed more than once",
        "x.json: E 'y' is listed more than once",
        "x.json: E 'x' is listed more than once",
        "x.json: L 2 a 'b' is listed more than once"]


# R15: each of the four loaders refuses it, with its own error. The last one used to win.
@pytest.mark.parametrize(("path", "load", "error", "once", "twice", "problem"), [
    (TIMETABLE_FILE, load_timetable, TimetableError, '"no_service": [', '"no_service": [], "no_service": [',
     "'no_service'"),
    (ROUTES_FILE, lambda f: load_edges("E", f), ValueError, '"minutes": 6,', '"minutes": 6, "minutes": 60,',
     "E edges 3 'minutes'"),
    (FLEET_FILE, load_fleet, FleetError, '"seats_default": 28,', '"seats_default": 28, "seats_default": 82,',
     "'seats_default'"),
    (CLASS_SCHEDULE_FILE, load_schedule_model, ScheduleError, '"klg": {', '"kdoj": {}, "klg": {',
     "routes E outbound stops 'kdoj'"),
], ids=lambda v: v.name if v in FILES else "")
def test_r15_a_name_listed_twice_is_refused_in_all_four_files(tmp_path, path, load, error, once, twice,
                                                              problem):
    copy = tmp_path / path.name
    copy.write_text(path.read_text().replace(once, twice, 1))
    with pytest.raises(ValueError) as caught:
        load(copy)
    assert type(caught.value) is error
    assert str(caught.value) == f"{path.name}: {problem} is listed more than once"


# R15: the small checks the loaders share.
def test_r15_unknown_and_missing_names():
    record = {"b": 1, "_b": 2, "z": 3, "a": 4}
    assert unknown_names(record, ("b", "c")) == ["'a' is not a field (b, c)", "'z' is not a field (b, c)"]
    assert unknown_names(record, ("a", "b", "z"), "section") == []
    assert missing_names(record, ("a", "c", "_c")) == ["no 'c'", "no '_c'"]


# R15: a whole number is not true / false, a decimal or text, and is at least the least allowed.
@pytest.mark.parametrize(("value", "least", "ok"), [
    (1, 1, True), (0, 1, False), (0, 0, True), (-1, 0, False), (5, 1, True), (300, 300, True),
    (True, 0, False), (3.0, 1, False), ("3", 1, False), (None, 0, False),
])
def test_r15_whole_numbers(value, least, ok):
    assert whole(value, least) is ok
