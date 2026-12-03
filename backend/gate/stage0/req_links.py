"""Stage 0 step 8: which tests name a requirement or TC ID, and which requirements have no test."""
import ast, pathlib, re, sys
from collections import defaultdict
tests_dir, req_file, tc_file = map(pathlib.Path, sys.argv[1:4])
REQ = r"(?:S[1-9]|D[1-5]|M[1-8]|R1[0-6]|R[1-9]|N[1-9])"
id_re = re.compile(rf"\b(TC1\d\d|TC0?\d\d?|{REQ})\b")
reqs = re.findall(rf"^- \*\*({REQ})\*\*", req_file.read_text(), re.M)
tc_to_req = {}
for line in tc_file.read_text().splitlines():
    m = re.match(r"^\| (TC1\d\d) \|", line)
    if m:
        tc_to_req[m.group(1)] = re.findall(rf"\b{REQ}\b", line.rsplit("|", 2)[-2])
units, linked = [], defaultdict(list)
for f in sorted(tests_dir.glob("test_*.py")):
    src = f.read_text(); lines = src.splitlines(); tree = ast.parse(src)
    for node in tree.body:
        is_test = isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
        is_machine = isinstance(node, ast.ClassDef) and any(getattr(b, "id", "") == "RuleBasedStateMachine" for b in node.bases)
        if not (is_test or is_machine):
            continue
        first = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
        above = []
        i = first - 2
        while i >= 0 and lines[i].lstrip().startswith("#"):
            above.insert(0, lines[i]); i -= 1
        aliases = [t.id for a in tree.body if isinstance(a, ast.Assign) and isinstance(a.value, ast.Attribute)
                   and a.value.attr == "TestCase" and getattr(a.value.value, "id", "") == node.name
                   for t in a.targets if isinstance(t, ast.Name)] if is_machine else []
        text = "\n".join(above) + "\n" + node.name + "\n" + " ".join(aliases) + "\n" + ast.get_source_segment(src, node)
        found = set(id_re.findall(text)) | {m for a in aliases for m in re.findall(r"TC1\d\d", a)}
        ids = sorted(m for m in found if m in tc_to_req or m in reqs or m.startswith("TC"))
        units.append((f.name, node.name, ids))
        for i_ in ids:
            for r in ([i_] if i_ in reqs else tc_to_req.get(i_, [])):
                linked[r].append(f"{f.name}::{node.name}")
with_id = [u for u in units if u[2]]
print(f"test units (test functions + state machines): {len(units)}")
print(f"  name a TC or requirement ID: {len(with_id)}   name none: {len(units) - len(with_id)}")
per_file = defaultdict(lambda: [0, 0])
for f, n, ids in units:
    per_file[f][0] += 1; per_file[f][1] += bool(ids)
for f, (t, w) in sorted(per_file.items()):
    print(f"    {f:<30} {w}/{t} name an ID")
print("\nIDs named, with how many tests name each:")
counts = defaultdict(int)
for _, _, ids in units:
    for i_ in ids: counts[i_] += 1
print("  " + ", ".join(f"{k} x{v}" for k, v in sorted(counts.items())))
old = sorted(k for k in counts if re.fullmatch(r"TC0?\d\d?", k))
if old: print(f"  NOTE retired TC01-TC17 numbering still named: {old}")
print(f"\nrequirements in module 14: {len(reqs)}")
print(f"  with at least one test (directly or through a TC): {len([r for r in reqs if linked[r]])}")
print("  " + ", ".join(f"{r} ({len(set(linked[r]))})" for r in reqs if linked[r]))
print(f"  with no test: {len([r for r in reqs if not linked[r]])}")
print("  " + ", ".join(r for r in reqs if not linked[r]))
