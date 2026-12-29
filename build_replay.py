"""Generate the browser replay from the Python fixtures. No live data or API."""

import argparse
import json
from pathlib import Path

from demo import score_run
from empty_index_eval import audit
from empty_index_eval.experiments import support_trials
from empty_index_eval.retries import audit_retries
from empty_index_eval.policy import RULES, replay_policy, support_example
from empty_index_eval.trace import run_bounded
from empty_index_eval.outcomes import outcome_example, audit_outcomes
from fixtures import SCHEDULE
from sqlite_demo import measure, retrieve


def snapshots():
    history = "\n".join(d.text for d in SCHEDULE)
    scores = {}
    for mode, text in (("fresh", ""), ("stale", history)):
        rows = [score_run(mode, SCHEDULE[:n], text) for n in range(len(SCHEDULE) + 1)]
        scores[mode] = [[r.leaky, r.evidence] for r in rows]

    cases = {}
    for rule in ("Full context", "Hit text only", "Trusted source", "Current revision"):
        for check in audit(
            lambda t: measure(t, rule),
            full_score=1,
            check_revision=True,
            cross_history=True,
        ):
            trial = check.trial
            hit = retrieve(trial)
            key = trial.source + ("-stale" if trial.stale_history else "")
            record = cases.setdefault(
                key,
                {
                    "hit": list(hit[:2]) if hit else None,
                    "expected": check.expected,
                    "scores": [],
                },
            )
            record["scores"].append(check.actual)

    batch = support_trials()
    summary = next(c.detail for c in audit_retries(batch) if c.key == "retry_masking")
    policies = {}
    for key in ("pilot", "errors", "reviews"):
        example = support_example(key)
        correctness = {
            case: [v == expected for v in example["votes"][case]]
            for case, expected in example["planned"].items()
        }
        assert audit_retries(batch | {"results": correctness}) == audit_retries(batch)
        if key == "pilot":
            assert batch["results"] == correctness
        policies[key] = {"trials": correctness, "rules": {}}
        for rule in RULES:
            result = replay_policy(example, rule, include_rows=True)
            policies[key]["rules"][rule] = {
                k: result[k]
                for k in ("correct", "wrong", "review", "requested_slots", "rows")
            }
    loop = {}
    for allowed in (5, 1):
        run = run_bounded(
            lambda i: dict(
                action="lookup",
                input_id="refund",
                observation_id="pending",
                decision="continue",
                cost_units=2,
            ),
            max_attempts=5,
            max_identical=allowed,
        )
        loop[run.stop_reason] = [
            run.calls,
            sum(t["cost_units"] for t in run.trace["attempts"]),
        ]
    outcomes = []
    for days in range(1, 8):
        result = audit_outcomes(outcome_example() | {"horizon_hours": 24 * days})
        counts = result["breakdown"]
        outcomes.append(
            {
                key: counts[key]
                for key in ("resolved", "reopened", "refunded", "unresolved")
            }
            | {
                "unknown": result["unknown"],
                "reported": result["automated_success"],
                "total": result["planned"],
            }
        )
    return {
        "outcomes": outcomes,
        "scores": scores,
        "cases": cases,
        "retry": batch,
        "summary": summary,
        "loop": loop,
        "policies": policies,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = Path(__file__).with_name("docs") / "trials.js"
    content = "const trials = " + json.dumps(snapshots(), indent=2) + ";\n"
    if args.check:
        if not output.exists() or output.read_text(encoding="utf-8") != content:
            raise SystemExit("Run python3 build_replay.py to refresh the replay")
    else:
        output.write_text(content, encoding="utf-8")
