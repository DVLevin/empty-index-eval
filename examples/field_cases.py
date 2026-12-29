"""Fictional museum desk. Run python3 -m examples.field_cases from a checkout."""

from urllib.parse import urlsplit
from empty_index_eval.suite import audit_suite

# Columns: approved passage, returned answer, reviewed as complete and supported.
# A missing passage is a retrieval miss. Declining to guess there is appropriate.
VISITS = (
    ("Closed on Monday", "Closed on Monday", True),
    ("Enter at Gate B", "Enter at Gate B", True),
    ("Admission is free", "There is no entry fee", True),
    ("Opens at noon", "Doors open at 12 pm", True),
    ("No flash photography", "Turn off your flash before taking photos", True),
    ("Lifts on all levels", "Every floor has lift access", True),
    ("Guide included", "Guide and lunch included", False),
    ("Bring ID and ticket", "Bring your ticket", False),
    ("Open Tue and Fri", "Open Tuesday", False),
    (None, "I cannot confirm this", False),
)

HOST = "museum.example"
SOURCES = {
    "official": "https://museum.example/visit",
    "branch": "https://art.museum.example/",
    "path": "https://guide.example/museum.example/",
    "query": "https://guide.example/?q=museum.example",
    "lookalike": "https://othermuseum.example/",
}
CITATIONS = {
    "official": True,
    "branch": True,
    "path": False,
    "query": False,
    "lookalike": False,
}


def official(url):
    """Match the host of these well-formed fixture URLs. No network access."""
    host = urlsplit(url).hostname or ""
    return host == HOST or host.endswith("." + HOST)


def run():
    expected = {str(i): valid for i, (_, _, valid) in enumerate(VISITS)}
    records = {str(i): (doc, reply) for i, (doc, reply, _) in enumerate(VISITS)}
    return {
        "passages": sum(doc is not None for doc, _ in records.values()),
        "exact": sum(doc == reply for doc, reply in records.values()),
        "supported": sum(expected.values()),
        "retrieval_as_answer": audit_suite(
            expected, records, lambda pair: pair[0] is not None
        ),
        "exact_as_answer": audit_suite(
            expected, records, lambda pair: pair[0] == pair[1]
        ),
        "anywhere_in_url": audit_suite(CITATIONS, SOURCES, lambda url: HOST in url),
        "hostname": audit_suite(CITATIONS, SOURCES, official),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(run(), indent=2))
