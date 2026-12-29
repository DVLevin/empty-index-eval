"""Exercise the installed module entry point, including streams and exit codes."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CLITests(unittest.TestCase):
    def invoke(self, *args, data=b"", code=0):
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "empty_index_eval", *args],
            input=data if isinstance(data, bytes) else json.dumps(data).encode(),
            capture_output=True,
            timeout=10,
        )
        self.assertNotIn(b"private-sample", proc.stdout + proc.stderr)
        self.assertNotIn(b"Traceback", proc.stdout + proc.stderr)
        self.assertEqual(proc.returncode, code, proc.stderr)
        return proc.stdout, proc.stderr

    def report(self, *args, data=b"", code=0):
        out, err = self.invoke(*args, "--json", data=data, code=code)
        self.assertFalse(err)
        report = json.loads(out)
        self.assertEqual(report["audit"], args[0])
        self.assertEqual(report["exit_code"], code)
        return {c["key"]: c["status"] for c in report["checks"]}

    def test_synthetic_self_test_recognizes_faults_and_controls(self):
        out, _ = self.invoke("demo", "--json")
        report = json.loads(out)
        self.assertIs(report["synthetic"], True)
        self.assertEqual(report["matched"], len(report["cases"]))
        self.assertEqual(
            {c["observed_status"] for c in report["cases"]},
            {"pass", "fail", "inconclusive"},
        )

    def test_pair_plan_is_blind_and_accepts_correct_decisions(self):
        out, _ = self.invoke("plan", "--mode", "pair")
        plan = json.loads(out)
        answers = {"p1": "A", "p2": "B", "p3": "B", "p4": "A"}
        self.assertEqual(plan.keys(), answers.keys())
        for row in plan.values():
            self.assertEqual(set(row), {"question", "reference", "a", "b"})
        result = self.report("judge", "--mode", "pair", "-", data=answers)
        self.assertEqual(set(result.values()), {"pass"})

    def test_empty_bind_path_cannot_enable_legacy_mode(self):
        self.invoke("plan", "--bind", "", code=2)
        self.invoke(
            "judge",
            "--bind",
            "",
            "--mode",
            "pair",
            "-",
            data=dict(p1="A", p2="B", p3="B", p4="A"),
            code=2,
        )

    def test_trace_from_file_hides_identifiers_in_text_output(self):
        step = dict(
            action="check",
            input_id="private-sample",
            observation_id="private-sample",
            decision="reject",
        )
        trace = dict(complete=True, attempts=[step], max_attempts=1, max_identical=1)
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "private-sample.json"
            source.write_text(json.dumps(trace), encoding="utf-8")
            out, err = self.invoke("trace", str(source))
            self.assertFalse(err)
            self.assertIn(b"PASS", out)
            source.unlink()
            out, err = self.invoke("trace", str(source), code=2)
            self.assertFalse(out)
            self.assertTrue(err)

    def test_failures_take_precedence_over_incomplete_evidence(self):
        batch = dict(
            planned=["private-sample"],
            runs=3,
            results={"private-sample": [False, True]},
        )
        checks = self.report("retries", "-", data=batch, code=1)
        self.assertEqual(checks["coverage"], "inconclusive")
        self.assertEqual(checks["retry_masking"], "fail")

    def test_unusable_judge_output_is_inconclusive(self):
        checks = self.report("judge", "-", data={"s2": "private-sample"}, code=2)
        self.assertEqual(set(checks.values()), {"inconclusive"})

    def test_invalid_input_rejected_without_echoing_it(self):
        for raw in (
            b'{"s2":"private-sample","s2":"accept"}',
            b'{"s1":{"x":"private-sample","x":1}}',
            b'{"s1":NaN}',
            b'{"s1":1e9999}',
            b'{"private-sample":false}',
            b'{"private-sample":',
            b'{"s1":"private-sample\xff"}',
        ):
            with self.subTest(raw=raw):
                out, err = self.invoke("judge", "-", "--json", data=raw, code=2)
                self.assertFalse(out)
                self.assertTrue(err)


if __name__ == "__main__":
    unittest.main()
