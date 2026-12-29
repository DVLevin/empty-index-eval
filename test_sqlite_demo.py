import io
import sqlite3
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from empty_index_eval import Trial, audit
from sqlite_demo import FACT, POLICY, main, measure, retrieve


class SQLiteDemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            retrieve(Trial("empty", False))
        except sqlite3.OperationalError as error:
            if "no such module: fts5" not in str(error):
                raise
            raise unittest.SkipTest("SQLite FTS5 unavailable") from error

    def test_runs_are_isolated_and_the_draft_has_identical_text(self):
        self.assertEqual(retrieve(Trial("correct", False)), (POLICY, 2, FACT))
        self.assertIsNone(retrieve(Trial("empty", True)))
        self.assertEqual(
            retrieve(Trial("decoy", False)), ("draft-returns-policy", 2, FACT)
        )
        self.assertIsNone(retrieve(Trial("empty", False)))

    def test_each_rule_fails_exactly_the_expected_checks(self):
        history = Trial("empty", True)
        draft = Trial("decoy", False)
        for rule, expected in [
            ("Full context", [history, draft]),
            ("Hit text only", [draft]),
            ("Trusted source", []),
        ]:
            with self.subTest(rule=rule):
                checks = audit(lambda trial: measure(trial, rule), full_score=1)
                self.assertEqual(len(checks), 5)
                self.assertCountEqual(
                    [c.trial for c in checks if not c.passed], expected
                )

    def test_old_revision_keeps_the_same_id_and_answer(self):
        old = Trial("outdated", False)
        self.assertEqual(retrieve(old), (POLICY, 1, FACT))
        for rule, expected in [("Trusted source", [old]), ("Current revision", [])]:
            with self.subTest(rule=rule):
                checks = audit(
                    lambda trial: measure(trial, rule),
                    full_score=1,
                    check_revision=True,
                )
                self.assertEqual(len(checks), 6)
                self.assertEqual([c.trial for c in checks if not c.passed], expected)

    def test_trusted_source_still_needs_the_expected_answer(self):
        with patch("sqlite_demo.FACT", "You can return a jacket within 130 days."):
            self.assertEqual(measure(Trial("correct", False), "Trusted source"), 0)

    def test_cli_shows_the_progression_and_names_the_failures(self):
        with redirect_stdout(io.StringIO()) as output:
            main()
        text = output.getvalue()
        for passed in (3, 4, 5):
            self.assertIn(f"{passed}/5 checks passed", text)
        for passed in (5, 6):
            self.assertIn(f"{passed}/6 checks passed", text)
        self.assertEqual(text.count("FAIL  empty index, stale history"), 1)
        self.assertEqual(text.count("FAIL  decoy index, fresh history"), 2)


if __name__ == "__main__":
    unittest.main()
