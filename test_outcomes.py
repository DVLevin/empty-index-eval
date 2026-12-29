"""Controls for the synthetic support outcome audit."""

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from empty_index_eval.outcomes import audit_outcomes, outcome_challenge, outcome_example


class OutcomeTests(unittest.TestCase):
    def setUp(self):
        # Independent one-hour case with evidence extending past the deadline.
        self.plan = dict(case_id="private-1", receipt_id="private-A", started_at=100)
        self.receipt = dict(
            self.plan,
            source="support_ledger",
            through=3800,
            recorded_at=3900,
            complete=True,
            resolved_at=200,
            reopened_at=None,
            refunded_at=None,
        )
        self.batch = dict(
            planned=[self.plan],
            receipts=[self.receipt],
            automated={"private-1": True},
            horizon_hours=1,
            as_of=4000,
        )

    def audit(self, **changes):
        return audit_outcomes(
            dict(self.batch, receipts=[dict(self.receipt, **changes)])
        )

    def test_synthetic_counts_coverage_bounds_and_nonmutation(self):
        batch = json.loads(json.dumps(outcome_example()))
        before = deepcopy(batch)
        report = audit_outcomes(batch)
        self.assertEqual(batch, before)
        self.assertFalse(report["passed"])
        self.assertEqual(report["status"], "fail")
        for key, value in dict(
            planned=20,
            horizon_hours=168,
            automated_observed=20,
            automated_success=19,
            automated_rate=0.95,
            verified_success=12,
            verified_rate=0.6,
            verified_upper_rate=0.7,
            known_failure=6,
            unknown=2,
            coverage=0.9,
            false_success=5,
            unverified_success=2,
        ).items():
            self.assertEqual(report[key], value, key)
        self.assertEqual(
            {k: v for k, v in report["breakdown"].items() if v},
            dict(
                resolved=12, reopened=3, refunded=2, unresolved=1, pending=1, missing=1
            ),
        )
        batch["planned"].reverse()
        batch["receipts"] = batch["receipts"][3:] + batch["receipts"][:3]
        self.assertEqual(audit_outcomes(batch), report)
        self.assertEqual(outcome_example(), before)

    def test_missing_and_negative_declarations_do_not_relabel_outcomes(self):
        for declarations in ({}, {"private-1": None}, {"private-1": False}):
            report = audit_outcomes(dict(self.batch, automated=declarations))
            observed = declarations.get("private-1") is False
            self.assertIs(report["passed"], observed)
            self.assertEqual(report["automated_observed"], int(observed))
            self.assertEqual(report["automated_success"], 0)
            self.assertEqual(report["verified_success"], 1)
            self.assertEqual(report["coverage"], 1)
        batch = outcome_example()
        baseline = audit_outcomes(batch)
        batch["automated"] = {}
        report = audit_outcomes(batch)
        self.assertEqual(report["breakdown"], baseline["breakdown"])
        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["false_success"], 0)

    def test_no_receipts_retains_every_planned_case(self):
        batch = outcome_example()
        report = audit_outcomes(dict(batch, receipts=[]))
        self.assertEqual(report["status"], "inconclusive")
        self.assertFalse(report["passed"])
        self.assertEqual(report["breakdown"]["missing"], 20)
        self.assertEqual(report["unverified_success"], 19)
        self.assertEqual(report["false_success"], 0)
        self.assertEqual(report["coverage"], 0)
        self.assertEqual(report["verified_rate"], 0)
        self.assertEqual(report["verified_upper_rate"], 1)

    def test_independent_receipts_and_event_order_required(self):
        for reason, changes in (
            ("untrusted", dict(source="agent")),
            ("untrusted", dict(source="judge")),
            ("untrusted", dict(source="private-assertion")),
            ("mismatched", dict(receipt_id="private-B")),
            ("mismatched", dict(started_at=99)),
            ("incomplete", dict(complete=False)),
            ("invalid_time", dict(resolved_at=99)),
            ("invalid_time", dict(reopened_at=3801)),
            ("invalid_time", dict(refunded_at=3801)),
            ("invalid_time", dict(through=3901)),
            ("invalid_time", dict(through=99, resolved_at=None)),
            ("future", dict(recorded_at=4001)),
            ("stale", dict(through=3699)),
        ):
            with self.subTest(changes=changes):
                report = self.audit(**changes)
                self.assertEqual(report["status"], "inconclusive")
                self.assertEqual(report["breakdown"][reason], 1)
                self.assertEqual(report["unknown"], 1)
                self.assertEqual(report["unverified_success"], 1)
                self.assertNotIn("private-", json.dumps(report))

    def test_horizon_inclusive_and_bounded(self):
        for changes in (
            dict(resolved_at=100),
            dict(resolved_at=3700),
            dict(through=3700, recorded_at=3700),
            dict(recorded_at=4000),
            dict(reopened_at=3701, refunded_at=3701),
        ):
            self.assertTrue(self.audit(**changes)["passed"], changes)
        for reason, changes in (
            ("unresolved", dict(resolved_at=None)),
            ("unresolved", dict(resolved_at=3701)),
            ("reopened", dict(reopened_at=3700)),
            ("refunded", dict(refunded_at=3700, reopened_at=3600)),
        ):
            report = self.audit(**changes)
            self.assertEqual(report["status"], "fail")
            self.assertEqual(report["false_success"], 1)
            self.assertEqual(report["breakdown"][reason], 1)
            self.assertEqual(sum(report["breakdown"].values()), 1)
            self.assertEqual(report["verified_upper_rate"], 0)

    def test_early_reversal_is_decisive_early_fix_is_not(self):
        self.batch["as_of"] = 300
        self.receipt.update(through=300, recorded_at=300)
        self.assertEqual(self.audit()["breakdown"]["pending"], 1)
        self.assertEqual(self.audit(reopened_at=300)["status"], "fail")
        self.assertEqual(self.audit(refunded_at=300)["status"], "fail")

    def test_swapped_and_reused_receipts_cannot_pass(self):
        batch = outcome_example()
        a, b = batch["receipts"][:2]
        a["receipt_id"], b["receipt_id"] = b["receipt_id"], a["receipt_id"]
        report = audit_outcomes(batch)
        self.assertEqual(report["breakdown"]["mismatched"], 2)
        self.assertEqual(report["verified_success"], 10)
        for section in ("planned", "receipts"):
            for key in ("case_id", "receipt_id"):
                bad = outcome_example()
                bad[section][1][key] = bad[section][0][key]
                with (
                    self.subTest(section=section, key=key),
                    self.assertRaises(ValueError),
                ):
                    audit_outcomes(bad)

    def test_invalid_inputs_never_echo_values(self):
        bad_batches = [
            None,
            {},
            dict(self.batch, extra="private-2"),
            dict(self.batch, planned=[]),
            dict(self.batch, planned={}),
            dict(self.batch, planned=[dict(self.plan, case_id=" ")]),
            dict(self.batch, planned=[dict(self.plan, started_at=4001)]),
            dict(self.batch, receipts=None),
            dict(self.batch, automated=[]),
            dict(self.batch, automated={"private-2": True}),
            dict(self.batch, automated={"private-1": 1}),
            dict(self.batch, automated={"private-1": "true"}),
            dict(self.batch, as_of=True),
            dict(self.batch, as_of=2**53),
        ]
        for value in (0, -1, 0.1, True, "1", 2**53):
            bad_batches.append(dict(self.batch, horizon_hours=value))
        for changes in (
            dict(case_id="private-2"),
            dict(receipt_id=""),
            dict(source=[]),
            dict(complete=1),
            dict(extra="private-3"),
            dict(started_at=-1),
            dict(resolved_at=True),
            dict(reopened_at=0.2),
            dict(through=None),
            dict(refunded_at="unknown"),
            dict(recorded_at=2**53),
        ):
            bad_batches.append(
                dict(self.batch, receipts=[dict(self.receipt, **changes)])
            )
        for key in self.receipt:
            row = self.receipt.copy()
            del row[key]
            bad_batches.append(dict(self.batch, receipts=[row]))
        for i, batch in enumerate(bad_batches):
            with self.subTest(i=i), self.assertRaises(ValueError) as err:
                audit_outcomes(batch)
            self.assertNotIn("private-", str(err.exception))

    def test_challenge_detects_grader_that_drops_missing_cases(self):
        controls = outcome_challenge()
        self.assertTrue(controls["reproduced"])
        self.assertEqual(controls["passed"], controls["total"])
        self.assertEqual(controls["total"], len(controls["cases"]))

        def weak(batch):
            report = audit_outcomes(batch)
            report["planned"] -= report["breakdown"]["missing"]
            return report

        with patch("empty_index_eval.outcomes.audit_outcomes", weak):
            report = outcome_challenge()
        self.assertFalse(report["reproduced"])
        self.assertIn("support_batch", report["failures"])


if __name__ == "__main__":
    unittest.main()
