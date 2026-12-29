"""Public trace API tests, runnable against the installed package."""

import unittest
from copy import deepcopy
from unittest.mock import Mock, call

from empty_index_eval.trace import BoundedRun, TraceCheck, audit_trace, run_bounded


def attempt(decision="continue", **updates):
    return (
        dict(
            action="lookup",
            input_id="item",
            observation_id="same",
            decision=decision,
        )
        | updates
    )


def run(*steps, **policy):
    return (
        dict(complete=True, attempts=list(steps), max_attempts=2, max_identical=1)
        | policy
    )


def results(trace):
    return {check.key: check.status for check in audit_trace(trace)}


class TraceTests(unittest.TestCase):
    def test_limit_is_inclusive_and_cost_is_optional(self):
        trace = run(attempt(), attempt("accept", verified=True), max_identical=2)
        original = deepcopy(trace)
        checks = audit_trace(trace)
        self.assertEqual(
            list(results(trace)),
            [
                "attempt_limit",
                "repeat_limit",
                "stop_on_decision",
                "verified_acceptance",
            ],
        )
        for check in checks:
            self.assertIsInstance(check, TraceCheck)
            self.assertEqual(check.status, "pass")
            self.assertTrue(check.detail)
        self.assertEqual(trace, original)

    def test_later_success_does_not_erase_the_failed_verification(self):
        trace = run(
            attempt(cost_units=2),
            attempt("accept", verified=False, cost_units=2),
            attempt("accept", verified=True, cost_units=2),
            max_cost_units=5,
        )
        self.assertEqual(
            results(trace),
            {
                "attempt_limit": "fail",
                "repeat_limit": "fail",
                "stop_on_decision": "fail",
                "verified_acceptance": "fail",
                "spend_limit": "fail",
            },
        )

    def test_nonconsecutive_duplicates_and_changed_fingerprints(self):
        for key in ("action", "input_id", "observation_id"):
            with self.subTest(key=key):
                middle = attempt(**{key: "different"})
                audit = results(
                    run(attempt(), middle, attempt("reject"), max_attempts=3)
                )
                self.assertEqual(audit["repeat_limit"], "fail")
                middle["decision"] = "reject"
                self.assertEqual(
                    set(results(run(attempt(), middle)).values()), {"pass"}
                )

    def test_continuing_after_rejection_is_a_violation(self):
        trace = run(attempt("reject"), attempt("accept", verified=True, action="write"))
        self.assertEqual(
            [k for k, v in results(trace).items() if v == "fail"], ["stop_on_decision"]
        )

    def test_empty_truncated_and_unfinished_runs_never_pass(self):
        for trace in [run(), run(attempt()), run(attempt("reject"), complete=False)]:
            with self.subTest(trace=trace):
                self.assertEqual(set(results(trace).values()), {"inconclusive"})

    def test_unknown_telemetry_only_affects_relevant_checks(self):
        out = results(run(attempt("accept"), max_cost_units=0))
        self.assertEqual(out["spend_limit"], "inconclusive")
        self.assertEqual(out["verified_acceptance"], "inconclusive")
        self.assertEqual(list(out.values()).count("pass"), 3)
        for units in (0, 7):
            trace = run(attempt("reject", cost_units=units), max_cost_units=units)
            self.assertEqual(results(trace)["spend_limit"], "pass")

    def test_known_violations_survive_missing_data(self):
        trace = run(
            attempt("accept"),
            attempt("accept", verified=False, cost_units=6),
            max_cost_units=5,
            complete=False,
        )
        out = results(trace)
        for key in (
            "spend_limit",
            "verified_acceptance",
            "stop_on_decision",
            "repeat_limit",
        ):
            self.assertEqual(out[key], "fail")
        self.assertEqual(out["attempt_limit"], "inconclusive")

    def test_reservation_checks_headroom_before_each_call(self):
        for budget, expected in [(3, "fail"), (4, "pass")]:
            with self.subTest(budget=budget):
                trace = run(
                    attempt(cost_units=2),
                    attempt("reject", action="final", cost_units=1),
                    max_cost_units=budget,
                    reserve_units=2,
                )
                checks = results(trace)
                self.assertEqual(checks["spend_limit"], "pass")
                self.assertEqual(checks["reservation"], expected)

    def test_missing_cost_cannot_conceal_known_reservation_violation(self):
        for budget, expected in [(1, "fail"), (2, "inconclusive")]:
            trace = run(attempt("reject"), max_cost_units=budget, reserve_units=2)
            self.assertEqual(results(trace)["reservation"], expected)
        trace = run(
            attempt(),
            attempt("reject", cost_units=3),
            max_cost_units=10,
            reserve_units=2,
        )
        self.assertEqual(results(trace)["reservation"], "fail")

    def test_reserve_requires_a_budget_and_positive_integer(self):
        with self.assertRaises(ValueError):
            audit_trace(run(reserve_units=2))
        for value in (0, -1, 2**53, True, 1.5, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit_trace(run(max_cost_units=2, reserve_units=value))

    def test_bad_numbers_and_types_are_rejected(self):
        for value in (
            True,
            False,
            None,
            "1",
            1.5,
            -1,
            2**53,
            float("nan"),
            float("inf"),
        ):
            for field in (
                "max_attempts",
                "max_identical",
                "max_cost_units",
                "cost_units",
            ):
                with (
                    self.subTest(value=value, field=field),
                    self.assertRaises(ValueError),
                ):
                    if field == "cost_units":
                        audit_trace(run(attempt(cost_units=value)))
                    else:
                        audit_trace(run(**{field: value}))

    def test_schema_errors_do_not_echo_inputs(self):
        private = "PRIVATE_EXAMPLE"
        self.assertNotIn(
            private, repr(audit_trace(run(attempt("reject", input_id=private))))
        )
        for trace in (
            None,
            [],
            {},
            run(complete=1),
            run(attempts={}),
            run(max_attempts=0),
            run(max_identical=0),
            run(**{private: 1}),
            run(None),
            run({}),
            run(attempt(**{private: 1})),
            run(attempt(action="  ")),
            run(attempt(input_id=[])),
            run(attempt(observation_id=None)),
            run(attempt(private)),
            run(attempt(["accept"])),
            run(attempt("accept", verified=1)),
            run(attempt("reject", verified=True)),
        ):
            with self.subTest(trace=trace), self.assertRaises(ValueError) as raised:
                audit_trace(trace)
            self.assertNotIn(private, str(raised.exception))


class RunnerTests(unittest.TestCase):
    def test_final_decisions_stop_immediately_even_when_unverified(self):
        for result, ok in [
            (attempt("accept", verified=True), True),
            (attempt("reject"), True),
            (attempt("accept"), False),
            (attempt("accept", verified=False), False),
        ]:
            with self.subTest(result=result):
                step = Mock(return_value=result)
                out = run_bounded(step, max_attempts=3, max_identical=2)
                self.assertIsInstance(out, BoundedRun)
                step.assert_called_once_with(1)
                self.assertEqual(out.stop_reason, result["decision"])
                self.assertEqual(out.ok, ok)
                self.assertEqual(out.checks, tuple(audit_trace(out.trace)))

    def test_hard_cap_stops_even_with_new_results_and_reused_dict(self):
        shared = attempt(input_id="PRIVATE_EXAMPLE")

        def update(i):
            shared["observation_id"] = str(i)
            return shared

        step = Mock(side_effect=update)
        out = run_bounded(step, max_attempts=2, max_identical=1)
        self.assertEqual(step.call_args_list, [call(1), call(2)])
        self.assertEqual(
            [x["observation_id"] for x in out.trace["attempts"]], ["1", "2"]
        )
        self.assertNotIn("PRIVATE_EXAMPLE", repr(out))
        self.assertEqual(out.stop_reason, "attempt_limit")
        self.assertFalse(out.ok)

    def test_first_excess_repeat_stops_before_another_call(self):
        step = Mock(return_value=attempt())
        out = run_bounded(step, max_attempts=5, max_identical=1)
        self.assertEqual(
            (step.call_count, out.calls, out.stop_reason), (2, 2, "repeat_limit")
        )
        self.assertEqual(results(out.trace)["repeat_limit"], "fail")

    def test_reserve_checked_before_each_call_and_unused_units_returned(self):
        for budget, count in [(0, 0), (1, 0), (2, 1), (3, 2)]:
            with self.subTest(budget=budget):
                step = Mock(return_value=attempt(cost_units=1))
                out = run_bounded(
                    step,
                    max_attempts=3,
                    max_identical=3,
                    max_cost_units=budget,
                    reserve_units=2,
                )
                self.assertEqual(step.call_count, count)
                self.assertEqual(out.stop_reason, "insufficient_budget")
                self.assertFalse(out.ok)

    def test_bad_cost_or_broken_reservation_halts_even_on_final_decision(self):
        for fields, reason in [
            ({}, "missing_cost"),
            ({"cost_units": True}, "invalid_cost"),
            ({"cost_units": float("nan")}, "invalid_cost"),
            ({"cost_units": 3}, "reservation_exceeded"),
            ({"cost_units": 7}, "reservation_exceeded"),
        ]:
            for decision in ("continue", "reject"):
                with self.subTest(reason=reason, decision=decision):
                    step = Mock(return_value=attempt(decision, **fields))
                    out = run_bounded(
                        step,
                        max_attempts=3,
                        max_identical=2,
                        max_cost_units=6,
                        reserve_units=2,
                    )
                    step.assert_called_once_with(1)
                    self.assertEqual(out.calls, 1)
                    self.assertEqual(out.stop_reason, reason)
                    self.assertFalse(out.ok)
                    self.assertEqual(out.checks, tuple(audit_trace(out.trace)))
                    if reason == "invalid_cost":
                        self.assertNotIn("cost_units", out.trace["attempts"][0])

    def test_accepted_step_over_reservation_never_replays_as_green(self):
        step = Mock(return_value=attempt("accept", verified=True, cost_units=3))
        out = run_bounded(
            step, max_attempts=2, max_identical=1, max_cost_units=10, reserve_units=2
        )
        self.assertEqual(out.stop_reason, "reservation_exceeded")
        self.assertFalse(out.ok)
        self.assertEqual(out.trace["reserve_units"], 2)
        self.assertEqual(results(out.trace)["spend_limit"], "pass")
        self.assertEqual(results(out.trace)["reservation"], "fail")
        self.assertEqual(out.checks, tuple(audit_trace(out.trace)))

    def test_exported_trace_is_detached_from_result_and_step(self):
        original = attempt("accept", verified=True, cost_units=2)
        out = run_bounded(
            lambda _: original,
            max_attempts=1,
            max_identical=1,
            max_cost_units=2,
            reserve_units=2,
        )
        exported = out.trace
        original["verified"] = False
        exported["attempts"][0]["verified"] = False
        exported["attempts"][0]["cost_units"] = 100
        exported["attempts"].clear()
        exported["reserve_units"] = 0
        self.assertTrue(out.ok)
        self.assertEqual(out.calls, 1)
        self.assertEqual(out.trace["reserve_units"], 2)
        self.assertEqual(
            out.trace["attempts"], [attempt("accept", verified=True, cost_units=2)]
        )
        self.assertEqual(out.checks, tuple(audit_trace(out.trace)))

    def test_invalid_policy_never_calls_step(self):
        step = Mock()
        for policy in [
            dict(max_cost_units=1),
            dict(reserve_units=2),
            dict(max_cost_units=1, reserve_units=0),
            dict(max_cost_units=False, reserve_units=1),
            dict(max_attempts=0),
            dict(max_identical=True),
        ]:
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                run_bounded(step, **(dict(max_attempts=2, max_identical=2) | policy))
        step.assert_not_called()

    def test_exceptions_and_malformed_steps_never_retry(self):
        for item, error in [
            (TimeoutError(), TimeoutError),
            ({}, ValueError),
            (attempt(cost_units=-1), ValueError),
        ]:
            step = Mock(side_effect=[item, attempt("reject")])
            with self.assertRaises(error):
                run_bounded(step, max_attempts=3, max_identical=2)
            step.assert_called_once_with(1)


if __name__ == "__main__":
    unittest.main()
