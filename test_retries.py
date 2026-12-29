"""Replayed trial outcomes must preserve the plan and the original order."""

import unittest
from dataclasses import FrozenInstanceError
from itertools import product

from empty_index_eval.retries import RetryCheck, audit_retries


def batch(**changes):
    return {"planned": ["a", "b"], "runs": 3, "results": {}, **changes}


class RetryTests(unittest.TestCase):
    def test_best_of_three_can_hide_a_bad_first_try(self):
        results = {"a": [False, False, True], "b": [True, True, True]}
        checks = audit_retries(batch(results=results))
        self.assertEqual(
            [x.key for x in checks],
            ["coverage", "consistency", "retry_masking", "expected_outcome"],
        )
        self.assertEqual([x.status for x in checks], ["pass", "fail", "fail", "fail"])
        self.assertIn("1/2", checks[1].detail)
        self.assertEqual(checks[2].detail, "First try 1/2, any try 2/2, every try 1/2.")
        self.assertIn("4/6", checks[3].detail)
        self.assertIsInstance(checks[0], RetryCheck)
        with self.assertRaises(FrozenInstanceError):
            checks[0].status = "fail"

    def test_later_failure_can_hide_behind_a_good_first_try(self):
        checks = audit_retries(batch(planned=["a"], results={"a": [True, False, True]}))
        self.assertEqual(checks[2].status, "fail")
        self.assertEqual(checks[2].detail, "First try 1/1, any try 1/1, every try 0/1.")

    def test_consistently_wrong_is_stable_but_fails_the_expected_outcome(self):
        checks = audit_retries(batch(results={"a": [False] * 3, "b": [True] * 3}))
        self.assertEqual([x.status for x in checks], ["pass", "pass", "pass", "fail"])
        self.assertIn("Failed 3", checks[3].detail)

    def test_all_expected_outcomes_pass_without_case_ids(self):
        checks = audit_retries(
            batch(planned=["opaque"], results={"opaque": [True] * 3})
        )
        self.assertTrue(all(c.status == "pass" for c in checks))
        self.assertNotIn("opaque", repr(checks))

    def test_unrecorded_trials_never_disappear_from_the_denominator(self):
        for results in (
            {},
            {"a": []},
            {"a": [True] * 3},
            {"a": [True], "b": [True] * 3},
        ):
            checks = audit_retries(batch(results=results))
            self.assertTrue(all(c.status == "inconclusive" for c in checks))
            self.assertIn("/6", checks[0].detail)
            self.assertIn(f"Missing case rows {2 - len(results)}", checks[0].detail)

    def test_missing_first_try_does_not_promote_the_second(self):
        checks = audit_retries(
            batch(results={"a": [None, True, True], "b": [True] * 3})
        )
        self.assertEqual(
            checks[2].detail, "First try 1-2/2, any try 2/2, every try 1-2/2."
        )
        self.assertTrue(all(c.status == "inconclusive" for c in checks))

    def test_unknowns_do_not_erase_a_known_violation(self):
        checks = audit_retries(batch(results={"a": [True, False]}))
        self.assertEqual(
            [x.status for x in checks], ["inconclusive", "fail", "fail", "fail"]
        )
        self.assertIn("2/6", checks[0].detail)
        self.assertIn("Failed 1, unknown 4", checks[3].detail)

    def test_bounds_match_exhaustive_completions_of_two_cases_with_two_trials(self):
        for entries in product([True, False, None], repeat=4):
            rows = {"a": list(entries[:2]), "b": list(entries[2:])}
            mask = audit_retries(batch(runs=2, results=rows))[2]
            totals = []
            choices = [(True, False) if x is None else (x,) for x in entries]
            for completed in product(*choices):
                cases = completed[:2], completed[2:]
                totals.append(
                    tuple(
                        sum(rule(row) for row in cases)
                        for rule in (lambda r: r[0], any, all)
                    )
                )
            ranges = []
            for counts in zip(*totals):
                low, high = min(counts), max(counts)
                ranges.append(str(low) if low == high else f"{low}-{high}")
            first, best, every = ranges
            self.assertEqual(
                mask.detail,
                f"First try {first}/2, any try {best}/2, every try {every}/2.",
                entries,
            )

    def test_invalid_records_are_rejected_without_echoing_input(self):
        invalid = [
            None,
            [],
            {},
            {"planned": ["a"], "runs": 3},
            batch(opaque=True),
            batch(planned=["opaque", "opaque"]),
            batch(results={"opaque": []}),
            batch(results={"a": [True] * 4}),
            batch(results=[]),
            batch(results={"a": "opaque"}),
            batch(results={"a": None}),
        ]
        for runs in (True, False, 0, 1, -3, 3.0, "3", None, 2**53):
            invalid.append(batch(runs=runs))
        for planned in ([], "", "opaque", [" "], [1], [True], [[]], [None]):
            invalid.append(batch(planned=planned))
        for value in (0, 1, 0.0, float("nan"), "true", {}, []):
            invalid.append(batch(results={"a": [value]}))
        for data in invalid:
            with self.subTest(data=data), self.assertRaises(ValueError) as caught:
                audit_retries(data)
            self.assertNotIn("opaque", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
