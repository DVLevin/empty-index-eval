"""Executable acceptance criteria for the anonymized search-grader study."""

import unittest
from collections import Counter

from examples.query_echo import (
    GUIDES,
    PLAN,
    Hit,
    console_score,
    controls,
    record_score,
    score,
)


class QueryEchoTest(unittest.TestCase):
    def test_title_alone_changes_the_release_decision(self):
        points = Counter(console_score(item, []) for item in PLAN)
        self.assertEqual(points, {2: 7, 1: 1, 0: 2})
        for item in PLAN:
            self.assertEqual(console_score(item, [], echo=False), 0)
        self.assertLess(score("empty", "masked"), 14)
        self.assertGreaterEqual(score("empty", "console"), 14)
        self.assertEqual(score("correct", "masked"), score("correct", "console"))

    def test_each_control_has_the_expected_outcome(self):
        for method, failures in (
            ("console", {"empty", "decoy", "outdated"}),
            ("masked", {"decoy", "outdated"}),
            ("records", set()),
        ):
            results = controls(method)
            self.assertEqual(set(results), {"empty", "decoy", "outdated", "correct"})
            self.assertEqual({k for k, r in results.items() if not r.passed}, failures)

    def test_all_published_scores(self):
        for condition, expected in {
            "empty": (15, 0, 0),
            "noisy": (19, 4, 0),
            "unrelated": (15, 0, 0),
            "correct": (20, 20, 20),
            "decoy": (20, 20, 0),
            "outdated": (20, 20, 0),
        }.items():
            with self.subTest(condition=condition):
                self.assertEqual(
                    tuple(
                        score(condition, m) for m in ("console", "masked", "records")
                    ),
                    expected,
                )

    def test_literal_keys_within_the_right_source(self):
        for req, noise in ((PLAN[8], "8/20"), (PLAN[9], "2500")):
            hit = Hit(noise, req.source, 2)
            self.assertEqual(console_score(req, [hit], echo=False), 2)
            self.assertEqual(record_score(req, [hit]), 0)

    def test_fifth_hit_survives_long_distractors_and_wrong_source_gets_no_credit(self):
        for req, hit in zip(PLAN, GUIDES, strict=True):
            distraction = Hit("no match\n" * 50, "other", 2)
            self.assertEqual(record_score(req, [distraction] * 4 + [hit]), 2)
            self.assertEqual(
                record_score(
                    req, [Hit("unrelated", req.source, 2), Hit(hit.body, "wrong", 2)]
                ),
                0,
            )
