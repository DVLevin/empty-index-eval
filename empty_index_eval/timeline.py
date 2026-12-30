"""Audit an ordered series of memory snapshots against a frozen plan."""

from collections.abc import Callable, Iterator
from copy import deepcopy

from .memory import _quote_matches

__all__ = ["audit_timeline", "timeline_example", "timeline_challenge"]

_COMMON = {"id", "events", "active", "links", "question"}
_PLAN = _COMMON | {"target", "answers"}
_TRACE = _COMMON | {"complete", "hits", "answer"}
_ROWS = {
    "events": {"id", "text"},
    "active": {"id", "key", "source", "quote", "claim"},
    "links": {"old", "new", "source"},
    "hits": {"id", "text"},
}


def _text(value: object) -> bool:
    return type(value) is str and bool(value.strip())


def _id(value: object) -> bool:
    return _text(value) and value == value.strip()


def _rows(rows: list, stage: str) -> dict[str, dict]:
    """Use stable IDs, never the deadline or claim, to identify records."""
    if type(rows) is not list:
        raise ValueError(f"Expected a list for {stage}")
    records = {}
    primary = "old" if stage == "links" else "id"
    for row in rows:
        if type(row) is not dict or row.keys() != _ROWS[stage]:
            raise ValueError(f"Unexpected record shape in {stage}")
        for key, value in row.items():
            if key == "new" and value is None:
                continue
            valid = _text if key in {"quote", "claim", "text"} else _id
            if not valid(value):
                raise ValueError(f"Invalid record in {stage}")
        if row[primary] in records:
            raise ValueError(f"Duplicate record in {stage}")
        records[row[primary]] = row
    return records


def _steps(rows: list, *, planned: bool) -> dict[str, dict]:
    if type(rows) is not list or (planned and not rows):
        raise ValueError("Expected a nonempty timeline plan and a list of observations")
    steps = {}
    for step in rows:
        if type(step) is not dict or not _id(step.get("id")) or step["id"] in steps:
            raise ValueError("Each step needs a unique ID")
        if (planned and step.keys() != _PLAN) or (not planned and step.keys() - _TRACE):
            raise ValueError("Unexpected step fields")
        if "question" in step and not _text(step["question"]):
            raise ValueError("Expected a nonblank question")
        steps[step["id"]] = step
    return steps


def _validate_plan(steps: dict) -> None:
    """Check that the reference itself explains every change of identity."""
    seen_events = {}
    previous = {}
    history = {}
    for step in steps.values():
        events = _rows(step["events"], "events")
        active = _rows(step["active"], "active")
        links = _rows(step["links"], "links")
        fresh = events.keys() - seen_events.keys()
        if any(events[k] != seen_events[k] for k in events.keys() - fresh):
            raise ValueError("A replay must preserve the original event")
        seen_events.update(events)
        by_key = {fact["key"]: fact for fact in active.values()}
        if len(by_key) != len(active):
            raise ValueError("Use one active version per key")

        question = step["question"].strip().casefold()
        for identity, fact in active.items():
            if identity in history:
                raise ValueError("A closed fact cannot become active again")
            if question in (
                fact["quote"].strip().casefold(),
                fact["claim"].strip().casefold(),
            ):
                raise ValueError("A question cannot serve as its own evidence")
            if identity in previous:
                if fact != previous[identity]:
                    raise ValueError("A fact cannot change in place")
            elif fact["source"] not in fresh or not _quote_matches(
                fact["quote"], events[fact["source"]]["text"]
            ):
                raise ValueError("Ground each new fact in a new event from this step")

        if any(links.get(k) != link for k, link in history.items()):
            raise ValueError("History must be cumulative and immutable")
        removed = previous.keys() - active.keys()
        if links.keys() - history.keys() != removed:
            raise ValueError("Link exactly the facts removed at this step")
        for old in removed:
            link = links[old]
            successor = by_key.get(previous[old]["key"])
            if link["source"] not in fresh or link["new"] != (
                successor and successor["id"]
            ):
                raise ValueError(
                    "A closure needs a new event and the correct successor"
                )
            if successor and link["source"] != successor["source"]:
                raise ValueError("A replacement and its link must share a source")
        previous, history = active, links

        target, answers = step["target"], step["answers"]
        if target is not None and (not _id(target) or target not in active):
            raise ValueError("Choose an active target or null")
        if (
            type(answers) is not list
            or not answers
            or not all(_text(a) and a.strip().casefold() != question for a in answers)
            or len(answers) != len(set(answers))
        ):
            raise ValueError("Declare distinct answer strings other than the question")
    if not seen_events:
        raise ValueError("Declare at least one event")


def _compare(step: dict, row: dict, in_order: bool) -> tuple[list, list]:
    if "complete" in row and type(row["complete"]) is not bool:
        raise ValueError("Expected a boolean completeness flag")
    failures = [] if in_order else ["order"]
    missing = [] if row.get("complete") else ["complete"]
    target = step["target"]
    abstain = target is None
    hits = (
        []
        if abstain
        else [
            {"id": target, "text": fact["claim"]}
            for fact in step["active"]
            if fact["id"] == target
        ]
    )
    for field in ("events", "active", "links", "question", "hits"):
        if field not in row:
            missing.append(field)
            continue
        observed = row[field]
        expected = hits if field == "hits" else step[field]
        if field in _ROWS:
            records = _rows(observed, field)
            # Ignore row order only within the two complete snapshots.
            if field in ("active", "links"):
                observed = records
                expected = _rows(expected, field)
        if observed != expected:
            failures.append(field)

    answer = row.get("answer", {})
    if (
        type(answer) is not dict
        or answer.keys() - {"text", "abstained", "citations"}
        or ("text" in answer and not _text(answer["text"]))
        or ("abstained" in answer and type(answer["abstained"]) is not bool)
        or (
            "citations" in answer
            and (
                type(answer["citations"]) is not list
                or not all(_id(k) for k in answer["citations"])
                or len(set(answer["citations"])) != len(answer["citations"])
            )
        )
    ):
        raise ValueError("Invalid answer record")
    for key, stage, ok in (
        ("text", "answer", answer.get("text") in step["answers"]),
        ("abstained", "decision", answer.get("abstained") is abstain),
        (
            "citations",
            "citations",
            answer.get("citations") == ([] if abstain else [target]),
        ),
    ):
        if key not in answer:
            missing.append(stage)
        elif not ok:
            failures.append(stage)
    return failures, missing


def audit_timeline(plan: list[dict], trace: list[dict]) -> dict:
    """Audit every planned step. A known mismatch takes priority over a gap.

    Return counts, one-based positions and fixed stage labels only. Invalid
    plans, malformed records and ambiguous joins raise ValueError. See TIMELINE.md.
    """
    steps = _steps(plan, planned=True)
    _validate_plan(steps)
    observed = _steps(trace, planned=False)
    if observed.keys() - steps.keys():
        raise ValueError("Unexpected observation outside the plan")
    # Keep gaps from making all later steps look out of order.
    order = iter(observed)
    results = []
    for position, (key, step) in enumerate(steps.items(), 1):
        if key in observed:
            failures, missing = _compare(step, observed[key], next(order) == key)
        else:
            failures, missing = [], ["step"]
        status = "fail" if failures else "inconclusive" if missing else "pass"
        results.append(
            dict(step=position, status=status, failures=failures, missing=missing)
        )
    failed = sum(r["status"] == "fail" for r in results)
    missing = sum(r["status"] == "inconclusive" for r in results)
    status = "fail" if failed else "inconclusive" if missing else "pass"
    return dict(
        passed=status == "pass",
        status=status,
        total=len(results),
        matched=len(results) - failed - missing,
        failed=failed,
        missing=missing,
        steps=results,
    )


def timeline_example() -> dict:
    """Independent objects for a fictional print order with two equal deadlines."""
    proof = "The proof is due Tuesday."
    plates = "The plates are due Tuesday."
    update = "The proof is now due Friday."
    a = dict(id="proof-1", key="proof", source="e1", quote=proof, claim=proof)
    b = dict(id="plates-1", key="plates", source="e2", quote=plates, claim=plates)
    c = dict(id="proof-2", key="proof", source="e3", quote=update, claim=update)
    moved = dict(old="proof-1", new="proof-2", source="e3")
    closed = dict(old="plates-1", new=None, source="e4")
    first = dict(id="e1", text=proof)
    second = dict(id="e2", text=plates)
    third = dict(id="e3", text="Correction. " + update)
    fourth = dict(id="e4", text="Cancel the plates.")
    q1 = "When is the proof due?"
    q2 = "When are the plates due?"
    refusal = "There is no active deadline for the plates."
    # This fixture is constructed by hand. Real observations must be read back
    # independently. Deep-copy each row so editing one step cannot affect another.
    plan, trace = [], []
    for key, event, active, links, question, target, answers in (
        ("start", first, [a], [], q1, "proof-1", ["Tuesday."]),
        ("add", second, [a, b], [], q2, "plates-1", ["Tuesday."]),
        ("move", third, [b, c], [moved], q1, "proof-2", ["Friday.", update]),
        ("late", first, [b, c], [moved], q1, "proof-2", ["Friday."]),
        ("cancel", fourth, [c], [moved, closed], q2, None, [refusal]),
        ("repeat", second, [c], [moved, closed], q2, None, [refusal]),
    ):
        snapshot = dict(
            id=key, events=[event], active=active, links=links, question=question
        )
        plan.append(deepcopy(dict(snapshot, target=target, answers=answers)))
        hits = [dict(id=f["id"], text=f["claim"]) for f in active if f["id"] == target]
        answer = dict(
            text=answers[0],
            abstained=target is None,
            citations=[target] if target else [],
        )
        trace.append(deepcopy(dict(snapshot, complete=True, hits=hits, answer=answer)))
    return dict(plan=plan, trace=trace)


def _trials() -> Iterator[tuple[str, str, list, list]]:
    pair = timeline_example()
    plan, valid = pair["plan"], pair["trace"]
    yield "valid", "pass", plan, valid
    t = deepcopy(valid)
    t[2]["active"].reverse()
    t[2]["answer"]["text"] = plan[2]["answers"][1]
    t[4]["links"].reverse()
    yield "alternate_answer_and_order", "pass", plan, t
    # Keep the correct answer visible even while the stored state is corrupted.
    t = deepcopy(valid)
    t[1]["active"].pop(0)
    yield "merge_equal", "fail", plan, t
    t = deepcopy(valid)
    t[2]["active"].pop(0)
    t[2]["links"].append(dict(old="plates-1", new="proof-2", source="e3"))
    yield "replace_all", "fail", plan, t
    t = deepcopy(valid)
    t[2].update(active=t[1]["active"], links=[])
    yield "freeze_all", "fail", plan, t
    t = deepcopy(valid)
    t[3]["active"] = t[1]["active"]
    yield "accept_stale", "fail", plan, t
    t = deepcopy(valid)
    t[5]["active"] = t[3]["active"]
    yield "revive_cancelled", "fail", plan, t
    t = deepcopy(valid)
    t[2]["events"][0]["id"] = "e2"
    yield "different_event", "fail", plan, t
    t = deepcopy(valid)
    t[1]["active"][0]["source"] = "e2"
    yield "wrong_source", "fail", plan, t
    t = deepcopy(valid)
    t[1]["active"][0]["quote"] = "Tuesday"
    yield "changed_quote", "fail", plan, t
    t = deepcopy(valid)
    t[2]["links"][0]["new"] = "plates-1"
    yield "wrong_successor", "fail", plan, t
    t = deepcopy(valid)
    t[4]["links"][1]["source"] = "e3"
    yield "wrong_cancellation", "fail", plan, t
    t = deepcopy(valid)
    t[5]["links"].pop(0)
    yield "lost_history", "fail", plan, t
    t = deepcopy(valid)
    t[0], t[1] = t[1], t[0]
    yield "out_of_order", "fail", plan, t
    t = deepcopy(valid)
    t[1]["question"] = t[0]["question"]
    yield "different_question", "fail", plan, t
    t = deepcopy(valid)
    t[1]["hits"] = t[0]["hits"]
    yield "wrong_job_same_deadline", "fail", plan, t
    t = deepcopy(valid)
    t[3]["hits"][0]["text"] = t[0]["hits"][0]["text"]
    yield "stale_text", "fail", plan, t
    t = deepcopy(valid)
    t[3]["answer"]["text"] = "Tuesday."
    yield "stale_answer", "fail", plan, t
    t = deepcopy(valid)
    t[2]["answer"]["citations"] = ["proof-1"]
    yield "stale_citation", "fail", plan, t
    t = deepcopy(valid)
    t[4]["answer"]["abstained"] = False
    yield "false_decision", "fail", plan, t
    t = deepcopy(valid)
    t[4]["hits"] = t[1]["hits"]
    yield "unsupported_refusal_hit", "fail", plan, t
    t = deepcopy(valid)
    t[5]["answer"]["citations"] = ["plates-1"]
    yield "cited_refusal", "fail", plan, t
    yield "missing_step", "inconclusive", plan, valid[:1] + valid[2:]
    t = deepcopy(valid)
    t[2]["complete"] = False
    yield "partial_step", "inconclusive", plan, t
    t = deepcopy(valid)
    del t[4]["hits"]
    yield "unobserved_empty", "inconclusive", plan, t
    t[2]["links"] = []
    yield "broken_link_and_gap", "fail", plan, t


def timeline_challenge(grader: Callable[[list, list], str] | None = None) -> dict:
    """Challenge a grader returning pass, fail or inconclusive. Hide callback errors."""
    cases = {}
    for name, expected, plan, trace in _trials():
        if grader is None:
            observed = audit_timeline(plan, trace)["status"]
        else:
            try:
                value = grader(deepcopy(plan), deepcopy(trace))
                observed = (
                    value
                    if type(value) is str and value in ("pass", "fail", "inconclusive")
                    else None
                )
            except Exception:
                observed = None
        cases[name] = dict(
            expected=expected, observed=observed, matched=expected == observed
        )
    failures = [k for k, row in cases.items() if not row["matched"]]
    return dict(
        synthetic=True,
        reproduced=not failures,
        passed=len(cases) - len(failures),
        total=len(cases),
        failures=failures,
        cases=cases,
    )
