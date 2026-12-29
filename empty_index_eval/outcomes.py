"""Compare automated support claims with independent, time-bounded receipts."""

from collections import Counter
from collections.abc import Iterator

__all__ = ["audit_outcomes", "outcome_example", "outcome_challenge"]

_BATCH = {"planned", "automated", "receipts", "horizon_hours", "as_of"}
_LINK = {"case_id", "receipt_id", "started_at"}
_EVENTS = ("resolved_at", "reopened_at", "refunded_at")
_RECEIPT = _LINK | {"source", "through", "recorded_at", "complete", *_EVENTS}
_FAILURES = ("reopened", "refunded", "unresolved")
_UNKNOWN = (
    "missing",
    "untrusted",
    "mismatched",
    "invalid_time",
    "future",
    "incomplete",
    "pending",
    "stale",
)


def _identifier(value: object) -> bool:
    return type(value) is str and bool(value) and value == value.strip()


def _timestamp(value: object) -> bool:
    return type(value) is int and 0 <= value < 2**53


def _index(rows: list, *, receipts: bool) -> dict[str, dict]:
    """Require one-to-one binding on both keys before joining by case."""
    fields = _RECEIPT if receipts else _LINK
    if not isinstance(rows, list) or not (receipts or rows):
        raise ValueError("Expected a nonempty plan and a list of receipts")
    by_case = {}
    seen = set()
    for row in rows:
        if (
            not isinstance(row, dict)
            or row.keys() != fields
            or not _identifier(row["case_id"])
            or not _identifier(row["receipt_id"])
            or not _timestamp(row["started_at"])
        ):
            raise ValueError("Invalid plan or receipt record")
        if receipts and (
            not _identifier(row["source"])
            or type(row["complete"]) is not bool
            or not _timestamp(row["through"])
            or not _timestamp(row["recorded_at"])
            or any(row[k] is not None and not _timestamp(row[k]) for k in _EVENTS)
        ):
            raise ValueError("Invalid receipt source, completeness flag or timestamps")
        if row["case_id"] in by_case or row["receipt_id"] in seen:
            raise ValueError("Case and receipt IDs must each be unique in each list")
        by_case[row["case_id"]] = row
        seen.add(row["receipt_id"])
    return by_case


def _outcome(plan: dict, row: dict | None, horizon: int, cutoff: int) -> str:
    """Decide without seeing the automation claim. All times are Unix seconds."""
    if row is None:
        return "missing"
    if row["source"] != "support_ledger":
        return "untrusted"
    if any(row[key] != plan[key] for key in _LINK):
        return "mismatched"
    start, through = plan["started_at"], row["through"]
    if not start <= through <= row["recorded_at"] or any(
        row[k] is not None and not start <= row[k] <= through for k in _EVENTS
    ):
        return "invalid_time"
    if row["recorded_at"] > cutoff:
        return "future"
    if not row["complete"]:
        return "incomplete"

    # A reversal already observed is decisive even if the window is still open.
    end = start + horizon
    for event, result in (("refunded_at", "refunded"), ("reopened_at", "reopened")):
        if row[event] is not None and row[event] <= end:
            return result
    if through < end:
        return "pending" if cutoff < end else "stale"
    if row["resolved_at"] is not None and row["resolved_at"] <= end:
        return "resolved"
    return "unresolved"


def audit_outcomes(batch: dict) -> dict:
    """Audit every planned case. Return only counts, rates and fixed labels.

    Pass requires a verified durable resolution and an observed automation
    declaration per case. A known failure takes precedence over missing data.
    Invalid shapes and ambiguous joins raise ValueError. See OUTCOMES.md.
    """
    if not isinstance(batch, dict) or batch.keys() != _BATCH:
        raise ValueError(
            "Expected planned, automated, receipts, horizon_hours and as_of"
        )
    hours, cutoff = batch["horizon_hours"], batch["as_of"]
    if type(hours) is not int or not 1 <= hours < 2**53 or not _timestamp(cutoff):
        raise ValueError("Expected positive integer hours and a Unix cutoff in seconds")
    planned = _index(batch["planned"], receipts=False)
    if any(plan["started_at"] > cutoff for plan in planned.values()):
        raise ValueError("Planned cases must have started by the audit cutoff")
    receipts = _index(batch["receipts"], receipts=True)
    claims = batch["automated"]
    if (
        not isinstance(claims, dict)
        or claims.keys() - planned.keys()
        or receipts.keys() - planned.keys()
        or any(v is not None and type(v) is not bool for v in claims.values())
    ):
        raise ValueError("Use only planned cases and boolean or null automation claims")

    counts = Counter()
    false_success = unverified_success = 0
    for case, plan in planned.items():
        result = _outcome(plan, receipts.get(case), hours * 3600, cutoff)
        counts[result] += 1
        if claims.get(case) is True:
            false_success += result in _FAILURES
            unverified_success += result in _UNKNOWN

    n = len(planned)
    observed = sum(v is not None for v in claims.values())
    automated = sum(v is True for v in claims.values())
    verified = counts["resolved"]
    failed = sum(counts[k] for k in _FAILURES)
    unknown = n - verified - failed
    status = "fail" if failed else "inconclusive" if unknown or observed < n else "pass"
    return {
        "passed": status == "pass",
        "status": status,
        "planned": n,
        "horizon_hours": hours,
        "automated_observed": observed,
        "automated_success": automated,
        "automated_rate": automated / n,
        "verified_success": verified,
        "verified_rate": verified / n,
        "verified_upper_rate": (verified + unknown) / n,
        "known_failure": failed,
        "unknown": unknown,
        "coverage": (n - unknown) / n,
        "false_success": false_success,
        "unverified_success": unverified_success,
        "breakdown": {k: counts[k] for k in ("resolved", *_FAILURES, *_UNKNOWN)},
    }


def outcome_example() -> dict:
    """Fictional support tickets. Nineteen claims, twelve verified fixes."""
    day = 86400
    cutoff = 1800000000
    planned, claims, receipts = [], {}, []
    for i in range(1, 21):
        # Ticket 19 has only two days of follow-up. Ticket 18 has no receipt.
        start = cutoff - (2 if i == 19 else 10) * day
        case = f"ticket-{i:02}"
        plan = dict(case_id=case, receipt_id=f"ledger-{i:02}", started_at=start)
        planned.append(plan)
        claims[case] = i != 20
        if i != 18:
            receipts.append(
                dict(
                    plan,
                    source="support_ledger",
                    through=cutoff,
                    recorded_at=cutoff,
                    complete=True,
                    resolved_at=start + 3600 if i != 20 else None,
                    reopened_at=start + 2 * day if 13 <= i <= 15 else None,
                    refunded_at=start + 5 * day if i in (16, 17) else None,
                )
            )
    return dict(
        planned=planned,
        automated=claims,
        receipts=receipts,
        horizon_hours=168,
        as_of=cutoff,
    )


def _trials() -> Iterator[tuple[str, dict, dict]]:
    batch = outcome_example()
    yield (
        "support_batch",
        batch,
        dict(
            status="fail",
            planned=20,
            automated_success=19,
            verified_success=12,
            known_failure=6,
            unknown=2,
            false_success=5,
            unverified_success=2,
        ),
    )
    plan, receipt = batch["planned"][0], batch["receipts"][0]
    case, start = plan["case_id"], plan["started_at"]
    end = start + batch["horizon_hours"] * 3600
    valid = dict(batch, planned=[plan], automated={case: True}, receipts=[receipt])
    yield "verified_fix", valid, dict(status="pass", verified_success=1)
    yield (
        "negative_claim_verified_fix",
        dict(valid, automated={case: False}),
        dict(status="pass", automated_success=0, verified_success=1),
    )
    yield (
        "missing_claim",
        dict(valid, automated={}),
        dict(status="inconclusive", automated_observed=0, verified_success=1),
    )
    yield (
        "missing_receipt",
        dict(valid, receipts=[]),
        dict(status="inconclusive", unknown=1, unverified_success=1),
    )
    for name, changes, status in (
        ("fix_at_deadline", dict(resolved_at=end), "pass"),
        ("later_reopen", dict(reopened_at=end + 1), "pass"),
        ("later_refund", dict(refunded_at=end + 1), "pass"),
        ("no_fix", dict(resolved_at=None), "fail"),
        ("late_fix", dict(resolved_at=end + 1), "fail"),
        ("reopened", dict(reopened_at=end), "fail"),
        ("refunded", dict(refunded_at=end), "fail"),
        ("early_reopen", dict(through=end - 1, reopened_at=end - 1), "fail"),
        ("judge_claim", dict(source="judge"), "inconclusive"),
        ("agent_claim", dict(source="agent"), "inconclusive"),
        ("wrong_receipt", dict(receipt_id="other"), "inconclusive"),
        ("wrong_start", dict(started_at=start - 1), "inconclusive"),
        ("prior_fix", dict(resolved_at=start - 1), "inconclusive"),
        ("stale_snapshot", dict(through=end - 1), "inconclusive"),
        ("future_snapshot", dict(recorded_at=batch["as_of"] + 1), "inconclusive"),
        ("incomplete", dict(complete=False), "inconclusive"),
    ):
        yield (
            name,
            dict(valid, receipts=[dict(receipt, **changes)]),
            dict(
                status=status,
                verified_success=int(status == "pass"),
                false_success=int(status == "fail"),
                unverified_success=int(status == "inconclusive"),
            ),
        )


def outcome_challenge() -> dict:
    """Check the grader against synthetic positive, negative and unknown outcomes."""
    cases = {}
    for name, batch, expected in _trials():
        report = audit_outcomes(batch)
        expected["passed"] = expected["status"] == "pass"
        observed = {k: report[k] for k in expected}
        cases[name] = dict(
            expected=expected, observed=observed, matched=observed == expected
        )
    failures = [name for name, row in cases.items() if not row["matched"]]
    return dict(
        synthetic=True,
        reproduced=not failures,
        passed=len(cases) - len(failures),
        total=len(cases),
        failures=failures,
        cases=cases,
    )
