"""Synthetic tests for the snapshot adapter. No downloads required."""

import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from examples.mt_bench import classify, replay, report


class PublishedOrderTests(unittest.TestCase):
    def test_stored_winners_are_identities(self):
        for one, other in (("model_1", "model_2"), ("model_2", "model_1")):
            self.assertEqual(classify(one, one), "stable")
            self.assertEqual(classify(one, other), "reversal")
            self.assertEqual(classify(one, "tie"), "tie_change")
            self.assertEqual(classify("tie", one), "tie_change")
        self.assertEqual(classify("tie", "tie"), "both_tie")
        self.assertEqual(classify("error", "tie"), "inconclusive")
        self.assertEqual(classify("model_1", "unknown"), "inconclusive")

    def test_ties_count_only_in_valid_denominator(self):
        result = report(Counter(stable=1, reversal=1, both_tie=2, tie_change=1, inconclusive=1))
        self.assertIn("2/5 (40.0%)", result)
        self.assertIn("1/2 (50.0%)", result)
        self.assertEqual(report(Counter(inconclusive=1)).count("undefined"), 2)

    def test_wrong_file_rejected_before_parsing(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "snapshot.jsonl"
            path.write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "pinned"):
                replay(path)


if __name__ == "__main__":
    unittest.main()
