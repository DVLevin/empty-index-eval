"""Public examples round-trip through the same parser as user evidence."""

import json
import subprocess
import sys
import unittest


class EvidenceCLI(unittest.TestCase):
    def command(self, *args, data="", code=0):
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "empty_index_eval", *args],
            text=True,
            capture_output=True,
            input=data,
            timeout=15,
        )
        self.assertEqual(proc.returncode, code, proc.stderr or proc.stdout)
        return json.loads(proc.stdout or proc.stderr)

    def test_examples(self):
        for kind in ("graph", "memory"):
            with self.subTest(kind=kind):
                example = self.command(kind, "--example")
                ok = self.command(kind, "-", "--json", data=json.dumps(example))
                self.assertTrue(ok["passed"])
                controls = self.command(kind, "--challenge", "--json")
                self.assertTrue(controls["reproduced"])
                self.assertGreater(controls["passed"], 10)
                if kind == "graph":
                    example["answer"]["chain"] = []
                else:
                    example["trace"] = {}
                bad = self.command(
                    kind, "-", "--json", data=json.dumps(example), code=1
                )
                self.assertFalse(bad["passed"])

    def test_reject_ambiguous_envelopes(self):
        for kind in ("graph", "memory"):
            for bad in ["{}", '{"case":{},"case":{}}', "null", "[false]"]:
                self.assertEqual(
                    self.command(kind, "-", "--json", data=bad, code=2)["exit_code"], 2
                )

    def test_outcome_fail_inconclusive_and_controls(self):
        record = self.command("outcomes", "--example")
        report = self.command(
            "outcomes", "-", "--json", data=json.dumps(record), code=1
        )
        self.assertEqual(report["verified_success"], 12)
        record["receipts"] = []
        report = self.command(
            "outcomes", "-", "--json", data=json.dumps(record), code=2
        )
        self.assertEqual(report["unknown"], 20)
        self.assertEqual(report["status"], "inconclusive")
        controls = self.command("outcomes", "--challenge", "--json")
        self.assertTrue(controls["reproduced"])
        self.assertEqual(controls["passed"], 21)

    def test_exported_verdicts(self):
        for verdicts, code, status in [
            ({"a": False}, 0, "pass"),
            ({"a": True}, 1, "fail"),
            ({}, 2, "inconclusive"),
            ({"a": None}, 2, "inconclusive"),
        ]:
            report = self.command(
                "suite",
                "-",
                "--json",
                data=json.dumps({"plan": {"a": False}, "verdicts": verdicts}),
                code=code,
            )
            self.assertEqual((report["status"], report["exit_code"]), (status, code))
        ambiguous = '{"plan":{"a":true,"a":false},"verdicts":{"a":false}}'
        self.assertEqual(
            self.command("suite", "-", "--json", data=ambiguous, code=2)["exit_code"], 2
        )

    def test_confidence_is_a_row_error_and_cannot_hide_a_false_accept(self):
        for bad in [0.98, 1, "true", [], {}]:
            body = {
                "plan": {"job": False, "unsigned": False},
                "verdicts": {"job": True, "unsigned": bad},
            }
            r = self.command("suite", "-", "--json", data=json.dumps(body), code=1)
            self.assertEqual((r["false_accept"], r["error"]), (1, 1))
            del body["plan"]["job"], body["verdicts"]["job"]
            r = self.command("suite", "-", "--json", data=json.dumps(body), code=2)
            self.assertEqual((r["status"], r["error"]), ("inconclusive", 1))

    def test_text_distinguishes_negative_from_missing_declarations(self):
        record = self.command("outcomes", "--example")
        record["planned"] = record["planned"][:1]
        record["receipts"] = record["receipts"][:1]
        key = record["planned"][0]["case_id"]
        for claims, code, count in [({key: False}, 0, 1), ({}, 2, 0)]:
            record["automated"] = claims
            result = subprocess.run(
                [sys.executable, "-B", "-m", "empty_index_eval", "outcomes", "-"],
                input=json.dumps(record),
                text=True,
                capture_output=True,
                timeout=15,
            )
            self.assertEqual(result.returncode, code, result.stdout)
            self.assertIn(f"{count}/1 declarations received", result.stdout)
            self.assertIn("0/1 reported successful", result.stdout)
