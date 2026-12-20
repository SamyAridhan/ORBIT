"""Structural rule from AGENTS_BACKEND.md section 4 and module 03: agent code — and the
real data it uses — never imports from simulation/. The simulator feeds ORBIT through
the same interfaces real sources use; nothing ORBIT runs may know it exists.
(Added with Block 2 Task 1, when the route map moved out of simulation/. Block 2 Task 7
adds demand/: ORBIT's own `expected` number must work with the simulator switched off.)
"""

import ast
import pathlib

import pytest

BACKEND = pathlib.Path(__file__).resolve().parent.parent
GUARDED = ["agents", "contracts", "route_map", "demand"]


def _imported_top_level_modules(path: pathlib.Path) -> set[str]:
    tree = ast.parse(path.read_text(), filename=str(path))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module.split(".")[0])
    return names


# no requirement: structural guard (AGENTS_BACKEND.md section 4) — ORBIT code never imports the simulator
@pytest.mark.parametrize("folder", GUARDED)
def test_nothing_orbit_runs_imports_from_simulation(folder):
    files = sorted((BACKEND / folder).rglob("*.py"))
    assert files, f"no Python files found under {folder}/"
    offenders = [str(f.relative_to(BACKEND)) for f in files
                 if "simulation" in _imported_top_level_modules(f)]
    assert offenders == []


# no requirement: structural guard (Block 2 task 1) — the route map is real data, kept out of simulation/
def test_the_route_map_is_no_longer_under_simulation():
    assert (BACKEND / "route_map" / "campus_graph.py").is_file()
    assert not (BACKEND / "simulation" / "campus_graph.py").exists()
