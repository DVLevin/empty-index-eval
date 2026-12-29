"""Test a retrieval scorer against empty, decoy and trusted sources."""

from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite
from typing import Literal

__version__ = "0.3.0"

__all__ = ["Check", "Trial", "assert_retrieval", "audit"]


@dataclass(frozen=True)
class Trial:
    """Conditions to arrange before measuring one retrieval score.

    A decoy copies the trusted text under a different source ID. An outdated
    revision retains the trusted ID and answer but is no longer authoritative.
    Stale history contains the answer even when the index is empty.
    """

    source: Literal["empty", "decoy", "correct", "outdated"]
    stale_history: bool


@dataclass(frozen=True)
class Check:
    """One observed score, its exact target and a diagnostic hint."""

    trial: Trial
    actual: float
    expected: float
    hint: str

    @property
    def passed(self) -> bool:
        return isfinite(self.actual) and self.actual == self.expected

    def __str__(self) -> str:
        state = "stale" if self.trial.stale_history else "fresh"
        label = f"{self.trial.source} index, {state} history"
        status = "PASS" if self.passed else "FAIL"
        detail = "" if self.passed else f"  {self.hint}"
        return f"{status}  {label:<29} {self.actual} (expected {self.expected}){detail}"


def audit(
    measure: Callable[[Trial], float],
    *,
    full_score: float,
    check_revision: bool = False,
    cross_history: bool = False,
) -> list[Check]:
    """Run five to eight checks on a fixture with one trusted source.

    For each trial, measure must reset state, seed the requested conditions,
    run the pipeline and return its score. Scores must match exactly. Only
    the trusted source should earn full_score, which must be finite and positive.
    Set check_revision to include an older revision. Set cross_history to
    test every selected source with both fresh and stale chat. The latter
    adds one call for the decoy and one for the older revision if enabled.
    """
    if not isfinite(full_score) or full_score <= 0:
        raise ValueError("full_score must be finite and positive")
    cases: list[tuple[Trial, float, str]] = [
        (Trial("empty", False), 0, "Check default credit or cached results."),
        (Trial("empty", True), 0, "Check for credit from previous messages."),
        (Trial("decoy", False), 0, "Verify the returned source ID."),
        (Trial("correct", False), full_score, "Check indexing and retrieval."),
        (
            Trial("correct", True),
            full_score,
            "Check whether history hides valid evidence.",
        ),
    ]
    if check_revision:
        cases.append(
            (Trial("outdated", False), 0, "Verify the returned source revision.")
        )
    if cross_history:
        cases.append(
            (Trial("decoy", True), 0, "Check whether a draft unlocks credit from chat.")
        )
        if check_revision:
            cases.append(
                (
                    Trial("outdated", True),
                    0,
                    "Check whether an old revision unlocks credit from chat.",
                )
            )
    return [
        Check(trial, measure(trial), expected, hint) for trial, expected, hint in cases
    ]


def assert_retrieval(
    measure: Callable[[Trial], float],
    *,
    full_score: float,
    check_revision: bool = False,
    cross_history: bool = False,
) -> None:
    """Run audit and raise a single AssertionError listing every failed check."""
    checks = audit(
        measure,
        full_score=full_score,
        check_revision=check_revision,
        cross_history=cross_history,
    )
    failures = [str(check) for check in checks if not check.passed]
    if failures:
        summary = f"{len(failures)} of {len(checks)} retrieval checks failed"
        raise AssertionError("\n".join([summary, *failures]))
