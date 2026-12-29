"""Replay a binary decision policy against ordered votes and an independent key.

There are no live actions here. A missing observation never stands in for a vote,
a human review or a successful resolution. See POLICY.md for the decision rules.
"""

from dataclasses import asdict, dataclass

RULES = ("first", "agree2", "majority3", "tiebreak")


@dataclass(frozen=True)
class Costs:
    """One unit system for calls, reviews and wrong automatic decisions."""

    call: int
    review: int
    mistake: int

    def __post_init__(self):
        for value in (self.call, self.review, self.mistake):
            _natural(value)


def _natural(value):
    if type(value) is not int or not 0 <= value < 2**53:
        raise ValueError("Costs and limits must be nonnegative safe integers")


def _decision(votes, rule):
    # Precommit to the required prefix. A gap cannot be filled with a later vote.
    n = {"first": 1, "agree2": 2, "majority3": 3, "tiebreak": 2}[rule]
    if rule == "tiebreak" and len(votes) >= 2 and None not in votes[:2]:
        if votes[0] != votes[1]:
            n = 3
    if len(votes) < n or None in votes[:n]:
        return "missing", n
    if rule == "agree2" and votes[0] != votes[1]:
        return "review", n
    return sum(votes[:n]) > n // 2, n


def replay_policy(
    batch: dict,
    rule: str = "agree2",
    *,
    costs: Costs | None = None,
    max_wrong: int = 0,
    max_reviews: int | None = None,
    include_rows: bool = False,
) -> dict:
    """Compare raw votes with reviewed binary labels under one predeclared rule.

    The report omits identifiers. Optional row numbers follow the plan's iteration
    order, starting at one. Cost is a scenario estimate only for complete data.
    """
    if rule not in RULES:
        raise ValueError("Unknown decision rule")
    _natural(max_wrong)
    if max_reviews is not None:
        _natural(max_reviews)
    if costs is not None and not isinstance(costs, Costs):
        raise ValueError("Expected a Costs object")
    if type(include_rows) is not bool:
        raise ValueError("include_rows must be a boolean")
    if not isinstance(batch, dict) or batch.keys() != {"planned", "votes"}:
        raise ValueError("Expected exactly planned and votes")
    planned, votes = batch["planned"], batch["votes"]
    if (
        not isinstance(planned, dict)
        or not planned
        or any(
            not isinstance(k, str) or not k.strip() or type(v) is not bool
            for k, v in planned.items()
        )
    ):
        raise ValueError("planned must map nonblank case IDs to binary labels")
    if not isinstance(votes, dict) or not votes.keys() <= planned.keys():
        raise ValueError("votes must contain only planned case IDs")

    counts = dict(correct=0, wrong=0, review=0, missing=0)
    requested = observed = 0
    details = []
    for position, (case, expected) in enumerate(planned.items(), 1):
        row = votes.get(case, [])
        if not isinstance(row, list) or any(
            x is not None and type(x) is not bool for x in row
        ):
            raise ValueError("Each vote row must be a list of booleans or nulls")
        result, n = _decision(row, rule)
        if type(result) is bool:
            result = "correct" if result == expected else "wrong"
        counts[result] += 1
        requested += n
        observed += sum(v is not None for v in row[:n])
        if include_rows:
            details.append(dict(row=position, outcome=result, slots=n))

    wrong, reviews = counts["wrong"], counts["review"]
    reasons = []
    if wrong > max_wrong:
        reasons.append("wrong_limit")
    if max_reviews is not None and reviews > max_reviews:
        reasons.append("review_limit")
    failed = bool(reasons)
    if counts["missing"]:
        reasons.append("missing_votes")
    automatic = counts["correct"] + wrong
    if not automatic:
        reasons.append("no_automatic_decisions")
    status = "fail" if failed else "inconclusive" if reasons else "pass"
    modeled = None
    if costs is not None and not counts["missing"]:
        modeled = dict(
            calls=requested * costs.call,
            reviews=reviews * costs.review,
            mistakes=wrong * costs.mistake,
        )
        modeled["total"] = sum(modeled.values())
    report = dict(
        rule=rule,
        status=status,
        reasons=reasons,
        cases=len(planned),
        automatic=automatic,
        **counts,
        requested_slots=requested,
        observed_votes=observed,
        max_wrong=max_wrong,
        max_reviews=max_reviews,
        unit_costs=asdict(costs) if costs else None,
        modeled_cost=modeled,
    )
    if include_rows:
        report["rows"] = details
    return report


def support_example(history="pilot"):
    """Three synthetic histories with identical retry summaries."""
    histories = {
        "pilot": ("001", "100", "011", "111"),
        "errors": ("001", "001", "110", "111"),
        "reviews": ("010", "010", "101", "111"),
    }
    # Bits encode correctness on the existing workshop example. Convert back to
    # actual approve/decline votes before comparing decisions with the answer key.
    planned = dict(Refund=True, Exchange=False, Delivery=True, Receipt=False)
    votes = {
        key: [(bit == "1") == expected for bit in bits]
        for (key, expected), bits in zip(planned.items(), histories[history])
    }
    return dict(planned=planned, votes=votes)
