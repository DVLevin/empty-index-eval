"""Contract checks using a captured local Promptfoo 0.128.0 echo export."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

from empty_index_eval.policy import replay_policy
from empty_index_eval.promptfoo import import_promptfoo

SAMPLE = Path(__file__).parent / "examples" / "promptfoo"


class PromptfooTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((SAMPLE / "plan.json").read_text(encoding="utf-8"))
        self.export = json.loads((SAMPLE / "export.json").read_text(encoding="utf-8"))
        self.rows = self.export["results"]["results"]

    def read(self):
        return import_promptfoo(self.plan, self.export)

    def test_format_checks_all_pass_despite_wrong_decision(self):
        self.assertEqual(len(self.rows), 12)
        self.assertTrue(all(row["success"] for row in self.rows))
        self.rows.reverse()
        batch = self.read()
        self.assertEqual(
            batch["votes"],
            dict(
                eligible=[False, False, True],
                late=[False, True, True],
                duplicate=[True, False, False],
                unopened=[True] * 3,
            ),
        )
        self.assertEqual(batch["planned"], self.plan["planned"])
        self.assertEqual(replay_policy(batch)["wrong"], 1)

    def test_native_repeat_honors_index_and_case_groups(self):
        self.export["runtimeOptions"]["repeat"] = 3
        for row in self.rows:
            row["repeatIndex"] = row["vars"].pop("attempt") - 1
            row["testCase"]["vars"].pop("attempt")
            row["repeatGroupId"] = f"test-{row['testIdx'] // 3}-vars-0"
        self.rows.reverse()
        self.assertEqual(self.read()["votes"]["eligible"], [False, False, True])
        first = self.rows[0]
        for edit in [
            {"repeatIndex": False},
            {"repeatIndex": 3},
            {"repeatGroupId": "test-0-vars-0"},
            {"repeatGroupId": "other"},
            {"vars": dict(first["vars"], attempt=1)},
        ]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                self.rows[0] = dict(first, **edit)
                self.read()

    def test_swapped_attempts_cannot_silently_change_the_decision(self):
        self.rows[1]["vars"]["attempt"], self.rows[2]["vars"]["attempt"] = 3, 2
        with self.assertRaisesRegex(ValueError, "identifiers"):
            self.read()

    def test_source_case_metadata_conflicts_rejected(self):
        row = self.rows[0]
        for edit in [{"run_id": "old"}, {"case_id": "late"}, {"attempt": True}]:
            with (
                self.subTest(edit=edit),
                self.assertRaisesRegex(ValueError, "identifiers"),
            ):
                row["testCase"]["vars"] = dict(row["vars"], **edit)
                self.read()

    def test_summary_cache_hit_cannot_be_hidden_by_missing_row_flag(self):
        self.rows[0]["response"].pop("cached")
        self.export["results"]["prompts"][0]["metrics"]["testCacheHitCount"] = 1
        with self.assertRaisesRegex(ValueError, "cache hits"):
            self.read()

    def test_missing_cases_and_failed_slots_keep_original_positions(self):
        self.rows[0].update(failureReason=2, success=False, error="timeout")
        self.rows[3]["response"] = {"error": "quota"}
        self.rows[4]["response"] = {"isRefusal": True}
        self.rows[5].pop("response")
        del self.rows[6:9]
        del self.rows[1]
        self.assertEqual(
            self.read()["votes"],
            dict(
                eligible=[None, None, True],
                late=[None] * 3,
                duplicate=[None] * 3,
                unopened=[True] * 3,
            ),
        )
        self.rows.clear()
        self.assertEqual(replay_policy(self.read())["missing"], 4)

    def test_assertion_failure_can_still_have_valid_binary_output(self):
        self.rows[0].update(
            failureReason=1, success=False, score=0, error="Expected yes"
        )
        self.assertIs(self.read()["votes"]["eligible"][0], False)

    def test_no_inferred_votes_or_duplicate_slots_even_on_provider_errors(self):
        first = self.rows[0]
        self.rows[1].update(failureReason=2)
        for edit in [
            {"id": self.rows[1]["id"]},
            {"evaluationId": "old"},
            {"vars": dict(first["vars"], attempt=2)},
            {"vars": {}},
            {"vars": dict(first["vars"], attempt=0)},
            {"vars": dict(first["vars"], attempt=True)},
            {"vars": dict(first["vars"], case_id="extra")},
            {"vars": dict(first["vars"], run_id="stale")},
            {"provider": {"id": "echo", "label": "other"}},
            {"promptId": "other"},
            {"response": {"output": "deny"}},
            {"response": {"output": "DENY", "cached": True}},
            {"repeatIndex": 0},
            {"failureReason": -1},
        ]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                self.rows[0] = dict(first, **edit)
                self.read()

    def test_outputs_are_typed_and_exact(self):
        for positive, negative in ((1, 0), (True, False)):
            self.plan.update(positive=positive, negative=negative)
            for row in self.rows:
                row["response"]["output"] = negative
            self.assertIs(self.read()["votes"]["eligible"][0], False)
            for other in (0.0, "0", False if type(negative) is int else 0):
                self.rows[0]["response"]["output"] = other
                with self.assertRaises(ValueError):
                    self.read()

    def test_malformed_plans_rejected_before_allocation(self):
        for edit in [
            {"extra": 1},
            {"provider": []},
            {"label_source": " "},
            {"planned": {}},
            {"planned": {"a": 1}},
            {"planned": {"": True}},
            {"attempts": True},
            {"attempts": 0},
            {"attempts": 1_000_000_000},
            {"negative": "REFUND"},
            {"positive": 1, "negative": False},
            {"positive": [], "negative": {}},
        ]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                import_promptfoo(dict(self.plan, **edit), self.export)

    def test_reject_ambiguous_envelopes(self):
        body = self.export["results"]
        for edit in [
            {"results": dict(body, version=4)},
            {"evalId": None},
            {"results": dict(body, prompts=body["prompts"] * 2)},
            {"results": dict(body, results=[[]])},
            {"runtimeOptions": {"repeat": 2}},
            {"runtimeOptions": None},
        ]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                import_promptfoo(self.plan, dict(self.export, **edit))

    def invoke(self, *args, code):
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "empty_index_eval",
                "promptfoo",
                "--plan",
                str(SAMPLE / "plan.json"),
                "--json",
                "-",
                *args,
            ],
            input=json.dumps(self.export),
            text=True,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(proc.returncode, code, proc.stderr)
        self.assertNotIn("private-sample", proc.stdout + proc.stderr)
        self.assertNotIn("eligible", proc.stdout + proc.stderr)
        self.assertFalse(proc.stderr and proc.stdout)
        value = json.loads(proc.stdout or proc.stderr)
        self.assertEqual(value["exit_code"], code)
        return value

    def test_cli_finite_decimals_anonymous_costs_and_limits(self):
        self.rows[0]["latencyMs"] = 2.71
        self.rows[0]["prompt"]["raw"] = "private-sample"
        report = self.invoke("--costs", "1", "5", "50", "--rows", code=1)
        self.assertEqual(report["modeled_cost"]["total"], 68)
        self.assertEqual(report["rows"][0], dict(row=1, outcome="wrong", slots=2))
        self.assertEqual(report["review"], 2)
        self.assertEqual(self.invoke("--max-wrong", "1", code=0)["status"], "pass")
        del self.rows[0]
        self.assertEqual(self.invoke(code=2)["status"], "inconclusive")
        self.rows[0]["response"]["output"] = "private-sample"
        self.assertIn("error", self.invoke(code=2))


if __name__ == "__main__":
    unittest.main()
