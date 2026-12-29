# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["ragas==0.4.4"]
# ///
"""Optional integration. Run with uv run --python 3.12 ragas_demo.py."""

import os
from importlib.metadata import version
from math import isnan

from empty_index_eval import Trial, audit
from sqlite_demo import CURRENT_REVISION, POLICY, retrieve


def compare() -> None:
    # Only the local ID comparison metric runs. No model or credentials are needed.
    os.environ["RAGAS_DO_NOT_TRACK"] = "true"
    from ragas import SingleTurnSample
    from ragas.metrics import IDBasedContextPrecision

    print(f"Ragas {version('ragas')} / IDBasedContextPrecision")
    metric = IDBasedContextPrecision()

    for versioned in (False, True):

        def key(source: str, revision: int) -> str:
            return f"{source}@{revision}" if versioned else source

        def measure(trial: Trial) -> float:
            hit = retrieve(trial)
            ids = [] if hit is None else [key(hit[0], hit[1])]
            sample = SingleTurnSample(
                reference_context_ids=[key(POLICY, CURRENT_REVISION)],
                retrieved_context_ids=ids,
            )
            raw = metric.single_turn_score(sample)
            print(
                f"{trial.source:10} stale={str(trial.stale_history):5}  IDs={ids!s:26} raw={raw}"
            )
            # Precision is undefined for an empty list. This app's rule gives
            # no retrieval credit for no hit. Never hide NaN on a nonempty list.
            return 0 if not ids and isnan(raw) else raw

        print("\nID + revision" if versioned else "\nID alone")
        checks = audit(measure, full_score=1, check_revision=True)
        print(
            f"{sum(c.passed for c in checks)}/{len(checks)} checks under the shop's rule"
        )
        for check in checks:
            if not check.passed:
                print(check)
        if versioned and any(not c.passed for c in checks):
            raise SystemExit(1)


if __name__ == "__main__":
    compare()
