"""The requirement check's rules (docs_modules/16_VERIFICATION_VALIDATION.md; Samy, 23 Dec 2026).

`gate/run` reads the files and calls `check`. Nothing here touches git, the disk or pytest, so
every rule can be tested on small made-up texts: `python -m pytest gate/tests` from backend/.

  A  only real IDs count, and only in the comment above a test (before the first colon) or in its name
  B  every requirement in `14` and every test case in `01` has its place in `16`, and they agree
  C  a block closes only with Samy's sign-off, passing tests for its test cases, and walkthroughs
  D  per requirement: finished, partly covered or not started, and the test cases still missing

What this can't see: that a test naming TC112 really checks TC112.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from datetime import datetime

CASES = "../docs_modules/01_AGENT_DESIGN.md"
REQUIREMENTS = "../docs_modules/14_SYSTEM_REQUIREMENTS.md"
VV = "../docs_modules/16_VERIFICATION_VALIDATION.md"

# What an ID looks like. Whether it exists is only ever answered by `01` and `14`.
ID_SHAPE = re.compile(r"\b(TC\d+|[SDMRN]\d+)\b")
REQ_LINE = re.compile(r"\s*(?:[-*+]|\d+\.)\s+\**([SDMRN]\d+)\b")
NO_REQ = re.compile(r"no requirement:[ \t]*(\S.*)")

BEFORE_THE_RULE = "before this rule"
EXCUSED_FROM_SIGN_OFF = {0, 1, 2}  # closed before 23 Dec 2026; not excused from their test cases
TEST, WALK = "Test", "Test + walkthrough"
HEADERS = {
    "Current block": ["Current block"],
    "Requirements": ["Requirement", "Checked by", "Test cases", "Finished in block"],
    "Test cases by block": ["Block", "Test cases"],
    "Walkthroughs": ["Requirement", "Date", "Who", "What was done and seen", "Result"],
    "Block sign-off": ["Block", "Closed", "Signed by", "Situations shown", "Result"],
}


def id_key(i: str):
    m = re.match(r"([A-Z]+)(\d+)", i)
    return "SDMRN".find(m[1]), int(m[2])


def _join(ids) -> str:
    return ", ".join(sorted(ids, key=id_key))


# ---------------------------------------------------------------------------
# Tests: which IDs each one names, and whether it ran and passed
# ---------------------------------------------------------------------------
@dataclass
class Unit:
    """One test: a test function, a method of a Test class, or a Hypothesis state machine."""
    file: str
    name: str
    line: int
    ids: list[str]                    # named above it or in its name, real or not
    body_ids: list[str]               # anywhere else in it: they don't count
    no_requirement: str | None
    runs_as: set[tuple[str, str]]     # (junit classname, test name without its [parameters])
    new: bool = True


def _comment_above(node, lines) -> str:
    i = min([node.lineno] + [d.lineno for d in node.decorator_list]) - 2
    above = []
    while i >= 0 and lines[i].lstrip().startswith("#"):
        above.insert(0, lines[i].strip().lstrip("#").strip())
        i -= 1
    return "\n".join(above)


def _ids_in_name(name: str) -> list[str]:
    """`test_tc141_r2_...` names TC141 and R2. A requirement counts only right after `test_`,
    because `..._and_s1_is_the_one_spare` is a bus and `..._not_n24` a stop. TC can only mean one thing."""
    ids, leading = [], True
    for word in name.split("_")[1:]:
        leading = leading and bool(re.fullmatch(r"tc\d+|[sdmrn]\d+", word))
        if leading or re.fullmatch(r"tc\d+", word):
            ids.append(word.upper())
    return ids


def test_units(src: str, file: str) -> list[Unit]:
    tree = ast.parse(src)
    lines = src.splitlines()
    module = file.removesuffix(".py").replace("/", ".")
    units = {}

    def add(node, name, name_ids, runs_as):
        above = _comment_above(node, lines)
        head = above.split(":", 1)[0] if ":" in above else ""
        ids = list(dict.fromkeys(ID_SHAPE.findall(head) + name_ids))
        text = above + "\n" + "\n".join(lines[node.lineno - 1:node.end_lineno])
        reason = NO_REQ.search(text)
        units[name] = Unit(file, name, node.lineno, ids,
                           [i for i in dict.fromkeys(ID_SHAPE.findall(text)) if i not in ids],
                           reason[1].strip() if reason else None, runs_as)

    functions = (ast.FunctionDef, ast.AsyncFunctionDef)
    for node in tree.body:
        if isinstance(node, functions) and node.name.startswith("test_"):
            add(node, node.name, _ids_in_name(node.name), {(module, node.name)})
        elif isinstance(node, ast.ClassDef) and any(getattr(b, "id", "") == "RuleBasedStateMachine" for b in node.bases):
            # pytest runs a state machine through `TestTC150Name = Name.TestCase`.
            aliases = [t.id for a in tree.body if isinstance(a, ast.Assign) and isinstance(a.value, ast.Attribute)
                       and a.value.attr == "TestCase" and getattr(a.value.value, "id", "") == node.name
                       for t in a.targets if isinstance(t, ast.Name)]
            add(node, node.name, [i for a in aliases for i in re.findall(r"TC\d+", a)],
                {(f"{module}.{a}", "runTest") for a in aliases})
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for m in node.body:
                if isinstance(m, functions) and m.name.startswith("test_"):
                    add(m, f"{node.name}::{m.name}", _ids_in_name(m.name), {(f"{module}.{node.name}", m.name)})
    return list(units.values())


def _passing(units: list[Unit], outcomes: dict[str, str]) -> set[int]:
    """Indexes of the units that ran and passed, every parameter of them."""
    seen: dict[tuple[str, str], list[str]] = {}
    for key, outcome in outcomes.items():
        classname, _, name = key.partition("::")
        seen.setdefault((classname, name.split("[", 1)[0]), []).append(outcome)
    good = set()
    for n, u in enumerate(units):
        results = [o for run in u.runs_as for o in seen.get(run, [])]
        if results and all(o == "pass" for o in results):
            good.add(n)
    return good


# ---------------------------------------------------------------------------
# The three documents
# ---------------------------------------------------------------------------
@dataclass
class Problems:
    """Things to fix. A document that can't be read fully is always one of them, never skipped."""
    items: list[dict] = field(default_factory=list)

    def add(self, rule, file, line, what, next_):
        self.items.append({"check": "requirement", "rule": rule, "file": file, "line": line,
                           "what": what, "next": next_})


def _cells(line: str) -> list[str]:
    inner = line.strip().removeprefix("|").removesuffix("|")
    return [c.strip().strip("*`").strip() for c in re.split(r"(?<!\\)\|", inner)]


def _tables(lines: list[str], first_line: int = 1) -> list[tuple[list[str], list[tuple[int, list[str]]]]]:
    """Every markdown table: (header, [(line number, cells)])."""
    tables, block = [], []
    for n, line in enumerate([*lines, ""], first_line):
        if line.lstrip().startswith("|"):
            block.append((n, _cells(line)))
        elif block:
            ruled = len(block) > 1 and all(re.fullmatch(r":?-+:?", c) for c in block[1][1])
            tables.append((block[0][1], block[2:] if ruled else block[1:]))
            block = []
    return tables


def read_cases(text: str | None, p: Problems) -> dict[str, set[str]]:
    """`01`: test case -> the requirements in its Req column."""
    if text is None:
        p.add("A", CASES, None, "missing, or it can't be read, so no test case ID can be checked", "restore the file")
        return {}
    cases = {}
    for header, rows in _tables(text.splitlines()):
        if header[0] != "TC" or header[-1] != "Req":
            continue
        for n, cells in rows:
            if len(cells) != len(header) or not re.fullmatch(r"TC\d+", cells[0]):
                p.add("A", CASES, n, "this row of a test case table can't be read",
                      f"give it {len(header)} cells, the first one a single TC number")
            elif cells[0] in cases:
                p.add("A", CASES, n, f"{cells[0]} is in the test case tables twice", "keep one")
            else:
                cases[cells[0]] = set(ID_SHAPE.findall(cells[-1]))
    if not cases:
        p.add("A", CASES, None, "no test case table (TC | ... | Req) found", "restore the tables")
    return cases


def read_requirements(text: str | None, p: Problems) -> list[str]:
    """`14`: the requirement IDs, in its order."""
    if text is None:
        p.add("A", REQUIREMENTS, None, "missing, or it can't be read, so no requirement ID can be checked",
              "restore the file")
        return []
    found = []
    for n, line in enumerate(text.splitlines(), 1):
        m = REQ_LINE.match(line)
        if m and m[1] in found:
            p.add("A", REQUIREMENTS, n, f"{m[1]} is listed twice", "keep one, or give the new one its own number")
        elif m:
            found.append(m[1])
    if not found:
        p.add("A", REQUIREMENTS, None, "no requirement line (`- **R1** ...`) found", "restore the list")
    return found


@dataclass
class Plan:
    """`16`, read. `ok` is False when a whole table couldn't be: rules B and C then wait for the fix."""
    ok: bool = True
    current: int | None = None
    requirements: dict[str, tuple[int, str, set[str], int]] = field(default_factory=dict)  # line, how, cases, block
    due: dict[str, int] = field(default_factory=dict)                # test case -> block
    walked: set[str] = field(default_factory=set)
    signed: set[int] = field(default_factory=set)


def _is_date(s: str) -> bool:
    for f in ("%d %b %Y", "%d %B %Y", "%Y-%m-%d"):
        try:
            datetime.strptime(s, f)
            return True
        except ValueError:
            pass
    return False


def _filled(*cells: str) -> bool:
    return all(re.search(r"\w", c) for c in cells)


def read_plan(text: str | None, p: Problems) -> Plan:
    plan = Plan()

    def bad(line, what, next_, rule="E"):
        p.add(rule, VV, line, what, next_)

    def unreadable(line, what, next_):
        plan.ok = False
        bad(line, what, next_)

    if text is None:
        unreadable(None, "missing, or it can't be read: without it no requirement or block can be checked",
            "restore docs_modules/16_VERIFICATION_VALIDATION.md")
        return plan

    lines = text.splitlines()
    heads = [(n, re.match(r"(#{1,2})\s+(.*)", line)) for n, line in enumerate(lines)]
    heads = [(n, m[2].strip()) for n, m in heads if m]
    rows: dict[str, list[tuple[int, list[str]]]] = {}
    for title, header in HEADERS.items():
        at = [k for k, (_, h) in enumerate(heads) if h == f"{title} [gate]"]
        if len(at) != 1:
            unreadable(None, f"{'no' if not at else 'more than one'} heading `## {title} [gate]`", "keep exactly one")
            continue
        start = heads[at[0]][0]
        end = heads[at[0] + 1][0] if at[0] + 1 < len(heads) else len(lines)
        tables = _tables(lines[start:end], start + 1)
        if len(tables) != 1 or tables[0][0] != header:
            unreadable(start + 1, f"`{title}` needs exactly one table, with the columns {' | '.join(header)}",
                "restore the header; a blank line inside a table splits it in two")
            continue
        rows[title] = []
        for n, cells in tables[0][1]:
            if len(cells) == len(header):
                rows[title].append((n, cells))
            else:
                bad(n, f"a row of `{title}` has {len(cells)} cells, not {len(header)}", "fix the row")

    def number(n, cell):
        if re.fullmatch(r"\d+", cell):
            return int(cell)
        bad(n, f"`{cell}` is not a block number", "write the block as a plain number")
        return None

    def case_list(n, cell):
        parts = [c.strip() for c in cell.split(",") if c.strip(" -")]
        for c in parts:
            if not re.fullmatch(r"TC\d+", c):
                bad(n, f"`{c}` is not a test case ID", "list test cases as TC101, TC102, ...")
        return [c for c in parts if re.fullmatch(r"TC\d+", c)]

    current = rows.get("Current block", [])
    if len(current) == 1:
        plan.current = number(current[0][0], current[0][1][0])
    elif "Current block" in rows:
        unreadable(None, f"`Current block` has {len(current)} rows, not one", "name one block")

    for n, (req, how, cases, block) in rows.get("Requirements", []):
        b, listed = number(n, block), case_list(n, cases)
        if how not in (TEST, WALK):
            bad(n, f"{req} is checked by `{how}`", f"write `{TEST}` or `{WALK}`")
        if req in plan.requirements:
            bad(n, f"{req} has more than one row", "keep one", "B")
        elif b is not None:
            plan.requirements[req] = (n, how, set(listed), b)

    blocks = set()
    for n, (block, cases) in rows.get("Test cases by block", []):
        b = number(n, block)
        if b in blocks:
            bad(n, f"Block {b} has more than one row", "put its test cases in one row", "B")
        blocks.add(b)
        for c in case_list(n, cases):
            if c in plan.due:
                bad(n, f"{c} is listed twice, in Block {plan.due[c]} and Block {b}", "keep it in one block", "B")
            elif b is not None:
                plan.due[c] = b

    for n, (req, date, who, what, result) in rows.get("Walkthroughs", []):
        if plan.requirements and plan.requirements.get(req, (0, ""))[1] != WALK:
            bad(n, f"a walkthrough for `{req}`, which is not a `{WALK}` requirement", "fix the ID or the row", "C")
        elif not (_is_date(date) and _filled(who, what, result)):
            bad(n, f"the walkthrough row for {req} is not filled in",
                "it needs a date (23 Dec 2026), who, what was done and seen, and the result", "C")
        else:
            plan.walked.add(req)

    for n, (block, closed, signer, shown, result) in rows.get("Block sign-off", []):
        b = number(n, block)
        if b is None:
            continue
        if closed == BEFORE_THE_RULE and b in EXCUSED_FROM_SIGN_OFF:
            plan.signed.add(b)
        elif not (_is_date(closed) and "samy" in signer.lower() and _filled(shown, result)):
            bad(n, f"the sign-off row for Block {b} is not a sign-off", "it needs the date it closed (23 Dec 2026), "
                "Samy as the signer, the situations shown and the result; only Samy signs, Chatty writes the row", "C")
        else:
            plan.signed.add(b)
    return plan


# ---------------------------------------------------------------------------
# The rules
# ---------------------------------------------------------------------------
def _rule_a(units, valid, p):
    for u in units:
        where = f"{u.file}::{u.name}"
        unknown = [i for i in u.ids if valid and i not in valid]
        if unknown:
            p.add("A", u.file, u.line, f"{where} names {_join(unknown)}, which is in neither `01` nor `14`",
                  "name the real ID; if it is a bus or a stop, move it behind the colon or further into the name")
        elif u.new and not u.ids and not u.no_requirement:
            hint = f" ({_join(u.body_ids)} inside the test doesn't count)" if u.body_ids else ""
            p.add("A", u.file, u.line, f"new test names no TC or requirement ID: {where}{hint}",
                  "start the comment above it with the ID and a colon (`# TC141, R2: ...`), or name it "
                  "`test_tc141_...`, or write `# no requirement: <why>`")


def _rule_b(plan, cases, reqs, p):
    fix16 = "Chatty updates `16` (report it, don't edit it)"
    for r in reqs:
        if r not in plan.requirements:
            p.add("B", VV, None, f"{r} is in `14` but has no row in `Requirements`",
                  f"add its row: how it is checked, its test cases, its block. {fix16}")
    for r, (n, _, listed, block) in plan.requirements.items():
        if r not in reqs:
            p.add("B", VV, n, f"{r} has a row but is not a requirement in `14`", f"remove the row. {fix16}")
            continue
        if not listed:
            p.add("B", VV, n, f"{r} has no test case", f"every requirement needs at least one. {fix16}")
        naming = {c for c, rs in cases.items() if r in rs}
        if listed != naming:
            diff = [f"{_join(listed - naming)} listed here but `01` doesn't give it to {r}"] if listed - naming else []
            diff += [f"{_join(naming - listed)} names {r} in `01` but is not listed here"] if naming - listed else []
            p.add("B", VV, n, f"{r}'s test cases don't match `01`: {'; '.join(diff)}", f"make the two agree. {fix16}")
        late = {c for c in listed if plan.due.get(c, block) > block}
        if late:
            p.add("B", VV, n, f"{r} is finished in Block {block}, but {_join(late)} is due later",
                  f"move the test case or the requirement. {fix16}")
    for r in sorted({r for rs in cases.values() for r in rs} - set(reqs), key=id_key):
        p.add("B", CASES, None, f"the Req column names {r}, which is not a requirement in `14`", "fix the ID")
    lost, extra = set(cases) - set(plan.due), set(plan.due) - set(cases)
    if lost:
        p.add("B", VV, None, f"{_join(lost)} in `01` but in no block of `Test cases by block`",
              f"put each in the block it is due in. {fix16}")
    if extra:
        p.add("B", VV, None, f"{_join(extra)} in `Test cases by block` but not in `01`", f"remove or fix. {fix16}")


def _rule_c(plan, units, covered, p):
    if plan.current is None:
        return
    unsigned = [b for b in range(plan.current) if b not in plan.signed]
    if unsigned:
        p.add("C", VV, None, f"the current block is {plan.current}, but Block {', '.join(map(str, unsigned))} "
              "has no sign-off", "Samy signs a block off before the next one starts; Chatty writes the row")
    early = sorted(b for b in plan.signed if b > plan.current)
    if early:
        p.add("C", VV, None, f"Block {', '.join(map(str, early))} is signed off, but the current block is "
              f"{plan.current}", "close the blocks in order")
    named = {i for u in units for i in u.ids}
    for b in sorted(plan.signed | set(range(plan.current))):
        closed = f"Block {b} is {'closed' if b in plan.signed else 'behind the current block'}, but"
        due = {c for c, d in plan.due.items() if d == b} - covered
        for group, why in ((due - named, "no test names"), (due & named, "no test that ran and passed names")):
            if group:
                p.add("C", VV, None, f"{closed} {why} {_join(group)}",
                      "add or fix the test, or keep the block open")
        walks = {r for r, (_, how, _, d) in plan.requirements.items() if d == b and how == WALK} - plan.walked
        if walks and b not in EXCUSED_FROM_SIGN_OFF:
            p.add("C", VV, None, f"{closed} {_join(walks)} has no walkthrough row",
                  "someone uses the screen and Chatty records what happened, or the block stays open")
    for u in units:
        later = {i for i in u.ids if plan.due.get(i, 0) > plan.current}
        if u.new and later:
            blocks = sorted({plan.due[i] for i in later})
            p.add("C", u.file, u.line, f"new test {u.file}::{u.name} names {_join(later)}, due in Block "
                  f"{', '.join(map(str, blocks))}; the current block is {plan.current}",
                  "leave that work until its block starts, or name the requirement if that is what it checks")


def _progress(plan, reqs, covered) -> list[dict]:
    out = []
    for r in reqs:
        if r not in plan.requirements:
            continue
        _, how, listed, block = plan.requirements[r]
        missing = listed - covered
        walk = how == WALK and r not in plan.walked
        closed = block in plan.signed
        status = ("finished" if closed and listed and not missing and not walk
                  else "partly covered" if (listed | {r}) & covered else "not started")
        out.append({"requirement": r, "status": status, "block": block, "block_closed": closed,
                    "missing": sorted(missing, key=id_key), "walkthrough_missing": walk})
    return out


def check(cases_text: str | None, requirements_text: str | None, vv_text: str | None,
          units: list[Unit], outcomes: dict[str, str]) -> tuple[dict, list[dict]]:
    """Apply every rule. `outcomes` maps `junit classname::name` to pass / fail / skip."""
    p = Problems()
    cases, reqs = read_cases(cases_text, p), read_requirements(requirements_text, p)
    plan = read_plan(vv_text, p)
    valid = set(cases) | set(reqs) if cases and reqs else set()
    good = _passing(units, outcomes)
    covered = {i for n, u in enumerate(units) if n in good for i in u.ids}
    _rule_a(units, valid, p)
    if plan.ok and valid:
        _rule_b(plan, cases, reqs, p)
        _rule_c(plan, units, covered, p)

    progress = _progress(plan, reqs, covered)
    due_now = {c for c, b in plan.due.items() if b == plan.current}
    return {
        "test_units": len(units),
        "with_id": sum(any(i in valid for i in u.ids) for u in units),
        "new_tests": sum(u.new for u in units),
        "new_without_id": [f"{u.file}::{u.name}" for u in units if u.new and not u.ids and not u.no_requirement],
        "no_requirement": [{"test": f"{u.file}::{u.name}", "reason": u.no_requirement}
                           for u in units if u.no_requirement],
        "current_block": plan.current,
        "current_block_named": [len(due_now & covered), len(due_now)],
        "requirements": progress,
        "problems": len(p.items),
    }, p.items


def summary(res: dict) -> str:
    """The short table's lines."""
    n = {s: sum(r["status"] == s for r in res["requirements"]) for s in ("finished", "partly covered", "not started")}
    done, due = res["current_block_named"]
    return (f"{res['new_tests']} new tests, {len(res['new_without_id'])} without an ID; "
            f"{res['with_id']}/{res['test_units']} name an ID; {len(res['no_requirement'])} say 'no requirement'\n"
            f"requirements: {n['finished']} finished, {n['partly covered']} started, {n['not started']} not started; "
            f"Block {res['current_block']}: {done} of {due} test cases named; {res['problems']} to fix")


def requirement_lines(res: dict) -> list[str]:
    """One line per requirement for the printed report."""
    out = []
    for r in res["requirements"]:
        need = [f"missing {', '.join(r['missing'])}"] if r["missing"] else []
        need += ["walkthrough"] if r["walkthrough_missing"] else []
        need += [f"Block {r['block']} to close"] if not r["block_closed"] else []
        out.append(f"{r['requirement']:<4}{r['status']:<15} {'; '.join(need)}".rstrip())
    return out
