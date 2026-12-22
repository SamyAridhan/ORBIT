"""How the gate runs pytest where the plain command is not enough (gate/run; Stage 4, Samy, 22 Dec 2026).

As a pytest plugin (-p tools.gate_pytest, from backend/) it adds two Hypothesis profiles, chosen
with --hypothesis-profile. Both generate as many examples as the normal run:

  gate-random    the flaky check. New examples in every run, on CI too: Hypothesis switches to a
                 fixed set of examples when it sees a CI machine (its own "ci" profile). No time
                 limit per example, as in "ci": a slow machine is not a bug.
  gate-mutation  the mutation run. Stops at the first failing example instead of searching for
                 the simplest one: the mutant is already caught. The seed fixes the examples, and
                 no example is remembered from one mutant to the next.

With gate-mutation the state machines (slow) also run last within their own test file. No test is
added or dropped; gate/run checks that before any mutant runs.

As a program it is the mutation run's test command:

  python tools/gate_pytest.py PYTEST_OPTIONS --tests FIRST_FILE [OTHER_FILE ...]

FIRST_FILE alone, and only if it passes, one full run of every file. So a mutant is called a
survivor only after the whole suite passed on it. Exit code: that of the last run.
"""
import os
import subprocess
import sys

import pytest
from hypothesis import Phase, settings

MUTATION = "gate-mutation"
_no_limit = settings(settings.get_profile("default"), deadline=None, database=None,
                     suppress_health_check=settings.get_profile("ci").suppress_health_check)
settings.register_profile("gate-random", _no_limit, print_blob=True)
settings.register_profile(MUTATION, _no_limit,
                          phases=[p for p in Phase if p not in (Phase.shrink, Phase.explain)])


def _is_state_machine(item) -> bool:
    """A Hypothesis RuleBasedStateMachine's TestCase: its runTest carries Hypothesis's own mark."""
    run_test = getattr(getattr(item, "cls", None), "runTest", None)
    return getattr(run_test, "is_hypothesis_test", False)


def pytest_collection_modifyitems(config, items):
    if config.getoption("--hypothesis-profile") != MUTATION:
        return
    files = {}
    for item in items:
        files.setdefault(item.nodeid.split("::", 1)[0], len(files))
    items.sort(key=lambda item: (files[item.nodeid.split("::", 1)[0]], _is_state_machine(item)))


def main(argv: list[str]) -> int:
    cut = argv.index("--tests")
    options, tests = ["-p", "tools.gate_pytest", *argv[:cut]], argv[cut + 1:]
    if len(tests) > 1:
        first = pytest.main([*options, tests[0]])
        if first != 0:
            return int(first)
    # A fresh process, so the first run leaves nothing behind (modules, Hypothesis state).
    return subprocess.run([sys.executable, "-m", "pytest", *options, *tests], check=False).returncode


if __name__ == "__main__":
    sys.path[0] = os.getcwd()   # like `python -m pytest`: import from the tree being tested
    sys.exit(main(sys.argv[1:]))
