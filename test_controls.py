import subprocess
import sys
import unittest
from pathlib import Path

from controls import Trial, audit


class ContractTests(unittest.TestCase):
    def test_a_zero_only_scorer_fails_both_positive_controls(self):
        checks = audit(lambda trial: 0, full_score=1)
        self.assertEqual(
            [c.trial for c in checks if not c.passed],
            [Trial("correct", False), Trial("correct", True)],
        )

    def test_history_can_hide_a_correct_result(self):
        def probe(trial):
            return float(trial.source == "correct" and not trial.stale_history)

        checks = audit(probe, full_score=1)
        self.assertEqual(
            [c.trial for c in checks if not c.passed], [Trial("correct", True)]
        )

    def test_invalid_full_score_cannot_disable_the_gate(self):
        for score in [0, -1, float("nan"), float("inf")]:
            with self.subTest(score=score), self.assertRaises(ValueError):
                audit(lambda trial: 0, full_score=score)

    def test_cli_rejects_leaks_and_accepts_the_fix(self):
        for grader, code in [("context", 1), ("evidence", 0)]:
            with self.subTest(grader=grader):
                run = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        str(Path(__file__).with_name("gate.py")),
                        "--grader",
                        grader,
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(run.returncode, code, run.stderr)
                if grader == "context":
                    self.assertIn("FAIL  empty index, stale history", run.stdout)
                    self.assertIn("FAIL  decoy index, fresh history", run.stdout)
                    self.assertEqual(run.stdout.count("FAIL"), 2)
                else:
                    self.assertEqual(run.stdout.count("PASS"), 5)
