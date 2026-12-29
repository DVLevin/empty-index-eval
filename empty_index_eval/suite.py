"""Audit heterogeneous local checks without exporting their payloads."""

from collections.abc import Callable, Mapping
from typing import TypeVar

T = TypeVar("T")


def _ids(table: object) -> None:
    if not isinstance(table, Mapping) or any(
        type(key) is not str or not key or key != key.strip() for key in table
    ):
        raise ValueError("Expected a mapping with nonblank, trimmed string IDs")


def audit_suite(
    plan: Mapping[str, bool],
    observations: Mapping[str, T],
    grade: Callable[[T], bool | None],
) -> dict:
    """Compare local verdicts to a predeclared plan. Output contains no case IDs.

    Declare True for cases the grader should accept and False for cases it
    should reject. A planned rejection must be observed explicitly. Missing
    data, a None verdict or a failing callback can never prove a rejection.
    Only the observation reaches the callback. Positions are 1-based in plan
    order, so an operator can look up a problem without logging input data.
    """
    _ids(plan)
    _ids(observations)
    if not plan or any(type(want) is not bool for want in plan.values()):
        raise ValueError("Plan one or more boolean expectations")
    if observations.keys() - plan.keys():
        raise ValueError("Unplanned observation")
    if not callable(grade):
        raise ValueError("Expected a callable grader")

    counts = dict(
        matched=0, false_accept=0, false_reject=0, missing=0, unknown=0, error=0
    )
    problems = []
    # Freeze order and labels before invoking any callback.
    cases = tuple(plan.items())
    records = dict(observations)
    for position, (key, expected) in enumerate(cases, 1):
        if key not in records:
            kind = "missing"
        elif records[key] is None:
            kind = "unknown"
        else:
            try:
                actual = grade(records[key])
            except Exception:
                # The exception text may itself contain sensitive evidence.
                kind = "error"
            else:
                if actual is None:
                    kind = "unknown"
                elif type(actual) is not bool:
                    kind = "error"
                elif actual == expected:
                    kind = "matched"
                else:
                    kind = "false_accept" if actual else "false_reject"
        counts[kind] += 1
        if kind != "matched":
            problems.append({"row": position, "reason": kind})

    status = "pass"
    if counts["false_accept"] or counts["false_reject"]:
        status = "fail"
    elif counts["error"] or counts["missing"] or counts["unknown"]:
        status = "inconclusive"
    return dict(
        status=status,
        passed=status == "pass",
        total=len(cases),
        **counts,
        problems=problems,
    )


def audit_verdicts(batch: dict) -> dict:
    """Score exported booleans without importing or executing a user callback."""
    if type(batch) is not dict or set(batch) != {"plan", "verdicts"}:
        raise ValueError("Expected only plan and verdicts")
    return audit_suite(batch["plan"], batch["verdicts"], lambda value: value)
