"""Public API tests that also run against an isolated wheel installation."""

import unittest

from empty_index_eval import Check, Trial, assert_retrieval, audit


class LibraryTests(unittest.TestCase):
    def test_audit_measures_each_condition_once(self):
        seen = []

        def measure(trial):
            seen.append(trial)
            return 0.5 if trial.source == "correct" else 0

        checks = audit(measure, full_score=0.5)
        self.assertEqual(
            seen,
            [
                Trial("empty", False),
                Trial("empty", True),
                Trial("decoy", False),
                Trial("correct", False),
                Trial("correct", True),
            ],
        )
        self.assertEqual([c.trial for c in checks], seen)
        self.assertEqual([c.expected for c in checks], [0, 0, 0, 0.5, 0.5])
        for check in checks:
            self.assertIsInstance(check, Check)
            self.assertTrue(check.passed)

    def test_assertion_accepts_a_passing_scorer(self):
        assert_retrieval(lambda t: int(t.source == "correct"), full_score=1)

    def test_revision_check_exposes_id_only_scoring_when_requested(self):
        def id_only(trial):
            return int(trial.source in {"correct", "outdated"})

        assert_retrieval(id_only, full_score=1)
        checks = audit(id_only, full_score=1, check_revision=True)
        self.assertEqual(len(checks), 6)
        self.assertEqual(checks[-1].trial, Trial("outdated", False))
        self.assertEqual(checks[-1].expected, 0)
        with self.assertRaises(AssertionError) as raised:
            assert_retrieval(id_only, full_score=1, check_revision=True)
        self.assertIn("1 of 6", str(raised.exception))
        self.assertIn("outdated index, fresh history", str(raised.exception))

    def test_assertion_lists_both_leaks_and_omits_passes(self):
        def leaky(trial):
            return 2 if trial.stale_history or trial.source != "empty" else 0

        with self.assertRaises(AssertionError) as raised:
            assert_retrieval(leaky, full_score=2)

        message = str(raised.exception)
        self.assertIn("2 of 5", message)
        self.assertIn("empty index, stale history", message)
        self.assertIn("decoy index, fresh history", message)
        self.assertIn("2 (expected 0)", message)
        self.assertIn("source ID", message)
        self.assertNotIn("PASS", message)

    def test_nonfinite_scores_and_near_misses_fail_without_rounding(self):
        for value in (float("nan"), float("inf"), 0.99999999):
            with self.subTest(value=value):
                check = Check(Trial("correct", False), value, 1, "Inspect score.")
                self.assertFalse(check.passed)
                self.assertIn(f"{value} (expected 1)", str(check))

    def test_pipeline_errors_propagate(self):
        def broken(trial):
            raise RuntimeError("index unavailable")

        with self.assertRaisesRegex(RuntimeError, "index unavailable"):
            assert_retrieval(broken, full_score=1)


if __name__ == "__main__":
    unittest.main()
