"""Offline controls for AI graders and decisions. See the project README for schemas."""

import argparse
import json
import math
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .binding import bound_plan, score_bound
from .experiments import experiments
from .judges import CASES, judge_plan, score_judge
from .policy import RULES, Costs, replay_policy, support_example
from .retries import retry_report
from .trace import audit_trace

LIMIT = 8 * 1024 * 1024


def _unique(items):
    values = dict(items)
    if len(values) != len(items):
        raise ValueError("Duplicate JSON key")
    return values


def _invalid(token):
    raise ValueError("Unexpected numeric constant")


def _finite(token):
    number = float(token)
    if not math.isfinite(number):
        raise ValueError("Nonfinite number")
    return number


def _load(source, *, decimals=False):
    try:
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
            parse_float=_finite if decimals else _invalid,
        )
    except (OSError, ValueError, RecursionError, OverflowError):
        numbers = "finite" if decimals else "integer"
        raise ValueError(
            f"Use readable UTF-8 JSON up to 8 MiB with unique keys and {numbers} numbers."
        ) from None


def _arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    subs = parser.add_subparsers(dest="action", required=True)
    for name, purpose in (
        ("graph", "Check the evidence chain for a graph answer"),
        ("memory", "Check a memory trace from write through answer"),
        ("timeline", "Check state, sources, search and answers at every step"),
        ("outcomes", "Compare reported success with independent receipts"),
        ("suite", "Audit a fixed plan against recorded boolean verdicts"),
        ("demo", "Verify the controls against known synthetic faults"),
        ("challenge", "Show how shallow graders passed the original checks"),
        ("example", "Print a synthetic policy input for local replay"),
        ("plan", "Export blind judge inputs as JSON"),
        ("judge", "Check the verdicts for a plan"),
        ("retries", "Check planned cases against repeated trial results"),
        ("trace", "Check an ordered log against its run limits"),
        ("policy", "Replay a binary rule against independently labeled decisions"),
        ("promptfoo", "Replay decisions in a planned Promptfoo JSON export"),
    ):
        sub = subs.add_parser(name, help=purpose)
        if name == "example":
            sub.add_argument(
                "--history", choices=("pilot", "errors", "reviews"), default="pilot"
            )
        if name in ("judge", "plan"):
            sub.add_argument("--mode", choices=("all", "single", "pair"), default="all")
            sub.add_argument("--case", choices=tuple(CASES), default="returns")
            sub.add_argument(
                "--bind",
                metavar="META",
                help="Run metadata JSON. Required for additional cases.",
            )
        if name == "timeline":
            sub.add_argument(
                "--plan",
                metavar="PLAN",
                help="Read the plan separately and use file for the observed list",
            )
        if name == "promptfoo":
            sub.add_argument(
                "--plan", required=True, help="Predeclared Promptfoo plan JSON"
            )
        if name in ("policy", "promptfoo"):
            sub.add_argument(
                "--rule", choices=RULES, default="agree2", help="Use agree2 by default"
            )
            sub.add_argument(
                "--costs",
                nargs=3,
                type=int,
                metavar=("CALL", "REVIEW", "MISTAKE"),
                help="Hypothetical integer unit costs",
            )
            sub.add_argument(
                "--max-wrong",
                type=int,
                default=0,
                help="Wrong automatic decisions allowed (default 0)",
            )
            sub.add_argument("--max-reviews", type=int, help="Optional review capacity")
            sub.add_argument(
                "--rows",
                action="store_true",
                help="Include 1-based position in the plan and decision outcome",
            )
        if name in ("graph", "memory", "outcomes", "timeline"):
            inputs = sub.add_mutually_exclusive_group(required=True)
            inputs.add_argument(
                "--example", action="store_true", help="Print fictional input JSON"
            )
            inputs.add_argument(
                "--challenge", action="store_true", help="Run the grader controls"
            )
            inputs.add_argument(
                "file", nargs="?", help="UTF-8 JSON file or - for stdin"
            )
        elif name not in ("demo", "plan", "example", "challenge"):
            sub.add_argument("file", help="UTF-8 JSON file or - for stdin")
        if name not in ("plan", "example"):
            sub.add_argument(
                "--json", action="store_true", help="Print structured JSON diagnostics"
            )
    return parser.parse_args(argv)


def _self_test(args):
    rows = experiments()
    ok = sum(row.matched for row in rows)
    if args.json:
        print(
            json.dumps(
                {"synthetic": True, "matched": ok, "cases": [asdict(r) for r in rows]}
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


def _policy(args, batch):
    result = replay_policy(
        batch,
        args.rule,
        costs=Costs(*args.costs) if args.costs else None,
        max_wrong=args.max_wrong,
        max_reviews=args.max_reviews,
        include_rows=args.rows,
    )
    code = {"fail": 1, "inconclusive": 2, "pass": 0}[result["status"]]
    if args.json:
        print(json.dumps(dict(audit=args.action, exit_code=code, **result)))
    else:
        print(
            f"{result['status'].upper()}  {args.rule} on {result['cases']} planned cases"
        )
        print(
            f"Automatic decisions  {result['correct']} correct, {result['wrong']} wrong"
        )
        print(f"Human reviews        {result['review']} requested, outcomes unknown")
        print(f"Missing evidence     {result['missing']} cases")
        print(
            f"Votes observed       {result['observed_votes']}/{result['requested_slots']} required slots"
        )
        capacity = "unlimited" if args.max_reviews is None else str(args.max_reviews)
        print(
            f"Limits               at most {args.max_wrong} wrong, review capacity {capacity}"
        )
        if args.costs:
            breakdown = result["modeled_cost"]
            print(
                "Modeled cost         "
                + (
                    f"{breakdown['total']} units (calls {breakdown['calls']} + reviews {breakdown['reviews']} + mistakes {breakdown['mistakes']})"
                    if breakdown
                    else "unknown until missing votes are supplied"
                )
            )
        for reason in result["reasons"]:
            print(
                "  "
                + {
                    "wrong_limit": "Wrong automatic decisions exceed the limit.",
                    "review_limit": "Human reviews exceed capacity.",
                    "missing_votes": "Collect the missing votes before comparing totals.",
                    "no_automatic_decisions": "No automatic decisions were observed.",
                }[reason]
            )
        for row in result.get("rows", []):
            print(f"  Plan row {row['row']}  {row['outcome']}  ({row['slots']} slots)")
    return code


def _evidence(args):
    from .memory import audit_memory, memory_challenge, memory_example
    from .graph import grade_chain, graph_controls, graph_example

    graph = args.action == "graph"
    if args.example:
        print(json.dumps(graph_example() if graph else memory_example(), indent=2))
        return 0
    if args.challenge:
        if graph:
            rows = graph_controls()
            passed = sum(row["passed"] for row in rows)
            report = dict(
                synthetic=True,
                reproduced=bool(rows) and passed == len(rows),
                passed=passed,
                total=len(rows),
                cases=rows,
            )
        else:
            report = memory_challenge()
        ok = report["reproduced"]
        summary = f"{report['passed']}/{report['total']} fictional controls matched expectations"
    else:
        data = _load(args.file)
        key = "answer" if graph else "trace"
        if not isinstance(data, dict) or set(data) != {"case", key}:
            raise ValueError(f"Expected exactly case and {key}.")
        report = (grade_chain if graph else audit_memory)(data["case"], data[key])
        ok = report["passed"]
        summary = (
            report["reason"]
            if graph
            else ", ".join(report["failures"]) or "All stages matched"
        )
    code = 0 if ok else 1
    if args.json:
        print(json.dumps(dict(report, audit=args.action, exit_code=code)))
    else:
        print(("PASS" if ok else "FAIL"), args.action, "·", summary)
    return code


def _checks(args):
    if args.action == "suite":
        from .suite import audit_verdicts

        result = audit_verdicts(_load(args.file, decimals=True))
        summary = (
            f"{result['matched']}/{result['total']} matched · "
            f"{result['false_accept']} false accepts, {result['false_reject']} false rejects · "
            f"{result['missing']} missing, {result['unknown']} unknown, {result['error']} errors"
        )
    elif args.action == "timeline":
        from .timeline import audit_timeline, timeline_challenge, timeline_example

        if args.plan is not None and (args.example or args.challenge):
            raise ValueError("Use --plan only with an observed timeline file.")
        if args.example:
            print(json.dumps(timeline_example(), indent=2))
            return 0
        if args.challenge:
            result = timeline_challenge()
            result["status"] = "pass" if result["reproduced"] else "fail"
            summary = f"{result['passed']}/{result['total']} fictional controls matched expectations"
        else:
            if args.plan is not None:
                if args.file == args.plan == "-":
                    raise ValueError("Use stdin for at most one input.")
                result = audit_timeline(_load(args.plan), _load(args.file))
            else:
                data = _load(args.file)
                if type(data) is not dict or data.keys() != {"plan", "trace"}:
                    raise ValueError("Expected exactly plan and trace.")
                result = audit_timeline(**data)
            summary = (
                f"{result['matched']}/{result['total']} steps matched · "
                f"{result['failed']} failed, {result['missing']} inconclusive"
            )
    else:
        from .outcomes import audit_outcomes, outcome_challenge, outcome_example

        if args.example:
            print(json.dumps(outcome_example(), indent=2))
            return 0
        if args.challenge:
            result = outcome_challenge()
            result["status"] = "pass" if result["reproduced"] else "fail"
            summary = f"{result['passed']}/{result['total']} fictional controls matched expectations"
        else:
            result = audit_outcomes(_load(args.file))
            summary = (
                f"{result['automated_observed']}/{result['planned']} declarations received · "
                f"{result['automated_success']}/{result['planned']} reported successful · "
                f"{result['verified_success']}/{result['planned']} verified · "
                f"{result['known_failure']} failed, {result['unknown']} unknown"
            )
    code = {"pass": 0, "fail": 1, "inconclusive": 2}[result["status"]]
    if args.json:
        print(json.dumps(dict(result, audit=args.action, exit_code=code)))
    else:
        print(result["status"].upper(), args.action, "·", summary)
        for step in result.get("steps", []):
            for field in ("failures", "missing"):
                if step[field]:
                    print(f"  Step {step['step']} · {field} · {', '.join(step[field])}")
    return code


def _run(args):
    if args.action in ("suite", "outcomes", "timeline"):
        return _checks(args)
    if args.action in ("memory", "graph"):
        return _evidence(args)
    if args.action == "example":
        print(json.dumps(support_example(args.history), indent=2))
        return 0
    if args.action == "demo":
        return _self_test(args)
    if args.action == "challenge":
        from .challenge import demonstrate

        return demonstrate(args.json)

    if sum(getattr(args, key, None) == "-" for key in ("file", "bind", "plan")) > 1:
        raise ValueError("Use stdin for at most one input.")
    if args.action in ("plan", "judge"):
        if args.case != "returns" and args.bind is None:
            raise ValueError(
                "Supply --bind META for additional cases to avoid mixing verdicts."
            )
        case = CASES[args.case]
        if args.bind is not None:
            meta = _load(args.bind)
        if args.action == "plan":
            plan = (
                bound_plan(meta, case, mode=args.mode)
                if args.bind is not None
                else {k: asdict(v) for k, v in judge_plan(case, mode=args.mode).items()}
            )
            print(json.dumps(plan, indent=2))
            return 0

    data = _load(args.file, decimals=args.action == "promptfoo")
    extra = {}
    if args.action == "promptfoo":
        from .promptfoo import import_promptfoo

        return _policy(args, import_promptfoo(_load(args.plan), data))
    if args.action == "policy":
        return _policy(args, data)
    if args.action == "judge":
        checks = (
            score_bound(data, meta, case, mode=args.mode)
            if args.bind is not None
            else score_judge(data, mode=args.mode)
        )
        extra["bound"] = args.bind is not None
    elif args.action == "retries":
        checks, extra["counts"] = retry_report(data)
    else:
        checks = audit_trace(data)
    statuses = {check.status for check in checks}
    code = 1 if "fail" in statuses else 2 if "inconclusive" in statuses else 0
    if args.json:
        print(
            json.dumps(
                dict(
                    audit=args.action,
                    exit_code=code,
                    checks=[asdict(c) for c in checks],
                    **extra,
                )
            )
        )
    else:
        if args.action == "judge" and args.bind is None:
            print("Unbound verdicts. Use --bind to detect stale results.")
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


def main(argv=None):
    args = _arguments(argv)
    try:
        return _run(args)
    except ValueError as exc:
        if getattr(args, "json", False):
            print(
                json.dumps(dict(audit=args.action, exit_code=2, error=str(exc))),
                file=sys.stderr,
            )
        else:
            print(f"Invalid {args.action} input. {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
