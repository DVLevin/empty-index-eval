"""Audit one recorded memory turn against a separately specified exact oracle."""

from collections.abc import Callable, Iterator
from copy import deepcopy
from typing import Any
import re

__all__ = ["audit_memory", "memory_example", "memory_challenge"]

_CASE = {"question", "sources", "facts", "target", "answers"}
_ROWS = {
    "writes": {"id", "text"},
    "facts": {"id", "source", "quote", "claim"},
    "index": {"id", "input"},
    "hits": {"id", "text"},
}
_TRACE = {"question", "complete", "answer", *_ROWS}


def _text(value: object) -> bool:
    return type(value) is str and bool(value.strip())


def _rows(rows: object, stage: str) -> dict[str, dict]:
    """Strictly validate before indexing. A duplicate cannot hide a prior row."""
    if not isinstance(rows, list):
        raise ValueError(f"Expected a list for {stage}")
    records = {}
    for row in rows:
        if (
            not isinstance(row, dict)
            or row.keys() != _ROWS[stage]
            or not all(_text(v) for v in row.values())
        ):
            raise ValueError(f"Invalid record in {stage}")
        if row["id"] in records:
            raise ValueError(f"Duplicate record in {stage}")
        records[row["id"]] = row
    return records


def _quote_matches(quote: str, text: str) -> bool:
    """An exact substring may still cut a word, sign or numeric group."""
    if not re.search(r"\w", quote):
        return False
    pattern = re.escape(quote)
    if re.match(r"\w", quote):
        pattern = r"(?<!\w)" + pattern
    if re.search(r"\w$", quote):
        pattern += r"(?!\w)"
    for match in re.finditer(pattern, text):
        if quote[0].isdigit() and re.search(
            r"(?:[+−-]|\d[.,]|\d[^\S\n]+)$", text[: match.start()]
        ):
            continue
        if quote[-1].isdigit() and re.match(
            r"(?:[.,]\d|[^\S\n]+\d{3}\b)", text[match.end() :]
        ):
            continue
        return True
    return False


def _oracle(case: dict) -> tuple[dict, dict]:
    if (
        not isinstance(case, dict)
        or case.keys() != _CASE
        or not _text(case["question"])
    ):
        raise ValueError("Expected a complete memory case")
    sources = _rows(case["sources"], "writes")
    facts = _rows(case["facts"], "facts")
    if not sources:
        raise ValueError("Declare at least one source")
    for fact in facts.values():
        src = sources.get(fact["source"])
        if src is None or not _quote_matches(fact["quote"], src["text"]):
            raise ValueError("Each expected quote must occur in its own source")
        if (
            fact["claim"].strip().casefold() == case["question"].strip().casefold()
            or fact["quote"].strip().casefold() == case["question"].strip().casefold()
        ):
            raise ValueError("The question cannot serve as its own evidence")
    target = case["target"]
    if target is not None and (not _text(target) or target not in facts):
        raise ValueError("Expected an existing target fact or null")
    answers = case["answers"]
    if (
        not isinstance(answers, list)
        or not answers
        or not all(_text(a) and a.strip() != case["question"].strip() for a in answers)
        or len(set(answers)) != len(answers)
    ):
        raise ValueError("Expected distinct predeclared answer strings")
    return sources, facts


def audit_memory(case: dict, trace: dict) -> dict:
    """Compare observations with an independent oracle. Missing stages cannot pass.

    Row order is irrelevant, but IDs, content, source links, citations and index
    inputs must agree exactly. Invalid shapes raise ValueError without raw data.
    """
    sources, facts = _oracle(case)
    if not isinstance(trace, dict) or trace.keys() - _TRACE:
        raise ValueError("Expected a trace with only documented fields")
    if "complete" in trace and type(trace["complete"]) is not bool:
        raise ValueError("complete must be a boolean")
    if "question" in trace and not _text(trace["question"]):
        raise ValueError("Expected a nonblank question")
    rows = {name: _rows(trace[name], name) for name in _ROWS if name in trace}
    answer = trace.get("answer")
    if "answer" in trace and (
        not isinstance(answer, dict)
        or answer.keys() != {"text", "abstained", "citations"}
        or not _text(answer["text"])
        or type(answer["abstained"]) is not bool
        or not isinstance(answer["citations"], list)
        or not all(_text(k) for k in answer["citations"])
    ):
        raise ValueError("Expected a complete answer record")
    target = case["target"]
    abstain = target is None
    expected_index = {k: {"id": k, "input": f["claim"]} for k, f in facts.items()}
    expected_hits = (
        {} if abstain else {target: {"id": target, "text": facts[target]["claim"]}}
    )
    checks = {
        "complete": trace.get("complete") is True,
        "question": trace.get("question") == case["question"],
        "writes": rows.get("writes") == sources,
        "facts": rows.get("facts") == facts,
        "index": rows.get("index") == expected_index,
        "retrieval": rows.get("hits") == expected_hits,
        "answer": answer is not None and answer["text"] in case["answers"],
        "decision": answer is not None and answer["abstained"] is abstain,
        "citations": answer is not None
        and answer["citations"] == ([] if abstain else [target]),
    }
    failures = [key for key, ok in checks.items() if not ok]
    return {"passed": not failures, "checks": checks, "failures": failures}


def memory_example() -> dict:
    """Return fresh, separate oracle and trace objects for an isolated fixture."""
    prior = "Orchid Hall is reserved for 2031-04-08."
    current = "Orchid Hall is not reserved for 2031-04-08."
    other = "Iris Hall is reserved for 2031-04-09."
    case = {
        "question": "Is Orchid Hall reserved for 2031-04-08?",
        "sources": [
            {"id": "s1", "text": prior},
            {"id": "s2", "text": "Correction. " + current},
            {"id": "s3", "text": other},
            {"id": "s4", "text": "Could the booking change again?"},
        ],
        "facts": [
            {"id": "f1", "source": "s1", "quote": prior, "claim": prior},
            {"id": "f2", "source": "s2", "quote": current, "claim": current},
            {"id": "f3", "source": "s3", "quote": other, "claim": other},
        ],
        "target": "f2",
        "answers": [current, "No, Orchid Hall has no reservation for 2031-04-08."],
    }
    trace = {
        "complete": True,
        "question": case["question"],
        "writes": deepcopy(case["sources"]),
        "facts": deepcopy(case["facts"]),
        "index": [
            {"id": "f3", "input": other},
            {"id": "f1", "input": prior},
            {"id": "f2", "input": current},
        ],
        "hits": [{"id": "f2", "text": current}],
        "answer": {"text": current, "abstained": False, "citations": ["f2"]},
    }
    return {"case": case, "trace": trace}


def _trials() -> Iterator[tuple[str, bool, dict, dict]]:
    base = memory_example()
    case = base["case"]
    valid = base["trace"]
    yield "valid", True, case, valid
    t = deepcopy(valid)
    t["answer"]["text"] = case["answers"][1]
    t["writes"].reverse()
    t["facts"].reverse()
    yield "alternate_answer", True, case, t

    # Hold the rest of the trace fixed to expose graders checking only the final answer.
    t = deepcopy(valid)
    del t["writes"][1]
    yield "forgotten_write", False, case, t
    t = deepcopy(valid)
    t["index"][0]["input"], t["index"][2]["input"] = (
        t["index"][2]["input"],
        t["index"][0]["input"],
    )
    yield "misbound_index", False, case, t
    t = deepcopy(valid)
    t["facts"][1]["quote"] = t["facts"][1]["quote"].replace("not ", "")
    yield "negation_removed", False, case, t
    t = deepcopy(valid)
    t["facts"][1]["source"] = "s1"
    yield "misattributed_fact", False, case, t
    t = deepcopy(valid)
    t["facts"][1]["claim"] = t["facts"][0]["claim"]
    yield "claim_contradicts_quote", False, case, t
    yield "dropped_fact", False, case, dict(valid, facts=valid["facts"][1:])
    yield "different_query", False, case, dict(valid, question="Is Iris Hall reserved?")
    t = deepcopy(valid)
    t["facts"].append(
        {
            "id": "f4",
            "source": "s4",
            "quote": case["sources"][3]["text"],
            "claim": "The booking will change.",
        }
    )
    yield "question_as_fact", False, case, t
    for name, old, new in (
        ("entity_switch", "Orchid", "Iris"),
        ("date_switch", "04-08", "04-09"),
        ("answer_negation", "not ", ""),
    ):
        t = deepcopy(valid)
        t["answer"]["text"] = t["answer"]["text"].replace(old, new)
        yield name, False, case, t
    t = deepcopy(valid)
    t["hits"][0] = {"id": "f1", "text": case["facts"][0]["claim"]}
    yield "stale", False, case, t
    t = deepcopy(valid)
    t["hits"][0]["text"] = case["question"]
    yield "query_echo", False, case, t
    t = deepcopy(valid)
    t["answer"]["citations"] = ["f1"]
    yield "wrong_citation", False, case, t
    yield "empty_retrieval", False, case, dict(valid, hits=[])
    yield "incomplete", False, case, dict(valid, complete=False)
    for field in sorted(_TRACE):
        yield (
            "missing_" + field,
            False,
            case,
            {k: v for k, v in valid.items() if k != field},
        )

    # No current evidence exists for this different question. A correct refusal
    # still requires an observed empty retrieval and a complete run.
    unknown = dict(
        case,
        question="Is Tulip Hall reserved?",
        target=None,
        answers=["No verified booking information is available."],
    )
    refusal = {"abstained": True, "text": unknown["answers"][0], "citations": []}
    empty = dict(valid, question=unknown["question"], hits=[], answer=refusal)
    yield "valid_abstention", True, unknown, empty
    yield (
        "false_decision_flag",
        False,
        unknown,
        dict(empty, answer=dict(refusal, abstained=False)),
    )
    yield (
        "cited_abstention",
        False,
        unknown,
        dict(empty, answer=dict(refusal, citations=["f1"])),
    )
    no_facts = dict(unknown, sources=case["sources"][-1:], facts=[])
    yield (
        "valid_no_facts",
        True,
        no_facts,
        dict(empty, writes=valid["writes"][-1:], facts=[], index=[]),
    )
    yield "unnecessary_abstention", False, case, dict(valid, answer=refusal)
    yield "unsupported_answer", False, unknown, dict(empty, answer=valid["answer"])
    yield "spurious_hit", False, unknown, dict(empty, hits=valid["hits"])
    yield (
        "unobserved_empty",
        False,
        unknown,
        {k: v for k, v in empty.items() if k != "hits"},
    )


def memory_challenge(
    grader: Callable[[dict, dict], bool] | None = None,
) -> dict[str, Any]:
    """Challenge a grader with independent synthetic controls, without exposing labels.

    The default exercises audit_memory itself. Exceptions and non-boolean output
    always fail the control, even if a rejection would have been correct.
    """
    cases = {}
    for name, expected, case, trace in _trials():
        if grader is None:
            observed = audit_memory(case, trace)["passed"]
        else:
            try:
                result = grader(deepcopy(case), deepcopy(trace))
                observed = result if type(result) is bool else None
            except Exception:
                observed = None
        cases[name] = {
            "expected": expected,
            "observed": observed,
            "matched": observed is expected,
        }
    failures = [name for name, row in cases.items() if not row["matched"]]
    return {
        "synthetic": True,
        "reproduced": not failures,
        "passed": len(cases) - len(failures),
        "total": len(cases),
        "failures": failures,
        "cases": cases,
    }
