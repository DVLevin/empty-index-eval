"""Enumerate the complete four-case, three-vote histories in POLICY.md."""

from collections import Counter
from itertools import product

from empty_index_eval.experiments import support_trials
from empty_index_eval.policy import replay_policy
from empty_index_eval.retries import audit_retries


def enumerate_histories():
    sample = support_trials()
    reference = audit_retries(sample)
    labels = dict(zip(sample["planned"], [True, False, True, False]))
    counts = Counter()
    for bits in product([True, False], repeat=12):
        rows = {k: list(bits[i * 3 : i * 3 + 3]) for i, k in enumerate(labels)}
        if audit_retries(sample | {"results": rows}) != reference:
            continue
        votes = {
            k: [correct == labels[k] for correct in row] for k, row in rows.items()
        }
        result = replay_policy(dict(planned=labels, votes=votes), "agree2")
        counts[result["wrong"], result["review"]] += 1
    return counts


if __name__ == "__main__":
    counts = enumerate_histories()
    print("Wrong automatic decisions, reviews, matching histories")
    for (wrong, reviews), count in sorted(counts.items()):
        print(wrong, reviews, count)
    print(f"{sum(counts.values())} of 4096 histories have the same retry checks.")
