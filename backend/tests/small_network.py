"""A small network for the tests of the code, frozen so that new data never touches them.

UTM changes the schedule often, and the stops and travel times in ``config/`` change with what
Samy finds out. A test of how the code works needs *a* network, not today's: it runs on
``tests/small_network_data/``, the five data files as they were on 24 Dec 2026 (10 stops, the
same road out and home). A test about the real data runs on ``config/``, in
``test_shipped_data.py``: when the data changes, that is the file that needs new numbers.

``small`` gives a loader these files in place of ``config/``'s. In a test file::

    from route_map.campus_graph import load_paths
    from small_network import small

    load_paths = small(load_paths)

A test that passes a file of its own still gets that file. Nothing here imports our code: the gate
works out what a test file covers from its imports.
"""

import functools
import inspect
from pathlib import Path

DATA = Path(__file__).resolve().parent / "small_network_data"
ROUTES_FILE, STOPS_FILE, TIMETABLE_FILE, FLEET_FILE, CLASS_SCHEDULE_FILE = (
    DATA / f"{name}.json" for name in ("routes", "stops", "timetable", "fleet", "class_schedule"))

#: The loaders' parameters that name a data file, and the small network's file for each.
_FILES = {"routes_file": ROUTES_FILE, "stops_file": STOPS_FILE, "timetable_file": TIMETABLE_FILE,
          "fleet_file": FLEET_FILE, "schedule_file": CLASS_SCHEDULE_FILE}


def small(load):
    """``load``, reading the small network's file wherever the caller gives none."""
    signature = inspect.signature(load)
    files = {name: path for name, path in _FILES.items() if name in signature.parameters}
    assert files, f"{load.__name__} reads no data file"

    @functools.wraps(load)
    def on_the_small_network(*args, **kwargs):
        return load(**files | signature.bind_partial(*args, **kwargs).arguments)

    return on_the_small_network
