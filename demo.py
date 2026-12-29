"""Reproduce an eval that passed with an empty index. Python 3.10+, offline."""

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from fixtures import QUESTIONS, SCHEDULE, Document, Question

Index = tuple[Document, ...]


def tokens(text: str) -> set[str]:
    return set(re.findall(r"\d{2}:\d{2}|[a-z0-9]+", text.lower()))


def retrieve(prompt: str, index: Index) -> Document | None:
    """Top one by word overlap. Abstain on ties or zero overlap."""
    query = tokens(prompt)
    scores = [len(query & tokens(doc.text)) for doc in index]
    best = max(scores, default=0)
    if not best or scores.count(best) != 1:
        return None
    return index[scores.index(best)]


def points(question: Question, text: str) -> int:
    words = tokens(text)
    return sum(value.lower() in words for value in (question.room, question.time))


def leaky_score(question: Question, hit: Document | None, history: str) -> int:
    """Bug: grade the whole context the generator would see."""
    return points(question, history + "\n" + (hit.text if hit else ""))


def evidence_score(question: Question, hit: Document | None, index: Index) -> int:
    """Grade only a returned document from this index with the expected ID."""
    if hit is None or hit.id != question.source_id or hit not in index:
        return 0
    return points(question, hit.text)


@dataclass(frozen=True)
class Result:
    scenario: str
    documents: int
    returned: int
    leaky: int
    evidence: int
    possible: int


def evaluate(scenario: str, index: Index, state: Path) -> Result:
    log = state / "recent.txt"
    history = log.read_text(encoding="utf-8") if log.exists() else ""
    return score_run(scenario, index, history)


def score_run(scenario: str, index: Index, history: str) -> Result:
    """Use one retrieval pass so both graders see identical search results."""
    returned = leaky = evidence = 0
    for question in QUESTIONS:
        hit = retrieve(question.prompt, index)
        returned += hit is not None
        leaky += leaky_score(question, hit, history)
        evidence += evidence_score(question, hit, index)
    return Result(scenario, len(index), returned, leaky, evidence, 2 * len(QUESTIONS))


def run() -> list[Result]:
    with TemporaryDirectory() as shared, TemporaryDirectory() as fresh:
        # A previous ingestion left recent messages on disk. Clearing the
        # search index alone never touched this separate piece of state.
        stale = Path(shared)
        recent = "\n".join(doc.text for doc in SCHEDULE)
        (stale / "recent.txt").write_text(recent, encoding="utf-8")
        clean = Path(fresh)
        return [
            evaluate("Empty + stale history", (), stale),
            evaluate("Empty + fresh state", (), clean),
            evaluate("Half + stale history", SCHEDULE[:5], stale),
            evaluate("Full + fresh state", SCHEDULE, clean),
        ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json", action="store_true", help="emit machine-readable scores"
    )
    args = parser.parse_args()
    results = run()
    if args.json:
        print(json.dumps([asdict(result) for result in results], indent=2))
        return

    print(f"{'Scenario':<24} {'Docs':>4} {'Returned':>9} {'Leaky':>8} {'Evidence':>9}")
    for r in results:
        leaky = f"{r.leaky}/{r.possible}"
        evidence = f"{r.evidence}/{r.possible}"
        print(
            f"{r.scenario:<24} {r.documents:>4} {r.returned:>9} {leaky:>8} {evidence:>9}"
        )


if __name__ == "__main__":
    main()
