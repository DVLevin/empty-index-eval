"""Audit recorded attempts or run a caller-supplied step with explicit limits."""

import json
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

__all__ = ["TraceCheck", "audit_trace", "BoundedRun", "run_bounded"]
_Status = Literal["pass", "fail", "inconclusive"]


@dataclass(frozen=True)
class TraceCheck:
    """A policy result with aggregate evidence, safe to display without raw IDs."""

    key: str
    status: _Status
    detail: str


_POLICY = {
    "complete",
    "attempts",
    "max_attempts",
    "max_identical",
    "max_cost_units",
    "reserve_units",
}
_ID = ("action", "input_id", "observation_id")
_FIELDS = {*_ID, "decision", "verified", "cost_units"}


def _integer(value: object, field: str, minimum: int = 0) -> int:
    if type(value) is not int or not minimum <= value < 2**53:
        raise ValueError(
            f"{field} must be an integer from {minimum} to 9007199254740991"
        )
    return value


def _limits(trace: dict) -> tuple[int, int, int | None, int]:
    if not isinstance(trace, dict) or trace.keys() - _POLICY:
        raise ValueError("Expected a trace object with only documented fields")
    if type(trace.get("complete")) is not bool:
        raise ValueError("complete must be a boolean")
    if not isinstance(trace.get("attempts"), list):
        raise ValueError("attempts must be a list")
    limit = _integer(trace.get("max_attempts"), "max_attempts", 1)
    identical = _integer(trace.get("max_identical"), "max_identical", 1)
    budget = None
    if "max_cost_units" in trace:
        budget = _integer(trace["max_cost_units"], "max_cost_units")
    reserve = 0
    if "reserve_units" in trace:
        if budget is None:
            raise ValueError("reserve_units requires max_cost_units")
        reserve = _integer(trace["reserve_units"], "reserve_units", 1)
    return limit, identical, budget, reserve


def _fingerprint(step: dict, i: int) -> tuple[str, ...]:
    if not isinstance(step, dict) or step.keys() - _FIELDS:
        raise ValueError(f"Attempt {i} must contain only documented fields")
    for name in _ID:
        if not isinstance(step.get(name), str) or not step[name].strip():
            raise ValueError(f"Attempt {i} needs a nonblank string for {name}")
    decision = step.get("decision")
    if decision not in ("continue", "accept", "reject"):
        raise ValueError(f"Attempt {i} needs a valid decision")
    if "verified" in step and (
        decision != "accept" or type(step["verified"]) is not bool
    ):
        raise ValueError(f"Attempt {i} allows a boolean verified only on accept")
    return tuple(step[name] for name in _ID)


def _cost(step: dict, i: int) -> int | None:
    if "cost_units" not in step:
        return None
    return _integer(step["cost_units"], f"Attempt {i} cost_units")


def audit_trace(trace: dict) -> list[TraceCheck]:
    """Check one run in event order. See TRACE.md for the strict input contract.

    Every attempt counts, including the first. Accept and reject are final.
    A known violation survives missing evidence. A truncated run can never pass.
    Invalid records raise ValueError without including supplied field values.
    """
    limit, identical, budget, reserve = _limits(trace)
    attempts = trace["attempts"]
    seen: Counter[tuple[str, ...]] = Counter()
    terminal = None
    accepted = failed = unverified = 0
    spent = missing_cost = 0
    insufficient = overruns = 0
    for i, step in enumerate(attempts, 1):
        seen[_fingerprint(step, i)] += 1
        decision = step["decision"]
        if terminal is None and decision != "continue":
            terminal = i
        if decision == "accept":
            accepted += 1
            failed += step.get("verified") is False
            unverified += "verified" not in step
        cost = _cost(step, i)
        if budget is not None and reserve:
            # Missing costs make spent a lower bound. Known violations still count.
            insufficient += spent + reserve > budget
            overruns += cost is not None and cost > reserve
        if cost is not None:
            spent += cost
        else:
            missing_cost += 1

    n = len(attempts)
    peak = max(seen.values(), default=0)
    incomplete = not trace["complete"] or terminal is None
    after = n - terminal if terminal is not None else 0
    checks: list[TraceCheck] = []

    def record(key: str, violation: bool, detail: str, missing: bool = False) -> None:
        status: _Status
        if violation:
            status = "fail"
        elif incomplete or missing:
            status = "inconclusive"
            if incomplete:
                detail += " Need a complete run with a final decision."
        else:
            status = "pass"
        checks.append(TraceCheck(key, status, detail))

    record("attempt_limit", n > limit, f"Attempts observed {n}, limit {limit}.")
    record(
        "repeat_limit",
        peak > identical,
        f"Largest group of identical attempts {peak}, limit {identical}.",
    )
    record(
        "stop_on_decision",
        after > 0,
        f"Attempts after the first final decision {after}.",
    )
    record(
        "verified_acceptance",
        failed > 0,
        f"Accepted {accepted}, verification failed {failed}, verification missing {unverified}.",
        missing=unverified > 0,
    )
    if budget is not None:
        record(
            "spend_limit",
            spent > budget,
            f"Recorded cost units {spent}, limit {budget}. Attempts missing cost {missing_cost}.",
            missing=missing_cost > 0,
        )
        if reserve:
            record(
                "reservation",
                insufficient > 0 or overruns > 0,
                f"Reserve {reserve} per call. Insufficient budget before {insufficient} calls. "
                f"Overruns {overruns}. Attempts missing cost {missing_cost}.",
                missing=missing_cost > 0,
            )
    return checks


@dataclass(frozen=True)
class BoundedRun:
    """A local trace plus the runner's stop reason and the offline audit."""

    stop_reason: str
    checks: tuple[TraceCheck, ...]
    calls: int
    _snapshot: str = field(repr=False)

    @property
    def trace(self) -> dict:
        """A fresh copy of the local evidence, including opaque identifiers."""
        return json.loads(self._snapshot)

    @property
    def ok(self) -> bool:
        """A terminal decision within policy. Rejection can also be valid."""
        return self.stop_reason in ("accept", "reject") and all(
            c.status == "pass" for c in self.checks
        )


def run_bounded(
    step: Callable[[int], dict],
    *,
    max_attempts: int,
    max_identical: int,
    max_cost_units: int | None = None,
    reserve_units: int | None = None,
) -> BoundedRun:
    """Call step(1), step(2), ... until a final decision or policy stop.

    With a budget, reserve a conservative upper bound before each call.
    The caller must enforce timeouts and bound work inside each synchronous
    step. Exceptions propagate with no retry. A call already made costs money
    even if its reported cost is missing, invalid or above the reservation.
    """
    attempts: list[dict] = []
    trace: dict = dict(
        complete=True,
        attempts=attempts,
        max_attempts=max_attempts,
        max_identical=max_identical,
    )
    if (max_cost_units is None) != (reserve_units is None):
        raise ValueError("Supply both max_cost_units and reserve_units or neither")
    if max_cost_units is not None:
        trace["max_cost_units"] = max_cost_units
        trace["reserve_units"] = reserve_units
    limit, identical, budget, reserve = _limits(trace)
    spent = 0
    seen: Counter[tuple[str, ...]] = Counter()
    reason = "attempt_limit"
    for i in range(1, limit + 1):
        if budget is not None and spent + reserve > budget:
            reason = "insufficient_budget"
            break
        result = step(i)
        fingerprint = _fingerprint(result, i)
        attempts.append(dict(result))
        try:
            cost = _cost(result, i)
        except ValueError:
            if budget is None:
                raise
            del attempts[-1]["cost_units"]  # Keep the attempt, mark its cost unknown.
            reason = "invalid_cost"
            break
        if budget is not None:
            if cost is None:
                reason = "missing_cost"
                break
            spent += cost
            if cost > reserve:
                reason = "reservation_exceeded"
                break
        seen[fingerprint] += 1
        if seen[fingerprint] > identical:
            reason = "repeat_limit"
            break
        if result["decision"] != "continue":
            reason = result["decision"]
            break
    return BoundedRun(
        reason, tuple(audit_trace(trace)), len(attempts), json.dumps(trace)
    )
