"""Audit a fixed plan of repeated trials without rerunning the judge."""

from dataclasses import dataclass
from typing import Literal

__all__ = ["RetryCheck", "audit_retries", "retry_report"]


@dataclass(frozen=True)
class RetryCheck:
    """One result with aggregate counts and no case identifiers."""

    key: str
    status: Literal["pass", "fail", "inconclusive"]
    detail: str


def audit_retries(batch: dict) -> list[RetryCheck]:
    """Compare first, any and every try across the same planned cases.

    Each boolean records whether the expected outcome was met. Missing rows,
    trailing slots and explicit nulls are unknown. See RETRIES.md for examples.
    Malformed inputs raise ValueError without echoing submitted values.
    """
    return retry_report(batch)[0]


def retry_report(batch: dict) -> tuple[list[RetryCheck], dict]:
    """Return checks plus numeric [lower, upper] counts across the planned cases."""
    if not isinstance(batch, dict) or batch.keys() != {"planned", "runs", "results"}:
        raise ValueError("Expected exactly planned, runs and results")
    planned, runs, results = batch["planned"], batch["runs"], batch["results"]
    if (
        not isinstance(planned, list)
        or not planned
        or any(not isinstance(case, str) or not case.strip() for case in planned)
    ):
        raise ValueError("planned must be a nonempty list of nonblank case IDs")
    ids = set(planned)
    if len(ids) != len(planned):
        raise ValueError("planned must contain unique case IDs")
    if type(runs) is not int or not 2 <= runs < 2**53:
        raise ValueError("runs must be an integer from 2 to 9007199254740991")
    if not isinstance(results, dict) or not results.keys() <= ids:
        raise ValueError("results must be an object with only planned case IDs")

    cases = len(planned)
    total = cases * runs
    passed = failed = mixed = 0
    first = first_unknown = any_pass = every_pass = 0
    any_possible = every_possible = 0
    for case in planned:
        row = results.get(case, [])
        if (
            not isinstance(row, list)
            or len(row) > runs
            or any(x is not None and type(x) is not bool for x in row)
        ):
            raise ValueError("Each row needs at most runs entries, all boolean or null")

        yes, no = row.count(True), row.count(False)
        passed += yes
        failed += no
        mixed += yes > 0 and no > 0
        first += bool(row) and row[0] is True
        first_unknown += not row or row[0] is None
        any_pass += yes > 0
        every_pass += yes == runs
        # Treat unknowns as successes only for the upper bounds.
        any_possible += no < runs
        every_possible += no == 0

    known = passed + failed
    missing = total - known

    def bounds(low: int, high: int) -> str:
        return f"{low}/{cases}" if low == high else f"{low}-{high}/{cases}"

    def check(key: str, violation: bool, detail: str) -> RetryCheck:
        if violation:
            return RetryCheck(key, "fail", detail)
        return RetryCheck(key, "inconclusive" if missing else "pass", detail)

    checks = [
        check(
            "coverage",
            False,
            f"Recorded {known}/{total} trials. Missing case rows {cases - len(results)}.",
        ),
        check("consistency", mixed > 0, f"Mixed outcomes in {mixed}/{cases} cases."),
        check(
            "retry_masking",
            mixed > 0,
            f"First try {bounds(first, first + first_unknown)}, "
            f"any try {bounds(any_pass, any_possible)}, "
            f"every try {bounds(every_pass, every_possible)}.",
        ),
        check(
            "expected_outcome",
            failed > 0,
            f"Met expectations in {passed}/{total} trials. Failed {failed}, unknown {missing}.",
        ),
    ]
    return checks, dict(
        cases=cases,
        runs=runs,
        passed=passed,
        failed=failed,
        missing=missing,
        mixed=mixed,
        first=[first, first + first_unknown],
        any=[any_pass, any_possible],
        every=[every_pass, every_possible],
    )
