"""Policy replay against independent labels, including unknown vote slots."""

import json
import subprocess
import sys
import unittest
from itertools import product

from empty_index_eval.challenge import run_challenge
from empty_index_eval.policy import RULES, Costs, replay_policy, support_example
from empty_index_eval.retries import retry_report


class PolicyTest(unittest.TestCase):
    def test_exact_policies_across_every_three_vote_binary_or_missing_row(self):
        for label, sequence in product(
            [True, False], product([True, False, None], repeat=3)
        ):
            for rule in RULES:
                first, second, third = sequence
                batch = dict(planned={"x": label}, votes={"x": list(sequence)})
                report = replay_policy(
                    batch, rule, costs=Costs(2, 7, 30), include_rows=True
                )
                slots = {"first": 1, "majority3": 3, "agree2": 2, "tiebreak": 2}[rule]
                if rule == "tiebreak" and {first, second} == {True, False}:
                    slots = 3
                if None in sequence[:slots]:
                    expected = "missing"
                elif rule == "agree2" and first != second:
                    expected = "review"
                elif sequence[:slots].count(label) > slots / 2:
                    expected = "correct"
                else:
                    expected = "wrong"
                with self.subTest(label=label, rule=rule, sequence=sequence):
                    self.assertEqual(
                        report["rows"], [dict(row=1, outcome=expected, slots=slots)]
                    )
                    self.assertEqual(report[expected], 1)
                    self.assertEqual(report["requested_slots"], slots)
                    self.assertEqual(
                        report["observed_votes"], slots - sequence[:slots].count(None)
                    )
                    self.assertEqual(
                        sum(
                            report[k] for k in ("missing", "review", "wrong", "correct")
                        ),
                        1,
                    )
                    self.assertEqual(
                        report["status"],
                        {"correct": "pass", "wrong": "fail"}.get(
                            expected, "inconclusive"
                        ),
                    )
                    if expected == "missing":
                        self.assertIsNone(report["modeled_cost"])
                    else:
                        self.assertEqual(
                            report["modeled_cost"]["total"],
                            slots * 2 + {"review": 7, "wrong": 30}.get(expected, 0),
                        )

    def test_same_summary_different_consequences(self):
        self.assertTrue(run_challenge()["reproduced"])
        for name, expected in [
            ("errors", (2, 0, 208)),
            ("pilot", (1, 2, 128)),
            ("reviews", (0, 3, 38)),
        ]:
            r = replay_policy(support_example(name), costs=Costs(1, 10, 100))
            self.assertEqual(
                (r["wrong"], r["review"], r["modeled_cost"]["total"]), expected
            )
        majority = replay_policy(support_example(), "majority3")
        short = replay_policy(support_example(), "tiebreak")
        self.assertEqual(
            [majority["requested_slots"], short["requested_slots"]], [12, 10]
        )
        self.assertEqual(majority["wrong"], short["wrong"])

    def test_every_matching_retry_history(self):
        from examples.histories import enumerate_histories

        self.assertEqual(
            enumerate_histories(),
            {(2, 0): 12, (1, 1): 24, (1, 2): 48, (2, 1): 12, (0, 2): 12, (0, 3): 36},
        )

    def test_missing_cases_do_not_disappear(self):
        data = {"planned": {"a": True, "b": False}, "votes": {"a": [False, False]}}
        report = replay_policy(data)
        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["reasons"], ["wrong_limit", "missing_votes"])
        self.assertEqual(replay_policy(data, max_wrong=1)["status"], "inconclusive")
        data["votes"]["b"] = [False, False]
        self.assertEqual(replay_policy(data, max_wrong=1)["status"], "pass")
        r = replay_policy(support_example("reviews"), max_reviews=2)
        self.assertEqual(r["reasons"], ["review_limit"])

    def test_strict_data_and_privacy(self):
        data = {
            "planned": {"private-sample": False},
            "votes": {"private-sample": [True, False]},
        }
        for d in [
            None,
            {},
            data | {"notes": 1},
            data | {"planned": {}},
            data | {"planned": {" ": True}},
            data | {"planned": {"private-sample": 0}},
            data | {"votes": {"x": []}},
            data | {"votes": {"private-sample": [False, False, 1]}},
        ]:
            with self.assertRaises(ValueError):
                replay_policy(d)
        for kwargs in [
            dict(max_wrong=True),
            dict(max_reviews=-1),
            dict(costs=[1, 2, 3]),
            dict(rule="any"),
            dict(include_rows=1),
        ]:
            with self.assertRaises(ValueError):
                replay_policy(data, **kwargs)
        for bad in (-1, True, 0.5, 2**53):
            with self.assertRaises(ValueError):
                Costs(1, 2, bad)
        self.assertNotIn("private-sample", str(replay_policy(data, include_rows=True)))
        self.assertNotIn("rows", replay_policy(data))

    def test_numeric_retry_bounds(self):
        _, counts = retry_report(
            dict(planned=["x", "y"], runs=3, results={"x": [None, True, False]})
        )
        self.assertEqual(
            counts,
            dict(
                cases=2,
                runs=3,
                passed=1,
                failed=1,
                missing=4,
                mixed=1,
                first=[0, 2],
                any=[1, 2],
                every=[0, 1],
            ),
        )

    def test_wheel_commands(self):
        def run(*args, data=b"", code=0):
            p = subprocess.run(
                [sys.executable, "-m", "empty_index_eval", *args],
                input=data,
                capture_output=True,
                timeout=10,
            )
            self.assertEqual(p.returncode, code, p.stderr)
            return p

        self.assertTrue(json.loads(run("challenge", "--json").stdout)["reproduced"])
        data = run("example").stdout
        report = json.loads(
            run(
                "policy",
                "-",
                "--json",
                "--rows",
                "--costs",
                "1",
                "10",
                "100",
                data=data,
                code=1,
            ).stdout
        )
        self.assertEqual(report["modeled_cost"]["total"], 128)
        self.assertEqual(report["rows"][0], dict(row=1, outcome="wrong", slots=2))
        self.assertNotIn("Refund", str(report))
        run("policy", "-", "--max-wrong", "1", data=data)
        run("policy", "-", "--max-wrong", "1", "--max-reviews", "1", data=data, code=1)
        for invalid in [
            b'{"planned":{},"votes":{}}',
            b'{"private-sample":1.0}',
            b'{"x":true,"x":false}',
        ]:
            bad = run("policy", "-", "--json", data=invalid, code=2)
            self.assertEqual(bad.stdout, b"")
            self.assertEqual(json.loads(bad.stderr)["exit_code"], 2)
            self.assertNotIn(b"private-sample", bad.stderr)
        run("policy", "-", data=b'{"planned":{"a":true},"votes":{}}', code=2)


if __name__ == "__main__":
    unittest.main()
