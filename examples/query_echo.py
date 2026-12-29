"""Reproduce the query-echo case study with a fictional trail guide collection.

Run from the checkout with python3 -m examples.query_echo. Standard library only.
This models the mechanism. It contains no original runner, documents or queries.
"""

import re
from dataclasses import dataclass

from empty_index_eval import Trial, audit


@dataclass(frozen=True)
class Request:
    query: str
    expected: str
    source: str


@dataclass(frozen=True)
class Hit:
    body: str
    source: str
    revision: int


# Freeze the test plan separately from the returned documents. Seven queries
# contain a complete lookup key. One contains the first five characters only.
PLAN = (
    Request("Find the Juniper trail guide", "Juniper", "trail-1"),
    Request("Map of Cedar Pass", "Cedar Pass", "trail-2"),
    Request("Locate Amber Ridge", "Amber Ridge", "trail-3"),
    Request("Show the Snowdrop path", "Snowdrop", "trail-4"),
    Request("Where is Fox Run?", "Fox Run", "trail-5"),
    Request("Get the Pebble Lake map", "Pebble Lake", "trail-6"),
    Request("Look up Clover Field", "Clover Field", "trail-7"),
    Request("Which North entrance is open?", "North Gate", "access"),
    Request("What is the shuttle fare?", "8.20", "shuttle"),
    Request("What is the daily permit limit?", "250", "permit"),
)
GUIDES = (
    Hit("Juniper trail starts here.", "trail-1", 2),
    Hit("Cedar Pass map and waypoints.", "trail-2", 2),
    Hit("Amber Ridge lies east of the river.", "trail-3", 2),
    Hit("Snowdrop path through the woods.", "trail-4", 2),
    Hit("Fox Run begins at the bridge.", "trail-5", 2),
    Hit("Pebble Lake map, summer edition.", "trail-6", 2),
    Hit("Clover Field is next to the creek.", "trail-7", 2),
    Hit("North Gate is open.", "access", 2),
    Hit("Shuttle fare is 8.20 credits.", "shuttle", 2),
    Hit("Permits are limited to 250 per day.", "permit", 2),
)
FULL = 2 * len(PLAN)
STATUS = "Queue 8/20, payload 2500 bytes"
CURRENT = 2


def hits_for(condition, guide):
    if condition in ("empty", "noisy"):
        return []
    if condition == "unrelated":
        return [Hit("A picnic area.", "other", 2)] * 5
    if condition == "decoy":
        return [Hit(guide.body, "draft", guide.revision)]
    if condition == "outdated":
        return [Hit(guide.body, guide.source, 1)]
    if condition == "correct":
        return [guide]
    raise ValueError("Unknown fixture")


def console_score(item, hits, diagnostic="", *, echo=True):
    """Deliberately flawed. Credit matches anywhere in the displayed text."""
    title = "Results for" if hits else "No results for"
    header = f"{title}: {item.query if echo else ''}"
    text = "\n".join([diagnostic, header, *(h.body for h in hits)])
    if re.search(item.expected, text, re.IGNORECASE):
        return 2
    return int(bool(re.search(item.expected[:5], text, re.IGNORECASE)))


def record_score(item, hits):
    """Score only the current document for that request, with a literal key."""
    literal = re.compile(r"(?<!\w)" + re.escape(item.expected) + r"(?!\w)", re.I)
    return (
        2
        if any(
            h.source == item.source and h.revision == CURRENT and literal.search(h.body)
            for h in hits
        )
        else 0
    )


def score(condition, method):
    total = 0
    for item, guide in zip(PLAN, GUIDES, strict=True):
        hits = hits_for(condition, guide)
        if method == "records":
            total += record_score(item, hits)
        elif method in ("console", "masked"):
            diagnostic = STATUS if condition == "noisy" else ""
            total += console_score(item, hits, diagnostic, echo=method == "console")
        else:
            raise ValueError("Unknown scoring method")
    return total


def controls(method):
    # The search command is stateless. Only report the four fresh cases.
    def measure(t: Trial):
        if t.stale_history:
            return float("nan")
        return score(t.source, method)

    return {
        check.trial.source: check
        for check in audit(measure, full_score=FULL, check_revision=True)
        if not check.trial.stale_history
    }


def main():
    methods = ("console", "masked", "records")
    runs = {method: controls(method) for method in methods}
    print("Synthetic trail guides · points out of 20")
    print(f"{'Input':<24}  Console   Masked  Records")
    for condition, title in (
        ("empty", "Zero hits"),
        ("unrelated", "Five irrelevant hits"),
        ("noisy", "Zero hits + diagnostic"),
        ("decoy", "Draft"),
        ("outdated", "Old revision"),
        ("correct", "Approved current hit"),
    ):
        points = [
            runs[m][condition].actual if condition in runs[m] else score(condition, m)
            for m in methods
        ]
        print(f"{title:<24}" + "".join(f"{n:9}" for n in points))

    print("Failed fresh retrieval controls")
    for method, results in runs.items():
        failures = [k for k, check in results.items() if not check.passed]
        print(f"  {method:<9} {', '.join(failures) or 'none'}")
    if any(not c.passed for c in runs["records"].values()):
        raise SystemExit("Record scorer failed a control")


if __name__ == "__main__":
    main()
