"""Run the controls against either grader. Exit 1 if any control fails."""

import argparse
from dataclasses import replace

from empty_index_eval import Trial, audit
from demo import score_run
from fixtures import QUESTIONS, SCHEDULE


def measure(trial: Trial, grader: str) -> int:
    index = {
        "empty": (),
        "decoy": tuple(replace(d, id=f"copy-{d.id}") for d in SCHEDULE),
        "correct": SCHEDULE,
    }[trial.source]
    history = "\n".join(d.text for d in SCHEDULE) if trial.stale_history else ""
    result = score_run(trial.source, index, history)
    return {"context": result.leaky, "evidence": result.evidence}[grader]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grader", choices=("context", "evidence"), default="evidence")
    args = parser.parse_args()
    checks = audit(
        lambda trial: measure(trial, args.grader), full_score=2 * len(QUESTIONS)
    )
    for check in checks:
        print(check)
    return 0 if all(check.passed for check in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
