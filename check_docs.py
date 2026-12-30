"""Check public links and example counts offline. Run from the repository root."""

import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from build_replay import snapshots
from empty_index_eval.timeline import (
    audit_timeline,
    timeline_challenge,
    timeline_example,
)

ROOT = Path(__file__).parent
SITE = ROOT / "docs"
REPO = "https://github.com/DVLevin/empty-index-eval/"
PAGES = "https://dvlevin.github.io/empty-index-eval/"


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            assert values["id"] not in self.ids, values["id"]
            self.ids.add(values["id"])
        for attr in ("src", "poster", "href"):
            if attr in values:
                link = values[attr]
                if tag != "a":
                    assert not urlsplit(link).netloc, link
                self.links.append(link)


def check_timeline():
    html = (SITE / "timeline.html").read_text(encoding="utf-8")
    page = Page()
    page.feed(html)
    for link in page.links:
        url = urlsplit(link)
        assert not url.netloc and not url.scheme
        if url.path:
            assert (SITE / url.path).is_file()
        elif url.fragment:
            assert url.fragment in page.ids

    match = re.search(
        r'<script type="application/json" id="snapshots">(.+?)</script>', html, re.S
    )
    assert match
    data = json.loads(match[1])
    example = timeline_example()
    assert len(data["steps"]) == 6
    for lost in (False, True):
        steps = data["steps"].copy()
        if lost:
            steps[1] = data["lost"]
            example["trace"][1]["active"].pop(0)
        audit = audit_timeline(**example)
        assert audit["matched"] == (5 if lost else 6)
        assert steps == [
            dict(plan=plan, trace=trace, verdict=verdict)
            for plan, trace, verdict in zip(
                example["plan"], example["trace"], audit["steps"], strict=True
            )
        ]

    def answer_only(plan, trace):
        if len(plan) != len(trace):
            return "inconclusive"
        return (
            "pass"
            if all(t["answer"]["text"] in p["answers"] for p, t in zip(plan, trace))
            else "fail"
        )

    broken = [
        r
        for r in timeline_challenge(answer_only)["cases"].values()
        if r["expected"] == "fail"
    ]
    assert len(broken) == 21 and sum(r["observed"] == "pass" for r in broken) == 20
    assert "20 of the 21" in " ".join(html.split())


def main():
    check_timeline()
    parser = Page()
    html = (SITE / "index.html").read_text(encoding="utf-8")
    parser.feed(html)
    text = " ".join(html.split())
    data = snapshots()
    assert data["summary"] in text
    assert data["loop"] == {"repeat_limit": [2, 4], "attempt_limit": [5, 10]}
    assert data["scores"]["stale"][0] == [20, 0]
    assert data["cases"]["outdated"]["scores"] == [1, 1, 1, 0]
    assert len(data["cases"]) == 8
    for name, pair in [("errors", (2, 0)), ("pilot", (1, 2)), ("reviews", (0, 3))]:
        rule = data["policies"][name]["rules"]["agree2"]
        assert (rule["wrong"], rule["review"]) == pair
    assert "782 of 4,796" in text
    assert [r["resolved"] for r in data["outcomes"]] == [18, 15, 14, 14, 12, 12, 12]
    for row in data["outcomes"]:
        assert row["reported"] == 19
        assert (
            sum(
                row[k]
                for k in ("resolved", "reopened", "refunded", "unresolved", "unknown")
            )
            == row["total"]
            == 20
        )
    assert "12/20 · 60%" in text
    links = [(SITE, link) for link in parser.links]
    for doc in ROOT.glob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
            links.append((ROOT, link))
    for base, raw in links:
        if raw.startswith(REPO + "blob/main/"):
            base, raw = ROOT, raw.removeprefix(REPO + "blob/main/")
        elif raw.startswith(PAGES):
            base, raw = SITE, raw.removeprefix(PAGES)
        url = urlsplit(raw)
        if url.scheme == "https":
            continue
        assert not url.netloc and not url.scheme, raw
        if not url.path:
            if url.fragment:
                assert url.fragment in parser.ids, raw
            continue
        target = base / url.path
        assert target.is_file(), raw
        if url.fragment and target.suffix == ".md":
            heads = re.findall(r"^#+ (.*?)$", target.read_text(encoding="utf-8"), re.M)
            assert url.fragment in [h.lower().replace(" ", "-") for h in heads], raw
    print(
        f"Checked {len(links)} references for local targets and verified demo fixtures."
    )


if __name__ == "__main__":
    main()
