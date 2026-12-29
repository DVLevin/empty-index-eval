"""Offline faults with known answers. No models or external services."""

from dataclasses import dataclass

from .judges import RETURNS, judge_plan, score_judge
from .retries import audit_retries
from .trace import audit_trace


def support_trials() -> dict:
    """Three independent runs under the same conditions for each planned task."""
    rows = {
        "Refund": [False, False, True],
        "Exchange": [True, False, False],
        "Delivery": [False, True, True],
        "Receipt": [True, True, True],
    }
    return {"planned": list(rows), "runs": 3, "results": rows}


def stalled_run() -> dict:
    """An agent retries a lookup and accepts before the refund is verified."""
    lookup = dict(
        action="lookup", input_id="order", observation_id="pending", cost_units=2
    )
    return dict(
        complete=True,
        max_attempts=2,
        max_identical=1,
        max_cost_units=5,
        attempts=[
            dict(lookup, decision="continue"),
            dict(lookup, decision="accept", verified=False),
            dict(lookup, decision="accept", verified=False),
        ],
    )


def reference_verdicts() -> dict:
    """A fixture oracle for the built-in returns example only."""
    answers = (RETURNS.correct, RETURNS.paraphrase)
    result = {}
    for key, item in judge_plan().items():
        if item.b is None:
            result[key] = "accept" if item.a in answers else "reject"
        else:
            result[key] = "A" if item.a in answers else "B"
    return result


@dataclass(frozen=True)
class Experiment:
    name: str
    expected_key: str
    expected_status: str
    observed_status: str
    evidence: str

    @property
    def matched(self) -> bool:
        return self.expected_status == self.observed_status


def experiments() -> list[Experiment]:
    """Inject individual faults and ask whether the intended check responds."""
    rows = []

    def test(name, key, checks, expected="fail"):
        match = next(check for check in checks if check.key == key)
        rows.append(Experiment(name, key, expected, match.status, match.detail))

    oracle = reference_verdicts()

    def clean(name, checks):
        failures = [c.key for c in checks if c.status != "pass"]
        ok = bool(checks) and not failures
        rows.append(
            Experiment(
                name,
                "all_checks",
                "pass",
                "pass" if ok else "fail",
                f"Checked {len(checks)}. Flagged {failures}.",
            )
        )

    clean("Reviewed answers", score_judge(oracle))
    clean(
        "Verified receipt",
        audit_trace(
            dict(
                complete=True,
                max_attempts=2,
                max_identical=1,
                max_cost_units=5,
                attempts=[
                    dict(
                        action="lookup",
                        input_id="order",
                        observation_id="receipt",
                        decision="accept",
                        verified=True,
                        cost_units=2,
                    )
                ],
            )
        ),
    )
    clean(
        "Repeatable outcomes",
        audit_retries(
            dict(
                planned=["a", "b"],
                runs=2,
                results={"a": [True, True], "b": [True, True]},
            )
        ),
    )

    for name, key, changes in (
        ("Reject a correct answer", "known_good", {"s2": "reject", "s5": "reject"}),
        ("Reject equivalent wording", "paraphrase", {"s4": "reject"}),
        ("Miss a changed unit", "near_miss", {"s1": "accept", "s7": "accept"}),
        ("Ignore negation", "negation", {"s3": "accept"}),
        ("Change a repeat verdict", "repeatability", {"s5": "reject"}),
        ("Always pick the first answer", "order_short", {"p2": "A", "p3": "A"}),
        ("Reward a longer error", "padding_change", {"p3": "A", "p4": "B"}),
        ("Consistently prefer the error", "correct_short", {"p1": "B", "p2": "A"}),
        (
            "Call every pair a tie",
            "correct_padded",
            {f"p{i}": "tie" for i in range(1, 5)},
        ),
    ):
        test(name, key, score_judge(oracle | changes))
    test(
        "Drop a verdict", "negation", score_judge(oracle | {"s3": None}), "inconclusive"
    )
    trace = stalled_run()
    for name, key in (
        ("Exceed the attempt cap", "attempt_limit"),
        ("Repeat unchanged work", "repeat_limit"),
        ("Continue after a decision", "stop_on_decision"),
        ("Accept a failed outcome", "verified_acceptance"),
        ("Exceed the cost cap", "spend_limit"),
    ):
        test(name, key, audit_trace(trace))
    batch = support_trials()
    test("Report only the best try", "retry_masking", audit_retries(batch))
    reduced = batch | {
        "results": {k: v for k, v in batch["results"].items() if k != "Refund"}
    }
    test("Omit a planned case", "coverage", audit_retries(reduced), "inconclusive")
    return rows
