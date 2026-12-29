"""Small, dependency-free contract for a retrieval scorer on a known fixture."""

from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite
from typing import Literal


@dataclass(frozen=True)
class Trial:
    source: Literal["empty", "decoy", "correct"]
    stale_history: bool


@dataclass(frozen=True)
class Check:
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
        return f"{status}  {label:<29} {self.actual:g} (expected {self.expected:g}){detail}"


def audit(measure: Callable[[Trial], float], *, full_score: float) -> list[Check]:
    """Run isolated controls on a deterministic fixture with one trusted source.

    measure must reset state for each trial, seed the requested conditions,
    then run the real pipeline. Only the harness sees the expected scores.
    """
    if not isfinite(full_score) or full_score <= 0:
        raise ValueError("full_score must be finite and positive")
    cases = (
        (Trial("empty", False), 0, "Check default credit or cached results."),
        (Trial("empty", True), 0, "Check for credit from previous messages."),
        (Trial("decoy", False), 0, "Verify the returned source ID."),
        (Trial("correct", False), full_score, "Check indexing and retrieval."),
        (
            Trial("correct", True),
            full_score,
            "Check whether history hides valid evidence.",
        ),
    )
    return [
        Check(trial, measure(trial), expected, hint) for trial, expected, hint in cases
    ]
