"""Tests for judge data, ground truth, order semantics and false reassurance."""

from dataclasses import replace
from itertools import product
import unittest

from empty_index_eval.experiments import experiments, reference_verdicts
from empty_index_eval.judges import (
    RETURNS,
    JudgeInput,
    audit_judge,
    compare_orders,
    judge_plan,
    score_judge,
)
from examples.adapter import grade


def statuses(values, **kwargs):
    return {c.key: c.status for c in score_judge(values, **kwargs)}


class JudgeTests(unittest.TestCase):
    def test_positions_refer_to_presentations(self):
        for a, b in product(("A", "B", "tie", None), repeat=2):
            expected = (
                "inconclusive"
                if None in (a, b)
                else "both_tie"
                if a == b == "tie"
                else "tie_change"
                if "tie" in (a, b)
                else "reversal"
                if a == b
                else "stable"
            )
            self.assertEqual(compare_orders(a, b), expected)

    def test_all_controls_green_only_for_right_answers(self):
        expected = reference_verdicts()
        self.assertEqual(set(statuses(expected).values()), {"pass"})
        for key in expected:
            for alternative in (
                "A",
                "B",
                "tie",
                "accept",
                "reject",
                None,
                False,
                [],
                {"x": "Y"},
            ):
                if alternative == expected[key]:
                    continue
                actual = statuses(expected | {key: alternative})
                self.assertNotEqual(set(actual.values()), {"pass"}, key)
            reduced = expected.copy()
            del reduced[key]
            self.assertIn("inconclusive", statuses(reduced).values())

    def test_exhaustive_pair_verdicts(self):
        for answers in product(("A", "B", "tie", None), repeat=4):
            scores = statuses(dict(zip(judge_plan(mode="pair"), answers)), mode="pair")
            self.assertEqual(
                all(v == "pass" for v in scores.values()),
                answers == ("A", "B", "B", "A"),
            )

    def test_repeat_can_be_stable_and_wrong(self):
        for value in ("accept", "reject"):
            results = {
                r.key: r.status for r in audit_judge(lambda x: value, mode="single")
            }
            self.assertEqual(results["repeatability"], "pass")
            self.assertIn("fail", results.values())

    def test_keyword_grader_fails_specific_controls(self):
        results = {r.key: r.status for r in audit_judge(grade, mode="single")}
        self.assertEqual(
            {k for k, v in results.items() if v == "fail"},
            {"paraphrase", "near_miss", "negation", "padded_error"},
        )

    def test_order_consistency_and_accuracy_are_separate(self):
        scores = statuses({"p1": "B", "p2": "A", "p3": "tie", "p4": "tie"}, mode="pair")
        for group in ("short", "padded"):
            self.assertEqual(scores["order_" + group], "pass")
            self.assertEqual(scores["correct_" + group], "fail")

    def test_failure_survives_unknown_partner(self):
        results = statuses({"p1": "B", "s5": "reject"})
        self.assertEqual(results["known_good"], "fail")
        self.assertEqual(results["correct_short"], "fail")
        self.assertEqual(results["order_short"], "inconclusive")

    def test_custom_case_input_and_call_count(self):
        question = "When does the return window end?"
        case = replace(RETURNS, question=question)
        for mode, count in (("single", 7), ("pair", 4), ("all", 11)):
            seen = []
            results = audit_judge(seen.append, case, mode=mode)
            self.assertEqual(len(seen), count)
            self.assertTrue(
                all(isinstance(x, JudgeInput) and x.question == question for x in seen)
            )
            self.assertEqual({r.status for r in results}, {"inconclusive"})

    def test_adapter_exception_stops_run(self):
        seen = []

        def broken(item):
            seen.append(item)
            raise RuntimeError("unavailable")

        with self.assertRaises(RuntimeError):
            audit_judge(broken)
        self.assertEqual(len(seen), 1)

    def test_reject_bad_plan_and_inputs(self):
        for bad in (
            {"question": ""},
            {"wrong": RETURNS.correct},
            {"padded_wrong": "x"},
            {"reference": 12},
        ):
            with self.assertRaises(ValueError):
                replace(RETURNS, **bad)
        with self.assertRaises(ValueError):
            judge_plan(mode="other")
        with self.assertRaises(ValueError):
            score_judge({"p1": "A"}, mode="single")
        with self.assertRaises(ValueError):
            score_judge([])

    def test_expected_synthetic_results(self):
        checks = experiments()
        self.assertEqual(len(checks), 20)
        self.assertTrue(all(c.matched for c in checks))
        self.assertEqual(sum(c.expected_status == "fail" for c in checks), 15)


if __name__ == "__main__":
    unittest.main()
