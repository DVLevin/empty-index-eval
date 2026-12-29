"""Deterministic checks on a fictional shop's returns policy. Requires FTS5."""

import re
import sqlite3
from contextlib import closing

from empty_index_eval import Trial, audit

POLICY = "returns-policy"
CURRENT_REVISION = 2  # The shop's catalog defines this independently of search.
FACT = "You can return a jacket within 30 days."
ANSWER = re.compile(r"\b30 days\b")
QUERY = '"return" AND "jacket"'


def retrieve(trial: Trial) -> tuple[str, int, str] | None:
    """Create and discard a separate in-memory search index for every trial."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(
            "CREATE VIRTUAL TABLE docs USING fts5(source UNINDEXED, revision UNINDEXED, body)"
        )
        if trial.source != "empty":
            source = "draft-returns-policy" if trial.source == "decoy" else POLICY
            revision = 1 if trial.source == "outdated" else CURRENT_REVISION
            db.execute("INSERT INTO docs VALUES (?, ?, ?)", (source, revision, FACT))
        return db.execute(
            "SELECT source, revision, body FROM docs WHERE docs MATCH ? ORDER BY rank LIMIT 1",
            (QUERY,),
        ).fetchone()


def measure(trial: Trial, rule: str) -> int:
    history = FACT if trial.stale_history else ""
    source, revision, body = retrieve(trial) or (None, None, "")
    if rule == "Full context":
        return int(ANSWER.search(history + "\n" + body) is not None)
    has_answer = ANSWER.search(body) is not None
    if rule == "Hit text only":
        return int(has_answer)
    trusted = source == POLICY and has_answer
    if rule == "Trusted source":
        return int(trusted)
    if rule == "Current revision":
        return int(trusted and revision == CURRENT_REVISION)
    raise ValueError(rule)


def show(*rules: str, check_revision: bool = False) -> None:
    for rule in rules:
        checks = audit(
            lambda trial: measure(trial, rule),
            full_score=1,
            check_revision=check_revision,
        )
        failed = [check for check in checks if not check.passed]
        print(f"{rule:<16} {len(checks) - len(failed)}/{len(checks)} checks passed")
        for check in failed:
            print("  ", check)
        if rule == rules[-1] and failed:
            raise SystemExit(1)


def main() -> None:
    print("How long do I have to return a jacket?")
    print("30 days. Only the current returns policy counts as proof.")
    print("The draft and old chat contain the same sentence.")
    print("Five deterministic checks for a fictional shop.\n")
    show("Full context", "Hit text only", "Trusted source")
    print("\nAdd a sixth check. Revision 1 has the same ID and still says 30 days.")
    print(f"The shop's catalog requires revision {CURRENT_REVISION}.\n")
    show("Trusted source", "Current revision", check_revision=True)


if __name__ == "__main__":
    try:
        main()
    except sqlite3.OperationalError as error:
        if "no such module: fts5" not in str(error):
            raise
        raise SystemExit("Use Python linked to SQLite with FTS5 enabled.") from error
