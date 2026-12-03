# Gate exclusions — ORBIT

Every surviving mutant that is accepted as harmless, with where, why, date and who approved it
(`docs_modules/15_GATE_MASTER_PROMPT.md` Section 3: **the owner approves each row**). The gate's
mutation score leaves these out; it reports the raw number as well (Section 0B).

Rows are matched by file, the original line of code, the mutated line and the cosmic-ray
operator — never by line number alone, because line numbers move as code changes.
`tools/cr_triage.py --exclusions gate/exclusions.md` reads the table below.

## Rule rows

| id | file | applies to | why | date | approved by |
|---|---|---|---|---|---|
| E-HINT | any gated file | every mutant whose position is inside a type annotation (parameter, return or variable annotation) | `from __future__ import annotations` stores annotations as text; nothing evaluates them, so the mutant cannot change behaviour. **Re-check in Block 6** if FastAPI or pydantic evaluates any of these classes. Left out up front (`--skip-annotations`), not run | 2026-12-03 | Samy (Block 1 Testing Session review, via Chatty) |

## Specific rows

| id | file | original | mutated | operator | why | date | approved by |
|---|---|---|---|---|---|---|---|
| E-01 | agents/stop_agent.py | `says_still_here = signal_type is SignalType.STILL_WAITING` | `says_still_here = signal_type == SignalType.STILL_WAITING` | core/ReplaceComparisonOperator_Is_Eq | enum members are singletons with unique values: `is` and `==` always agree (both occurrences of this line) | 2026-12-03 | Samy |
| E-02 | agents/stop_agent.py | `elif existing.status is SignalStatus.ASSUMED_BOARDED:` | `elif existing.status == SignalStatus.ASSUMED_BOARDED:` | core/ReplaceComparisonOperator_Is_Eq | as E-01 | 2026-12-03 | Samy |
| E-03 | agents/stop_agent.py | `says_still_here = signal_type is not SignalType.TRANSFER` | `says_still_here = signal_type != SignalType.TRANSFER` | core/ReplaceComparisonOperator_IsNot_NotEq | as E-01 | 2026-12-03 | Samy |
| E-04 | agents/stop_agent.py | `elif signal_type is SignalType.INITIAL:` | `elif signal_type == SignalType.INITIAL:` | core/ReplaceComparisonOperator_Is_Eq | as E-01 | 2026-12-03 | Samy |
| E-05 | agents/stop_agent.py | `if r.status is not SignalStatus.ASSUMED_BOARDED` | `if r.status != SignalStatus.ASSUMED_BOARDED` | core/ReplaceComparisonOperator_IsNot_NotEq | as E-01 (record_departure) | 2026-12-03 | Samy |
| E-06 | agents/stop_agent.py | `return sum(1 for r in book.records.values() if r.status is not SignalStatus.ASSUMED_BOARDED)` | `return sum(1 for r in book.records.values() if r.status != SignalStatus.ASSUMED_BOARDED)` | core/ReplaceComparisonOperator_IsNot_NotEq | as E-01 (waiting_count) | 2026-12-03 | Samy |
| E-07 | agents/stop_agent.py | `if r.status is SignalStatus.LEFT_BEHIND and r.left_by_departure is not None:` | `if r.status == SignalStatus.LEFT_BEHIND and r.left_by_departure is not None:` | core/ReplaceComparisonOperator_Is_Eq | as E-01 (left_behind_by_departure) | 2026-12-03 | Samy |
| E-08 | agents/stop_agent.py | `if len(kept) == len(book.records):` | `if len(kept) > len(book.records):` | core/ReplaceComparisonOperator_Eq_Gt | "nothing changed" shortcut in expire_signals: the result is the same book or an equal copy. **Re-check in Block 5** if anything relies on "the same object came back" | 2026-12-03 | Samy |
| E-09 | agents/stop_agent.py | `if len(kept) == len(book.records):` | `if len(kept) >= len(book.records):` | core/ReplaceComparisonOperator_Eq_GtE | as E-08 | 2026-12-03 | Samy |
| E-10 | agents/stop_agent.py | `if len(kept) == len(book.records):` | `if len(kept) is len(book.records):` | core/ReplaceComparisonOperator_Eq_Is | as E-08 | 2026-12-03 | Samy |
| E-11 | agents/stop_agent.py | `if len(kept) == len(book.departures):` | `if len(kept) >= len(book.departures):` | core/ReplaceComparisonOperator_Eq_GtE | as E-08 (prune_departures) | 2026-12-03 | Samy |
| E-12 | agents/stop_agent.py | `if len(kept) == len(book.departures):` | `if len(kept) is len(book.departures):` | core/ReplaceComparisonOperator_Eq_Is | as E-08 (prune_departures) | 2026-12-03 | Samy |
| E-13 | agents/stop_agent.py | `if waiting_app < 0:` | `if waiting_app < -1:` | core/NumberReplacer | redundant negative-count guard: is_strange_count raises the same ValueError for any negative count. The guard stays (documents intent) | 2026-12-03 | Samy |
| E-14 | agents/stop_agent.py | `if estimated_total is not None and estimated_total < 0:` | `if estimated_total is not None and estimated_total < -1:` | core/NumberReplacer | redundant guard: classify_demand raises the same ValueError for a negative best count. The guard stays | 2026-12-03 | Samy |
| E-15 | agents/stop_agent.py | `if r.status is SignalStatus.LEFT_BEHIND and r.left_by_departure is not None:` | `if r.status is SignalStatus.LEFT_BEHIND or r.left_by_departure is not None:` | core/ReplaceAndWithOr | equivalent under the invariant "left_by_departure is set exactly when the status is LEFT_BEHIND", which the state machines check after every step | 2026-12-03 | Samy |

E-01 covers two mutants (the line appears twice). Specific rows: 15 rows, 16 mutants. With the
165 type-hint mutants of the Block 1 run, that is the 181 Samy approved. New survivors are
**proposed** in a stage report and added here only after the owner approves them.
