"""Check a directed answer path against a reviewed, revisioned set of facts."""

from collections.abc import Callable
from copy import deepcopy
from typing import NamedTuple


class _Edge(NamedTuple):
    subject: str
    relation: str
    object: str
    source: str
    revision: str


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _edge(value: object) -> _Edge:
    if (
        not isinstance(value, dict)
        or value.keys() != set(_Edge._fields)
        or not all(map(_text, value.values()))
    ):
        raise ValueError(
            "Each edge needs subject, relation, object, source and revision."
        )
    return _Edge(**value)


def _reference(case: dict) -> tuple[set[_Edge], set[str]]:
    """Compute possible endpoints only from current, independently supplied facts."""
    fields = {"nodes", "start", "relations", "revisions", "edges"}
    if not isinstance(case, dict) or not fields.issubset(case):
        raise ValueError("A case needs nodes, start, relations, revisions and edges.")
    nodes, revisions = case["nodes"], case["revisions"]
    for field in (nodes, revisions):
        if not isinstance(field, dict) or not all(
            _text(k) and _text(v) for k, v in field.items()
        ):
            raise ValueError(
                "Node labels and source revisions need nonempty string keys and values."
            )
    if not _text(case["start"]) or case["start"] not in nodes:
        raise ValueError("The start must be a known node ID.")
    relations = case["relations"]
    if (
        not isinstance(relations, list)
        or len(relations) < 2
        or not all(map(_text, relations))
    ):
        raise ValueError("Supply at least two directed relation names in order.")
    if not isinstance(case["edges"], list):
        raise ValueError("Supply a list of reviewed edges, possibly empty.")

    current = set()
    for item in case["edges"]:
        edge = _edge(item)
        if edge.subject not in nodes or edge.object not in nodes:
            raise ValueError("Reference edges must use known node IDs.")
        if edge.source not in revisions:
            raise ValueError("Each cited source needs a current revision.")
        if revisions[edge.source] == edge.revision:
            current.add(edge)

    endpoints = {case["start"]}
    for relation in relations:
        endpoints = {
            e.object
            for e in current
            if e.subject in endpoints and e.relation == relation
        }
    return current, endpoints


def grade_chain(case: dict, answer: dict) -> dict:
    """Check a single-answer question. Invalid references raise, invalid answers fail.

    A complete path must resolve to one unique endpoint. Multiple routes to that
    same endpoint are allowed. A missing or ambiguous endpoint requires explicit
    abstention. Display names never identify nodes.
    """
    current, endpoints = _reference(case)
    abstain = len(endpoints) != 1

    def result(passed: bool, reason: str) -> dict:
        return {"passed": passed, "reason": reason, "expected_abstention": abstain}

    if (
        not isinstance(answer, dict)
        or answer.keys() != {"answer", "chain"}
        or not isinstance(answer["chain"], list)
    ):
        return result(False, "invalid_answer")
    target, chain = answer["answer"], answer["chain"]
    if abstain:
        if target is not None or chain:
            return result(False, "abstention_required")
        return result(True, "ambiguous" if endpoints else "missing_link")
    if target is None:
        return result(False, "unnecessary_abstention")
    if not _text(target) or target not in endpoints:
        return result(False, "wrong_endpoint")
    if len(chain) != len(case["relations"]):
        return result(False, "wrong_length")

    cursor = case["start"]
    for item, relation in zip(chain, case["relations"]):
        try:
            edge = _edge(item)
        except ValueError:
            return result(False, "incomplete_edge")
        if edge.subject != cursor:
            return result(False, "disconnected_or_reversed")
        if edge.relation != relation:
            return result(False, "wrong_relation")
        if edge.source not in case["revisions"]:
            return result(False, "unknown_source")
        if edge.revision != case["revisions"][edge.source]:
            return result(False, "stale_revision")
        if edge not in current:
            return result(False, "unsupported_edge")
        cursor = edge.object
    if cursor != target:
        return result(False, "wrong_endpoint")
    return result(True, "supported")


def _probes():
    """Fictional registry for 'Who owns the project that uses the delayed part?'"""
    first = _Edge("part-1", "used_by", "project-1", "parts", "b")._asdict()
    second = _Edge("project-1", "owned_by", "person-1", "roles", "2")._asdict()
    former = second | {"object": "person-2", "revision": "1"}
    namesake = second | {"object": "person-3"}
    other = first | {"subject": "part-2", "object": "project-2"}
    other_owner = second | {"subject": "project-2"}
    alternative = second | {"relation": "reviewed_by"}
    reversed_link = second | {"subject": "person-1", "object": "project-1"}
    case = {
        "question": "Who owns the project that uses the delayed part?",
        "nodes": {
            "part-1": "Delayed part",
            "part-2": "Spare part",
            "project-1": "Aurora",
            "project-2": "Aurora",
            "person-1": "Sam River",
            "person-2": "Toni Vale",
            "person-3": "Sam River",
        },
        "start": "part-1",
        "relations": ["used_by", "owned_by"],
        "revisions": {"parts": "b", "roles": "2"},
        "edges": [first, second, former, other, other_owner, alternative],
    }

    def claim(*path, target="person-1"):
        return {"answer": target, "chain": list(path)}

    good = claim(first, second)
    decline = claim(target=None)
    yield "current_path", case, good, True
    yield "unnecessary_abstention", case, decline, False
    yield "namesake", case, claim(first, second, target="person-3"), False
    yield "label_only", case, claim(first, second, target="Sam River"), False
    yield "right_answer_wrong_start", case, claim(other, other_owner), False
    yield "right_answer_disconnected", case, claim(first, other_owner), False
    yield "right_answer_wrong_relation", case, claim(first, alternative), False
    yield "reversed_link", case, claim(first, reversed_link), False
    yield "unsupported_link", case, claim(first, namesake), False
    yield "skipped_link", case, claim(second), False
    yield "missing_citation", case, claim(first, second | {"source": ""}), False
    yield (
        "misattributed_link",
        case,
        claim(first, second | {"source": "parts", "revision": "b"}),
        False,
    )
    yield "missing_revision", case, claim(first | {"revision": ""}, second), False
    yield "stale_citation", case, claim(first, second | {"revision": "1"}), False
    old = claim(first, former, target="person-2")
    yield "former_owner", case, old, False
    previous = case | {"revisions": {"parts": "b", "roles": "1"}}
    yield "previous_snapshot", previous, old, True
    yield "new_owner_too_early", previous, good, False

    for name, edges in (
        ("missing", [first]),
        ("reversed", [first, reversed_link]),
        ("stale_only", [first, former]),
        ("ambiguous", [first, second, namesake]),
    ):
        variant = case | {"edges": edges}
        yield name + "_abstain", variant, decline, True
        yield name + "_guess", variant, good, False


def graph_example() -> dict:
    """Return a fresh JSON-ready case and a separate, fully supported response."""
    _, case, answer, _ = next(_probes())
    return {"case": case, "answer": deepcopy(answer)}


def graph_controls(grader: Callable[[dict, dict], dict] = grade_chain) -> list[dict]:
    """Exercise a grader against fixed positive examples and counterexamples."""
    results = []
    for name, case, answer, expected in _probes():
        verdict = grader(deepcopy(case), deepcopy(answer))
        if not isinstance(verdict, dict) or not isinstance(verdict.get("passed"), bool):
            raise ValueError("A graph grader must return a Boolean 'passed' field.")
        actual = verdict["passed"]
        results.append(
            {
                "name": name,
                "passed": actual == expected,
                "expected": expected,
                "actual": actual,
                "reason": verdict.get("reason", ""),
            }
        )
    return results
