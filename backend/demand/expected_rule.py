"""Where ORBIT produces an ``expected`` number. Implements 01 Stop Agent Rule 3 (TC108).

On its own, and importing nothing of ours, because both the schedule model and the Stop Agent
use it: one copy of the rule, and the Stop Agent does not depend on how ``expected`` is
worked out (moved out of ``demand/schedule_model.py``, Stage 4; Samy, 22 Dec 2026).
"""

from __future__ import annotations

#: Stops for which no schedule-based ``expected`` number is produced (01 Stop Agent Rule 3;
#: TC108). Seven routes pass through CP; with nobody using the app there ORBIT can't tell who
#: wants which bus, so it doesn't guess. App signals at these stops count exactly like anywhere
#: else (S6): this set silences nothing. It is NOT module 02's routing ``INTERCHANGE_NODES``
#: list (which adds n24 and ktc): that is a routing fact and says nothing about demand.
NO_EXPECTED_STOP_IDS = frozenset({"cp", "jalan_amal"})


def produces_expected(stop_id: str) -> bool:
    """Whether a schedule-based ``expected`` number is produced for ``stop_id``.

    Implements 01 Stop Agent Rule 3 (TC108). Keys off the canonical stop id,
    case-insensitively, so the set stays in one place.
    """
    return stop_id.lower() not in NO_EXPECTED_STOP_IDS
