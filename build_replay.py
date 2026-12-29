"""Generate the browser replay from the Python fixtures. No live data or API."""

import argparse
import json
from pathlib import Path

from demo import score_run
from empty_index_eval import audit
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
            lambda t: measure(t, rule), full_score=1, check_revision=True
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

    return {"scores": scores, "cases": cases}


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
