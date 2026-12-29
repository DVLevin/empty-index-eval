import json
import unittest
from empty_index_eval.suite import audit_suite, audit_verdicts


class SuiteTests(unittest.TestCase):
    def test_alignment_and_order(self):
        plan = {"first": True, "second": False}
        reverse = {"second": False, "first": True}
        result = audit_verdicts({"plan": plan, "verdicts": reverse})
        self.assertTrue(result["passed"])
        self.assertEqual(result["matched"], 2)

    def test_unknown_is_not_correct_rejection(self):
        for obs, problem in [
            ({}, "missing"),
            ({"k": None}, "unknown"),
            ({"k": 0}, "error"),
            ({"k": "false"}, "error"),
        ]:
            result = audit_suite({"k": False}, obs, lambda v: v)
            self.assertEqual(result["status"], "inconclusive")
            self.assertEqual(result[problem], 1)
        self.assertEqual(
            audit_suite({"k": False}, {"k": "x"}, lambda _: None)["unknown"], 1
        )

    def test_no_private_payloads(self):
        def grader(value):
            if value == "private":
                raise ValueError("private")
            return value

        result = audit_suite(
            {"private": False, "x": False, "y": True, "z": False},
            {"private": "private", "y": False, "x": True},
            grader,
        )
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(
            [r["reason"] for r in result["problems"]],
            ["error", "false_accept", "false_reject", "missing"],
        )
        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["matched"], 0)

    def test_malformed(self):
        for args in [
            ({}, {}),
            ({"a": 1}, {}),
            ({"x": True}, {"a": True}),
            ({" x": True}, {}),
            ({"x": True}, []),
        ]:
            with self.assertRaises(ValueError):
                audit_suite(*args, lambda value: value)

    def test_callback_never_gets_key_or_expected(self):
        plan = {"a": False, "b": True}
        seen = []

        def action(item):
            seen.append(item)
            plan.clear()
            return item == "confirmed"

        self.assertTrue(
            audit_suite(plan, {"a": "no", "b": "confirmed"}, action)["passed"]
        )
        self.assertEqual(seen, ["no", "confirmed"])


class FieldCases(unittest.TestCase):
    def test_examples(self):
        from examples.field_cases import run

        result = run()
        self.assertEqual(
            [result[k] for k in ("passages", "exact", "supported")], [9, 2, 6]
        )
        self.assertEqual(result["retrieval_as_answer"]["false_accept"], 3)
        self.assertEqual(result["exact_as_answer"]["false_reject"], 4)
        self.assertEqual(result["anywhere_in_url"]["false_accept"], 3)
        self.assertEqual(result["hostname"]["matched"], 5)
