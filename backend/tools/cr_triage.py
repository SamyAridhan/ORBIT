"""Read a cosmic-ray session and give the gate's three mutation numbers.

Block 1 Testing Session tooling, extended for gate Stage 0 (docs_modules/15, Section 0B).

Usage (run with the dev venv's python, from backend/):
  python -I tools/cr_triage.py SESSION.sqlite SRC_ROOT [options]

  --skip-annotations   Before a run: mark every mutant whose position is inside a type
                       annotation as SKIPPED (the way cosmic-ray's own filters do), so
                       `cosmic-ray exec` never runs it. Exclusion row E-HINT.
  --exclusions FILE    Read gate/exclusions.md and leave its approved survivors out of
                       the third number.
  --diffs              Print the diff of each survivor still to review.
  --reset-other        Delete the results of survivors still to review, so `cosmic-ray
                       exec` re-runs exactly those (to check that new tests kill them).
  --json OUT           Also write the numbers and the survivors to review as JSON.

Counting. Every number is computed here from the raw results, never taken from
`cr-report`: cosmic-ray's own WorkResult.is_killed treats any outcome that is not
"survived" as killed, so a SKIPPED mutant would count as killed in its percentage.
  killed   = test outcome KILLED (a timeout is reported separately and counted with it,
             as the gate prompt's Section 5 formula says)
  incompetent = a mutant that could not run at all (cosmic-ray could not apply it or could
             not start the test command). Reported on its own and left out of every
             total (Samy, 17 Dec 2026), so that
               killed + timed out + survived + type-hint + incompetent = generated
  raw          = killed / (every mutant - incompetent)
  no hints     = killed / (every mutant - incompetent - type-hint mutants)
  no excluded  = killed / (every mutant - incompetent - type-hint mutants - approved survivors)

Paths. cosmic-ray writes module paths with the platform's separator (a backslash on Windows);
exclusion rows may use either. Both are compared and reported with `/`.
"""
import argparse
import ast
import json
import pathlib
import re
import sqlite3
from collections import Counter, defaultdict

ap = argparse.ArgumentParser()
ap.add_argument("session")
ap.add_argument("src_root")
ap.add_argument("--skip-annotations", action="store_true")
ap.add_argument("--exclusions")
ap.add_argument("--diffs", action="store_true")
ap.add_argument("--reset-other", action="store_true")
ap.add_argument("--json")
args = ap.parse_args()
root = pathlib.Path(args.src_root)


def norm(path):
    return (path or "").replace("\\", "/")


def annotation_spans(module_path):
    src = (root / norm(module_path)).read_text()
    tree = ast.parse(src)
    future = any(isinstance(n, ast.ImportFrom) and n.module == "__future__"
                 and any(a.name == "annotations" for a in n.names) for n in tree.body)
    spans = []
    for n in ast.walk(tree):
        anns = []
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            a = n.args
            anns += [x.annotation for x in a.posonlyargs + a.args + a.kwonlyargs if x.annotation]
            anns += [x.annotation for x in (a.vararg, a.kwarg) if x is not None and x.annotation]
            if n.returns:
                anns.append(n.returns)
        elif isinstance(n, ast.AnnAssign):
            anns.append(n.annotation)
        spans += [((x.lineno, x.col_offset), (x.end_lineno, x.end_col_offset)) for x in anns]
    return future, spans, src.splitlines()


db = sqlite3.connect(args.session)
specs = db.execute("""select job_id, module_path, operator_name, start_pos_row, start_pos_col,
                             definition_name from mutation_specs""").fetchall()
info = {}
for mod in {s[1] for s in specs}:
    info[mod] = annotation_spans(mod)


def in_annotation(mod, row, col):
    future, spans, _ = info[mod]
    return future and any(s <= (row, col) < e for s, e in spans)


hint_jobs = {s[0] for s in specs if in_annotation(s[1], s[3], s[4])}

if args.skip_annotations:
    from cosmic_ray.work_db import WorkDB, use_db
    from cosmic_ray.work_item import WorkerOutcome, WorkResult
    done = {r[0] for r in db.execute("select job_id from work_results")}
    todo = sorted(hint_jobs - done)
    db.close()
    with use_db(args.session, WorkDB.Mode.open) as work_db:
        for job_id in todo:
            work_db.set_result(job_id, WorkResult(worker_outcome=WorkerOutcome.SKIPPED,
                                                  output="type-hint mutant: E-HINT"))
    print(f"marked {len(todo)} type-hint mutants as SKIPPED (of {len(specs)} generated)")
    db = sqlite3.connect(args.session)

# ---- approved exclusions -------------------------------------------------
rows = []
if args.exclusions:
    text = pathlib.Path(args.exclusions).read_text()
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 8 and re.fullmatch(r"E-\d+", cells[0]):
            rows.append({"id": cells[0], "file": cells[1], "original": cells[2].strip("`"),
                         "mutated": cells[3].strip("`"), "operator": cells[4]})

results = {r[0]: r for r in db.execute(
    "select job_id, worker_outcome, test_outcome, output, diff from work_results")}
spec_by_job = {s[0]: s for s in specs}


def mutated_line(diff):
    plus = [l[1:].strip() for l in (diff or "").splitlines() if l.startswith("+") and not l.startswith("+++")]
    return plus[0] if len(plus) == 1 else None


def matching_row(job):
    _, mod, op, row, col, _ = spec_by_job[job]
    original = info[mod][2][row - 1].strip()
    mutated = mutated_line(results[job][4])
    for r in rows:
        if norm(r["file"]) == norm(mod) and r["operator"] == op and r["original"] == original and r["mutated"] == mutated:
            return r["id"]
    return None


def up(x):
    return (x or "").upper()


total = len(specs)
pending = [j for j in spec_by_job if j not in results]
outcome = Counter((up(results[j][1]), up(results[j][2])) for j in results)
skipped = [j for j in results if up(results[j][1]) == "SKIPPED"]
incompetent = [j for j in results if j not in skipped and (
    up(results[j][2]) == "INCOMPETENT" or up(results[j][1]) in ("EXCEPTION", "NO_TEST"))]
timeouts = [j for j in results if j not in skipped and j not in incompetent
            and ("TIMEOUT" in up(results[j][3]) or up(results[j][1]) == "ABNORMAL")]
killed = [j for j in results if up(results[j][2]) == "KILLED" and j not in timeouts and j not in incompetent]
survived = [j for j in results if up(results[j][2]) == "SURVIVED" and j not in incompetent]
hints_total = len(hint_jobs)
surv_hint = [j for j in survived if j in hint_jobs]
surv_other = [j for j in survived if j not in hint_jobs]
excluded = {j: matching_row(j) for j in surv_other}
excluded = {j: rid for j, rid in excluded.items() if rid}
to_review = [j for j in surv_other if j not in excluded]

hit = len(killed) + len(timeouts)
den_raw = total - len(incompetent)
den_hint = den_raw - hints_total
den_excl = den_hint - len(excluded)
pct = lambda a, b: round(100 * a / b, 1) if b else None

print(f"mutants generated: {total}   results: {len(results)}   pending: {len(pending)}")
print(f"outcomes (worker, test): {dict(outcome)}")
print(f"killed {len(killed)}, timed out {len(timeouts)}, survived {len(survived)}, "
      f"incompetent {len(incompetent)}, skipped {len(skipped)}")
print(f"type-hint mutants: {hints_total} (skipped up front {len([j for j in skipped if j in hint_jobs])}, "
      f"ran and survived {len(surv_hint)})")
print(f"approved exclusions matched: {len(excluded)} {dict(Counter(excluded.values()))}")
print(f"survivors still to review: {len(to_review)}")
adds_up = len(killed) + len(timeouts) + len(surv_other) + hints_total + len(incompetent) == total
print(f"killed {len(killed)} + timed out {len(timeouts)} + survived {len(surv_other)} "
      f"(approved {len(excluded)}, to review {len(to_review)}) + type-hint {hints_total} "
      f"+ incompetent {len(incompetent)} {'=' if adds_up else '!='} generated {total}"
      + ("" if adds_up else "   <- DOES NOT ADD UP: pending, unclassified or type-hint mutants that ran"))
print(f"score raw:          {hit}/{den_raw} = {pct(hit, den_raw)}%")
print(f"score no hints:     {hit}/{den_hint} = {pct(hit, den_hint)}%")
print(f"score no excluded:  {hit}/{den_excl} = {pct(hit, den_excl)}%")
if pending:
    print(f"NOTE: {len(pending)} mutants have no result yet — these numbers are not final")

by_file = defaultdict(lambda: Counter())
for j, s in spec_by_job.items():
    f = by_file[s[1]]
    f["generated"] += 1
    if j in hint_jobs: f["hints"] += 1
    if j in killed or j in timeouts: f["killed"] += 1
    if j in incompetent: f["incompetent"] += 1
    if j in excluded: f["excluded"] += 1
    if j in to_review: f["review"] += 1
print("\nper file:")
for mod, f in sorted(by_file.items()):
    d = f["generated"] - f["hints"] - f["excluded"] - f["incompetent"]
    print(f"  {norm(mod):<28} generated {f['generated']:>4}  hints {f['hints']:>4}  killed {f['killed']:>4}  "
          f"excluded {f['excluded']:>3}  incompetent {f['incompetent']:>3}  to review {f['review']:>3}  score no excluded {pct(f['killed'], d)}%")

print("\n=== survivors still to review ===")
for j in sorted(to_review, key=lambda j: (spec_by_job[j][1], spec_by_job[j][3], spec_by_job[j][4], spec_by_job[j][2])):
    _, mod, op, row, col, name = spec_by_job[j]
    print(f"{norm(mod)} L{row}:{col} {op} [{name or ''}] job={j[:8]}")
    if args.diffs:
        print("\n".join("    " + l for l in (results[j][4] or "").splitlines()
                        if l.startswith(("+", "-")) and not l.startswith(("+++", "---"))))

if args.reset_other and to_review:
    db.executemany("delete from work_results where job_id = ?", [(j,) for j in to_review])
    db.commit()
    print(f"\nreset {len(to_review)} results; `cosmic-ray exec` will re-run them")

if args.json:
    pathlib.Path(args.json).write_text(json.dumps({
        "generated": total, "results": len(results), "pending": len(pending),
        "killed": len(killed), "timed_out": len(timeouts), "survived": len(survived),
        "incompetent": len(incompetent), "skipped": len(skipped), "type_hint": hints_total,
        "survived_not_hint": len(surv_other), "adds_up": adds_up,
        "excluded": len(excluded), "to_review": len(to_review),
        "score_raw_pct": pct(hit, den_raw), "score_no_hints_pct": pct(hit, den_hint),
        "score_no_excluded_pct": pct(hit, den_excl),
        "per_file": {norm(m): dict(f) for m, f in by_file.items()},
        "incompetent_mutants": [{"file": norm(spec_by_job[j][1]), "line": spec_by_job[j][3],
                                 "operator": spec_by_job[j][2],
                                 "why": (results[j][3] or "").strip().splitlines()[-1:]} for j in incompetent],
        "survivors_to_review": [{"file": norm(spec_by_job[j][1]), "line": spec_by_job[j][3],
                                 "operator": spec_by_job[j][2], "diff": results[j][4]} for j in to_review],
    }, indent=2))
