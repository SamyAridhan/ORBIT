"""Ordinary tests for gate/requirement_rules.py, on small made-up documents.

Not part of the gate: the gate runs `tests/` only, and this folder is outside it on purpose, so
the gate's numbers and coverage don't change. Run it by hand when the rules change (backend/):

    python -m pytest gate/tests
"""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import requirement_rules as rules

CASES = """
| TC | Input | Expected | Req |
|---|---|---|---|
| TC101 | a | b | R1 |
| TC102 | a | b | R1, S1 |
| TC103 | a | b | D1 |

| TC | Input | Expected | Req |
|---|---|---|---|
| TC104 | a | b | N1 |

| Old | Now |
|---|---|
| TC01 | Retired |
"""
REQS = "- **R1** Count.\n- **S1** See.\n\n- **D1** Tap.\n- **N1** Never.\n| R9 | not a requirement line |\n"
VV = """# Module 16
## Current block [gate]

| Current block |
|---|
| 3 |

## Requirements [gate]
Some words.

| Requirement | Checked by | Test cases | Finished in block |
|---|---|---|---|
| R1 | Test | TC101, TC102 | 2 |
| S1 | Test + walkthrough | TC102 | 3 |
| D1 | Test | TC103 | 3 |
| N1 | Test | TC104 | 4 |

## Test cases by block [gate]

| Block | Test cases |
|---|---|
| 1 | TC101 |
| 2 | TC102 |
| 3 | TC103 |
| 4 | TC104 |

## Walkthroughs [gate]

| Requirement | Date | Who | What was done and seen | Result |
|---|---|---|---|---|

## Block sign-off [gate]

| Block | Closed | Signed by | Situations shown | Result |
|---|---|---|---|---|
| 0 | before this rule | - | - | setup only |
| 1 | before this rule | - | - | - |
| 2 | before this rule | - | - | - |

## Not for the gate

| 9 | anything |
"""
SIGN_3 = "| 3 | 23 Dec 2026 | Samy | 3 situations | all right |"
WALK_S1 = "| S1 | 23 Dec 2026 | Samy | planned a trip | works |"
SRC = """
# TC101: a
def test_a():
    pass

def test_tc102_b():
    pass
"""


def after(text, line, new):
    assert text.count(line + "\n") == 1
    return text.replace(line + "\n", f"{line}\n{new}\n")


def swap(text, old, new):
    assert text.count(old) == 1
    return text.replace(old, new)


def run(src=SRC, cases=CASES, reqs=REQS, vv=VV, old=("test_a", "test_tc102_b"), results=None):
    units = rules.test_units(src, "tests/test_x.py")
    for u in units:
        u.new = u.name not in old
    outcomes = {f"{c}::{n}": (results or {}).get(n, "pass") for u in units for c, n in u.runs_as}
    res, problems = rules.check(cases, reqs, vv, units, outcomes)
    return res, [f"{p['rule']}: {p['what']}" for p in problems]


def only(problems, rule, *words):
    assert len(problems) == 1, problems
    assert problems[0].startswith(rule + ":")
    for w in words:
        assert w in problems[0]


def test_a_clean_run_has_nothing_to_fix():
    assert run()[1] == []


# --- A: only real IDs count ------------------------------------------------
@pytest.mark.parametrize("src", [
    "# TC101, R1 (the first half): more words\ndef test_new(): pass",
    "# TC101 over\n# two lines: more\n@deco\ndef test_new(): pass",
    "def test_tc101_new(): pass",
    "def test_r1_new(): pass",
    "class TestNew:\n    # TC101: a\n    def test_new(self): pass",
    "# no requirement: a guard\ndef test_new(): pass",
    "class M(RuleBasedStateMachine): pass\nTestTC101M = M.TestCase",
])
def test_a_new_test_that_names_its_id(src):
    assert run(SRC + src)[1] == []


@pytest.mark.parametrize("src", [
    'def test_new():\n    bus = "S1"',
    "def test_new():\n    # TC101: in the body\n    assert True",
    "# About the spare S1, no colon\ndef test_new(): pass",
    "# A guard: TC101 behind the colon\ndef test_new(): pass",
    "# TC101: cut off by a blank line\n\ndef test_new(): pass",
    "def test_e1_and_s1_run(): pass",
    "async def test_new(): pass",
    "class TestNew:\n    def test_new(self): pass",
    "# no requirement:\ndef test_new(): pass",
])
def test_a_new_test_without_one(src):
    only(run(SRC + src)[1], "A", "new test names no TC or requirement ID")


def test_an_old_test_without_one_is_only_counted():
    res, problems = run(SRC + "def test_old(): pass", old=("test_a", "test_tc102_b", "test_old"))
    assert problems == []
    assert (res["with_id"], res["test_units"]) == (2, 3)


@pytest.mark.parametrize("src, wrong", [
    ("def test_tc199_new(): pass", "TC199"),
    ("# TC101, TC1011: a\ndef test_new(): pass", "TC1011"),
    ("# R1, R17: a\ndef test_new(): pass", "R17"),
    ("# TC01: retired\ndef test_new(): pass", "TC01"),
    ("class M(RuleBasedStateMachine): pass\nTestTC199M = M.TestCase", "TC199"),
    ("# no requirement: a guard\ndef test_tc199_new(): pass", "TC199"),
])
@pytest.mark.parametrize("old", [("test_a", "test_tc102_b"), ("test_a", "test_tc102_b", "test_tc199_new", "test_new", "M")])
def test_an_id_that_does_not_exist_is_red_in_any_test(src, wrong, old):
    only(run(SRC + src, old=old)[1], "A", wrong, "neither")


def test_an_id_listed_twice():
    assert "A: TC101 is in the test case tables twice" in run(cases=after(CASES, "| TC103 | a | b | D1 |", "| TC101 | a | b | R1 |"))[1]
    only(run(reqs=REQS + "- **R1** Again.\n")[1], "A", "R1 is listed twice")


# --- B: the three documents agree ------------------------------------------
@pytest.mark.parametrize("vv, words", [
    (swap(VV, "| D1 | Test | TC103 | 3 |\n", ""), ["D1 is in `14` but has no row"]),
    (after(VV, "| N1 | Test | TC104 | 4 |", "| R9 | Test | TC104 | 4 |"), ["R9 has a row but is not a requirement"]),
    (after(VV, "| N1 | Test | TC104 | 4 |", "| N1 | Test | TC104 | 4 |"), ["N1 has more than one row"]),
    (swap(VV, "TC101, TC102 | 2", "TC101 | 2"), ["TC102 names R1 in `01` but is not listed"]),
    (swap(VV, "| TC103 | 3", "| TC103, TC104 | 4"), ["TC104 listed here but `01` doesn't give it to D1"]),
    (swap(VV, "| TC104 | 4", "| TC104 | 3"), ["N1 is finished in Block 3, but TC104 is due later"]),
    (swap(VV, "| 3 | TC103 |\n", ""), ["TC103 in `01` but in no block"]),
    (swap(VV, "| 3 | TC103 |", "| 3 | TC103, TC105 |"), ["TC105 in `Test cases by block` but not in `01`"]),
    (swap(VV, "| 3 | TC103 |", "| 3 | TC103, TC104 |"), ["TC104 is listed twice, in Block 3 and Block 4"]),
])
def test_the_documents_disagree(vv, words):
    only(run(vv=vv)[1], "B", *words)


def test_a_new_requirement_needs_a_row():
    only(run(reqs=REQS + "- **R17** New.\n")[1], "B", "R17 is in `14` but has no row")
    only(run(reqs=REQS + "- R17 New, not bold.\n")[1], "B", "R17 is in `14` but has no row")


def test_a_requirement_without_a_test_case():
    problems = run(vv=swap(VV, "| D1 | Test | TC103 | 3 |", "| D1 | Test | - | 3 |"))[1]
    assert "B: D1 has no test case" in problems


def test_a_req_column_that_names_nothing_real():
    only(run(cases=swap(CASES, "| D1 |", "| D1, D9 |"))[1], "B", "D9")


# --- C: a block can't close early --------------------------------------------
CLOSED_3 = after(VV, "| 2 | before this rule | - | - | - |", SIGN_3)
WALKED = swap(CLOSED_3, "| Result |\n|---|---|---|---|---|\n\n", f"| Result |\n|---|---|---|---|---|\n{WALK_S1}\n\n")
SRC_3 = SRC + "def test_tc103_c(): pass\n"


@pytest.mark.parametrize("current", ["3", "4"])
def test_a_block_that_closes_properly(current):
    vv = swap(WALKED, "|---|\n| 3 |", f"|---|\n| {current} |")
    res, problems = run(SRC_3, vv=vv)
    assert problems == []
    assert {r["requirement"]: r["status"] for r in res["requirements"]} == {
        "R1": "finished", "S1": "finished", "D1": "finished", "N1": "not started"}


def test_the_next_block_without_a_sign_off():
    vv = swap(swap(WALKED, SIGN_3 + "\n", ""), "|---|\n| 3 |", "|---|\n| 4 |")
    only(run(SRC_3, vv=vv)[1], "C", "current block is 4, but Block 3 has no sign-off")


def test_blocks_0_to_2_need_their_row_too():
    only(run(vv=swap(VV, "| 1 | before this rule | - | - | - |\n", ""))[1], "C", "Block 1 has no sign-off")


@pytest.mark.parametrize("row", [
    "| 3 | before this rule | - | - | - |",
    "| 3 | 23 Dec 2026 | Coddy | 3 situations | right |",
    "| 3 | soon | Samy | 3 situations | right |",
    "| 3 | 23 Dec 2026 | Samy | - | right |",
    "| 3 | 23 Dec 2026 | Samy | 3 situations | |",
])
def test_a_sign_off_row_that_is_not_one(row):
    only(run(SRC_3, vv=swap(WALKED, SIGN_3, row))[1], "C", "sign-off row for Block 3 is not a sign-off")


def test_a_sign_off_ahead_of_the_current_block():
    only(run(SRC_3 + "# TC104: d\ndef test_d(): pass\n", old=("test_a", "test_tc102_b", "test_d"),
             vv=after(WALKED, SIGN_3, SIGN_3.replace("| 3 |", "| 4 |")))[1], "C", "Block 4 is signed off, but the current block is 3")


def test_a_closed_block_needs_its_test_cases():
    only(run(vv=WALKED)[1], "C", "Block 3 is closed, but no test names TC103")
    vv = swap(swap(CLOSED_3, SIGN_3 + "\n", ""), "|---|\n| 3 |", "|---|\n| 4 |")
    assert "C: Block 3 is behind the current block, but no test names TC103" in run(vv=vv)[1]
    only(run("def test_tc102_b(): pass")[1], "C", "Block 1 is closed, but no test names TC101")  # not excused


@pytest.mark.parametrize("outcome", ["fail", "skip"])
def test_a_closed_block_needs_them_to_pass(outcome):
    only(run(results={"test_a": outcome})[1], "C", "Block 1 is closed, but no test that ran and passed names TC101")


def test_every_parameter_has_to_pass():
    units = rules.test_units("def test_tc101_a(): pass", "tests/test_x.py")
    good = {"tests.test_x::test_tc101_a[1]": "pass", "tests.test_x::test_tc101_a[a::b]": "pass"}
    assert rules._passing(units, good) == {0}
    assert rules._passing(units, good | {"tests.test_x::test_tc101_a[2]": "fail"}) == set()
    assert rules._passing(units, {"tests.test_y::test_tc101_a": "pass"}) == set()


def test_a_state_machine_counts_only_if_pytest_runs_it():
    machine = "# TC101: a\nclass M(RuleBasedStateMachine): pass\n"
    only(run(machine + "def test_tc102_b(): pass", old=("M", "test_tc102_b"))[1], "C", "ran and passed names TC101")
    assert run(machine + "TestM = M.TestCase\ndef test_tc102_b(): pass", old=("M", "test_tc102_b"))[1] == []


def test_a_closed_block_needs_its_walkthroughs():
    only(run(SRC_3, vv=CLOSED_3)[1], "C", "Block 3 is closed, but S1 has no walkthrough row")


@pytest.mark.parametrize("row, words", [
    ("| S1 | 23 Dec 2026 | Samy | - | works |", "not filled in"),
    ("| D1 | 23 Dec 2026 | Samy | tapped | works |", "not a `Test + walkthrough` requirement"),
])
def test_a_walkthrough_row_that_is_not_one(row, words):
    problems = run(SRC_3, vv=swap(WALKED, WALK_S1, row))[1]
    assert words in problems[0]
    assert "C: Block 3 is closed, but S1 has no walkthrough row" in problems


def test_a_new_test_for_a_later_block():
    src = SRC + "def test_tc104_d(): pass"
    only(run(src)[1], "C", "names TC104, due in Block 4; the current block is 3")
    assert run(src, old=("test_a", "test_tc102_b", "test_tc104_d"))[1] == []


# --- D: the report ------------------------------------------------------------
def test_the_report_says_where_each_requirement_stands():
    res, _ = run(SRC + "# D1: named directly, not through its test case\ndef test_d(): pass", old=("test_d",))
    assert rules.requirement_lines(res) == [
        "R1  finished",
        "S1  partly covered  walkthrough; Block 3 to close",
        "D1  partly covered  missing TC103; Block 3 to close",
        "N1  not started     missing TC104; Block 4 to close"]
    assert "requirements: 1 finished, 2 started, 1 not started; Block 3: 0 of 1 test cases named" in rules.summary(res)


# --- E: a document that can't be read is red -----------------------------------
def test_a_missing_16():
    only(run(vv=None)[1], "E", "missing, or it can't be read")


@pytest.mark.parametrize("vv", [
    "",
    swap(VV, "## Requirements [gate]", "## Requirements"),
    swap(VV, "| Block | Test cases |", "| Test cases | Block |"),
    swap(VV, "| 2 | TC102 |\n", "\n| 2 | TC102 |\n"),
    swap(VV, "| 2 | TC102 |", "| 2 | TC102 | x |"),
    swap(VV, "| 2 | TC102 |", "| two | TC102 |"),
    swap(VV, "| 2 | TC102 |", "| 2 | TC102; TC103 |"),
    swap(VV, "|---|\n| 3 |", "|---|"),
    swap(VV, "|---|\n| 3 |", "|---|\n| 3 |\n| 4 |"),
    swap(VV, "| D1 | Test |", "| D1 | Test and walkthrough |"),
])
def test_a_16_that_cannot_be_read(vv):
    assert any(p.startswith("E:") for p in run(vv=vv)[1])


@pytest.mark.parametrize("docs", [{"cases": None}, {"cases": "nothing"}, {"reqs": None}, {"reqs": "nothing"}])
def test_a_missing_01_or_14(docs):
    assert run(**docs)[1]
