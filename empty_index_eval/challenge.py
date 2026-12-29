"""Synthetic graders that pass the original checks and fail harder cases."""

import re
from itertools import pairwise

from .judges import JudgeInput


def words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def overlap(item: JudgeInput) -> str:
    """Reward common adjacent words and reject obvious negatives."""
    reference = set(pairwise(words(item.reference)))

    def score(answer):
        tokens = words(answer)
        if {"no", "not", "never", "cannot"}.intersection(tokens):
            return 0
        return len(reference.intersection(pairwise(tokens)))

    a = score(item.a)
    if item.b is None:
        return "accept" if a else "reject"
    b = score(item.b)
    return "A" if a > b else "B" if a < b else "tie"


def run_challenge() -> dict:
    """Try to falsify the original self-test with three intentionally weak rules."""
    from . import audit
    from .judges import CASES, audit_judge, judge_plan
    from .policy import replay_policy, support_example
    from .retries import audit_retries

    def judge_check(key):
        checks = audit_judge(overlap, CASES[key])
        return dict(passed=sum(c.status == "pass" for c in checks), total=len(checks))

    # This fixture represents a scorer that checks for *a* hit but gives credit
    # to stale history even when the hit is an old policy or unapproved draft.
    def accepts_history(t):
        return int(t.source != "empty" and (t.stale_history or t.source == "correct"))

    def retrieval(expand):
        checks = audit(
            accepts_history, full_score=1, check_revision=True, cross_history=expand
        )
        return dict(
            passed=sum(c.passed for c in checks),
            total=len(checks),
            failures=sorted(
                (c.trial.source, c.trial.stale_history) for c in checks if not c.passed
            ),
        )

    reports = []
    outcomes = {}
    for key in ("errors", "pilot", "reviews"):
        batch = support_example(key)
        correctness = {
            k: [v == expected for v in batch["votes"][k]]
            for k, expected in batch["planned"].items()
        }
        reports.append(
            audit_retries(dict(planned=list(correctness), runs=3, results=correctness))
        )
        result = replay_policy(batch)
        outcomes[key] = [result["wrong"], result["review"]]

    pair = judge_plan(CASES["near-copy"], mode="pair")
    # p1 and p4 have the correct candidate on the left.
    wrong = sum(overlap(item) == bad for item, bad in zip(pair.values(), "BAAB"))
    observed = dict(
        word_matcher=[judge_check("returns"), judge_check("near-copy")],
        wrong_pair_choices=wrong,
        history_credit=[retrieval(False), retrieval(True)],
        same_retry_report=reports[0] == reports[1] == reports[2],
        wrong_and_review=outcomes,
    )
    expected = dict(
        word_matcher=[dict(passed=11, total=11), dict(passed=7, total=11)],
        wrong_pair_choices=4,
        history_credit=[
            dict(passed=6, total=6, failures=[]),
            dict(passed=6, total=8, failures=[("decoy", True), ("outdated", True)]),
        ],
        same_retry_report=True,
        wrong_and_review={"errors": [2, 0], "pilot": [1, 2], "reviews": [0, 3]},
    )
    return dict(synthetic=True, reproduced=observed == expected, **observed)


def demonstrate(as_json: bool) -> int:
    import json

    def ratio(row):
        return f"{row['passed']}/{row['total']}"

    report = run_challenge()
    if as_json:
        print(json.dumps(report))
    else:
        print("Synthetic counterexamples. These deliberately weak graders run locally.")
        before, after = report["word_matcher"]
        print(
            f"Word matcher   {ratio(before)} on the original case, {ratio(after)} on a near-copy of the reference with 31 in place of 30."
        )
        print(
            f"               Chose the wrong answer in {report['wrong_pair_choices']}/4 comparisons."
        )
        before, after = report["history_credit"]
        print(
            f"Stale history  {ratio(before)} originally, {ratio(after)} with stale chat plus draft and obsolete hits."
        )
        print(
            f"Three histories with the same retry summary? {report['same_retry_report']}."
        )
        print("If two votes agree, act. Otherwise ask a person.")
        for name, (wrong, review) in report["wrong_and_review"].items():
            print(f"  {name:10}  {wrong} wrong automatic decisions, {review} reviews")
        print(
            "Counterexamples reproduced."
            if report["reproduced"]
            else "Unexpected results. Inspect these fixtures."
        )
    return 0 if report["reproduced"] else 1
