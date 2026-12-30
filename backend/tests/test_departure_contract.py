"""Unit tests for the departure-facts contract (01 "Departure facts"). Block 1 Task 6;
direction of travel (Block 2): every departure carries its direction (TC158)."""

from dataclasses import FrozenInstanceError, replace
from datetime import datetime

import pytest

from contracts.departure import DepartureFacts, DepartureSnapshot, TurnedAway

T730 = datetime(2026, 3, 23, 7, 30)


def _facts(**kw):
    base = dict(departure_id="dep-1", bus_id="E1", corridor_id="E", stop_id="kdse",
                direction="outbound", departed_at=T730, left_full=True)
    base.update(kw)
    return DepartureFacts(**base)


def test_facts_defaults_and_frozen():
    f = _facts()
    assert f.boarded is None                      # no door counter
    assert f.turned_people_away is None           # not asked / no answer
    with pytest.raises(FrozenInstanceError):
        f.left_full = False  # type: ignore[misc]


# TC158: a departure's direction is one of the timetable's two words, never unknown.
@pytest.mark.parametrize("bad", [{"departure_id": ""}, {"boarded": -1}, {"direction": "inbound"},
                                 {"direction": None}, {"direction": "Outbound"}])
def test_facts_reject_bad_values(bad):
    with pytest.raises(ValueError):
        _facts(**bad)


def test_boarded_zero_is_allowed_and_is_not_none():
    assert _facts(boarded=0).boarded == 0


# D1: "Not sure" or no answer is unknown, never "nobody was left". TC146 also needs the screen to
# ask by itself, which is not built yet, so this test does not claim it.
def test_no_and_unknown_stay_distinguishable():
    no, unsure, silent = (_facts(turned_people_away=TurnedAway.NO),
                          _facts(turned_people_away=TurnedAway.NOT_SURE), _facts())
    assert no.turned_people_away is TurnedAway.NO
    assert unsure.turned_people_away is TurnedAway.NOT_SURE
    assert silent.turned_people_away is None
    assert len({no.turned_people_away, unsure.turned_people_away, silent.turned_people_away}) == 3


def test_snapshot_defaults_and_tap_count_is_people_not_taps():
    snap = DepartureSnapshot(facts=_facts(), waiting_at_departure=10)
    assert snap.flagged_at_departure is False
    assert snap.still_waiting_taps == 0
    twice = replace(snap, still_waiting_tokens=snap.still_waiting_tokens | {"ali"} | {"ali"})
    assert twice.still_waiting_taps == 1


def test_snapshot_to_dict_carries_the_contract_and_no_tokens():
    snap = DepartureSnapshot(
        facts=_facts(boarded=3, turned_people_away=TurnedAway.NOT_SURE),
        waiting_at_departure=10, flagged_at_departure=True,
        still_waiting_tokens=frozenset({"a", "b"}),
    )
    assert snap.to_dict() == {
        "departure_id": "dep-1", "bus_id": "E1", "corridor_id": "E", "stop_id": "kdse",
        "direction": "outbound", "departed_at": "2026-03-23T07:30:00", "left_full": True, "boarded": 3,
        "turned_people_away": "not_sure",
        "waiting_at_departure": 10, "flagged_at_departure": True, "still_waiting_taps": 2,
    }


def test_snapshot_is_frozen():
    # Testing Session: kills `@dataclass(frozen=True) -> frozen=False` on DepartureSnapshot.
    snap = DepartureSnapshot(facts=_facts(), waiting_at_departure=1)
    with pytest.raises(FrozenInstanceError):
        snap.waiting_at_departure = 2  # type: ignore[misc]


# TC158: a departure carries its direction, in the timetable's own words.
@pytest.mark.parametrize("direction", ["outbound", "return"])
def test_tc158_facts_carry_their_direction(direction):
    snap = DepartureSnapshot(facts=_facts(direction=direction), waiting_at_departure=0)
    assert snap.facts.direction == direction
    assert snap.to_dict()["direction"] == direction


# D1: the driver's answer is an answer, not a piece of text: comparing it with "no" is never true.
def test_d1_the_drivers_answer_is_not_a_string():
    assert not any(isinstance(answer, str) for answer in TurnedAway)
    assert [answer.value for answer in TurnedAway] == ["yes", "no", "not_sure"]


# R2, TC158: the Bus Agent's message is the contract without the Stop Agent's part; "don't know" stays None in it.
def test_r2_facts_to_dict():
    facts = _facts(left_full=None, boarded=0, turned_people_away=TurnedAway.NO)
    assert facts.to_dict() == {
        "departure_id": "dep-1", "bus_id": "E1", "corridor_id": "E", "stop_id": "kdse", "direction": "outbound",
        "departed_at": "2026-03-23T07:30:00", "left_full": None, "boarded": 0, "turned_people_away": "no"}
    assert _facts().to_dict()["turned_people_away"] is None
    assert set(DepartureSnapshot(facts, 3).to_dict()) - set(facts.to_dict()) == {
        "waiting_at_departure", "flagged_at_departure", "still_waiting_taps"}
