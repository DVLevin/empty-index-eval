"""Offline controls for automated graders. See the project README for schemas."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .experiments import experiments
from .judges import judge_plan, score_judge
from .retries import audit_retries
from .trace import audit_trace

LIMIT = 8 * 1024 * 1024


def _unique(items):
    values = dict(items)
    if len(values) != len(items):
        raise ValueError("Duplicate JSON key")
    return values


def _invalid(token):
    raise ValueError("Unexpected numeric constant")


def _load(source):
    if source == "-":
        raw = sys.stdin.buffer.read(LIMIT + 1)
    else:
        with Path(source).open("rb") as stream:
            raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Expected at most 8 MiB")
    return json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=_unique,
        parse_constant=_invalid,
        parse_float=_invalid,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    for name, purpose in (
        ("demo", "Verify the controls against known synthetic faults"),
        ("plan", "Export blind judge inputs as JSON"),
        ("judge", "Check the verdicts for a plan"),
        ("retries", "Check planned cases against repeated trial results"),
        ("trace", "Check an ordered log against its run limits"),
    ):
        sub = subs.add_parser(name, help=purpose)
        if name in ("judge", "plan"):
            sub.add_argument("--mode", choices=("all", "single", "pair"), default="all")
        if name not in ("demo", "plan"):
            sub.add_argument("file", help="UTF-8 JSON file or - for stdin")
        if name != "plan":
            sub.add_argument(
                "--json", action="store_true", help="Print aggregate JSON diagnostics"
            )
    args = parser.parse_args(argv)
    if args.action == "plan":
        print(
            json.dumps(
                {k: asdict(v) for k, v in judge_plan(mode=args.mode).items()}, indent=2
            )
        )
        return 0
    if args.action == "demo":
        rows = experiments()
        ok = sum(row.matched for row in rows)
        if args.json:
            print(
                json.dumps(
                    {
                        "synthetic": True,
                        "matched": ok,
                        "cases": [asdict(r) for r in rows],
                    }
                )
            )
        else:
            print("Synthetic self-test. A match means the control behaved as expected.")
            for row in rows:
                print(
                    f"{'OK' if row.matched else 'MISS':4} {row.name:32} {row.expected_key} = {row.observed_status}"
                )
            print(
                f"{ok}/{len(rows)} expected responses. Your own grader has yet to be tested."
            )
        return 0 if ok == len(rows) else 1

    try:
        data = _load(args.file)
    except (OSError, ValueError, RecursionError):
        print(
            "Input error. Use one readable UTF-8 JSON value up to 8 MiB with unique keys and integer numbers.",
            file=sys.stderr,
        )
        return 2
    try:
        if args.action == "judge":
            checks = score_judge(data, mode=args.mode)
        elif args.action == "retries":
            checks = audit_retries(data)
        else:
            checks = audit_trace(data)
    except ValueError as exc:
        print(f"Invalid {args.action} input. {exc}", file=sys.stderr)
        return 2

    statuses = {check.status for check in checks}
    code = 1 if "fail" in statuses else 2 if "inconclusive" in statuses else 0
    if args.json:
        print(
            json.dumps(
                {
                    "audit": args.action,
                    "exit_code": code,
                    "checks": [asdict(c) for c in checks],
                }
            )
        )
    else:
        for check in checks:
            print(f"{check.status.upper():12} {check.key:21} {check.detail}")
        print(
            (
                "All selected checks passed.",
                "Investigate the failed checks before relying on this score.",
                "Evidence is incomplete. Fill the gaps and rerun.",
            )[code]
        )
    return code


if __name__ == "__main__":
    sys.exit(main())
