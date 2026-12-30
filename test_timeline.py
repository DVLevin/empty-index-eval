"""A correct answer cannot excuse a lost commitment at an earlier step."""

import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from empty_index_eval.timeline import (
    audit_timeline,
    timeline_challenge,
    timeline_example,
)


class TimelineTests(unittest.TestCase):
    def setUp(self):
        pair = timeline_example()
        self.plan, self.trace = pair["plan"], pair["trace"]

    def audit(self):
        return audit_timeline(self.plan, self.trace)

    def test_malformed_citations_are_distinct_from_a_wrong_citation(self):
        answer = self.trace[0]["answer"]
        answer["citations"] *= 2
        with self.assertRaises(ValueError):
            self.audit()
        answer["citations"] = ["other"]
        self.assertEqual(self.audit()["steps"][0]["failures"], ["citations"])

    def test_round_trip_input_is_unchanged_and_steps_are_independent(self):
        pair = timeline_example()
        report = audit_timeline(**pair)
        self.assertEqual(pair, timeline_example())
        self.assertEqual(report, audit_timeline(**json.loads(json.dumps(pair))))
        self.assertTrue(report["passed"])
        self.assertEqual((report["matched"], report["total"]), (6, 6))
        self.trace[1]["active"].reverse()
        self.trace[4]["links"].reverse()
        self.trace[2]["answer"]["text"] = self.plan[2]["answers"][1]
        self.assertTrue(self.audit()["passed"])

    def test_same_deadline_missing_commitment_is_detected_before_a_correct_final_step(
        self,
    ):
        self.trace[1]["active"].pop(0)
        self.assertEqual(self.plan, timeline_example()["plan"])
        report = self.audit()
        self.assertFalse(report["passed"])
        self.assertEqual((report["failed"], report["matched"]), (1, 5))
        self.assertEqual(
            report["steps"][1],
            dict(step=2, status="fail", failures=["active"], missing=[]),
        )
        self.assertEqual(report["steps"][-1]["status"], "pass")

    def test_identical_values_and_quotes_still_need_distinct_keys_and_sources(self):
        # An independently entered batch from two work orders with identical notes.
        note = "Due Monday."
        events = [dict(id="r1", text=note), dict(id="r2", text=note)]
        rows = [
            dict(id="v1", key="inks", source="r1", quote=note, claim=note),
            dict(id="v2", key="paper", source="r2", quote=note, claim=note),
        ]
        reference = dict(
            id="batch",
            events=events,
            active=rows,
            links=[],
            question="When is paper due?",
        )
        plan = [dict(reference, target="v2", answers=["Monday"])]
        trace = [
            deepcopy(
                dict(
                    reference,
                    complete=True,
                    hits=[dict(id="v2", text=note)],
                    answer=dict(text="Monday", abstained=False, citations=["v2"]),
                )
            )
        ]
        self.assertTrue(audit_timeline(plan, trace)["passed"])
        trace[0]["events"].reverse()
        trace[0]["active"][0]["source"] = "r2"
        trace[0]["hits"][0]["id"] = "v1"
        trace[0]["answer"]["citations"] = ["v1"]
        self.assertEqual(
            audit_timeline(plan, trace)["steps"][0]["failures"],
            ["events", "active", "hits", "citations"],
        )

    def test_no_events_or_facts_are_distinct_from_unobserved_stages(self):
        before = dict(
            id="empty", events=[], active=[], links=[], question="Is anything due?"
        )
        self.plan.insert(0, dict(before, target=None, answers=["Unknown."]))
        self.trace.insert(
            0,
            dict(
                before,
                complete=True,
                hits=[],
                answer=dict(text="Unknown.", abstained=True, citations=[]),
            ),
        )
        self.assertTrue(self.audit()["passed"])
        for field in ("events", "active", "links", "hits"):
            del self.trace[0][field]
        report = self.audit()
        self.assertEqual(report["status"], "inconclusive")
        self.assertEqual(
            report["steps"][0]["missing"], ["events", "active", "links", "hits"]
        )

    def test_all_observations_and_answer_components_are_required(self):
        for key in self.trace[4].keys() - {"id"}:
            with self.subTest(field=key):
                t = deepcopy(self.trace)
                del t[4][key]
                report = audit_timeline(self.plan, t)
                self.assertEqual(report["status"], "inconclusive")
                self.assertEqual(report["missing"], 1)
        for key in self.trace[5]["answer"]:
            t = deepcopy(self.trace)
            del t[5]["answer"][key]
            self.assertEqual(audit_timeline(self.plan, t)["status"], "inconclusive")
        self.trace[0]["complete"] = False
        self.assertEqual(self.audit()["steps"][0]["missing"], ["complete"])

    def test_missing_step_never_shifts_positions_or_changes_the_denominator(self):
        self.trace.pop(2)
        report = self.audit()
        self.assertEqual(report["status"], "inconclusive")
        self.assertEqual(
            (report["matched"], report["total"], report["missing"]), (5, 6, 1)
        )
        self.assertEqual(report["steps"][2]["missing"], ["step"])
        self.assertEqual(audit_timeline(self.plan, [])["missing"], 6)
        self.trace.reverse()
        self.assertEqual(self.audit()["steps"][0]["failures"], ["order"])

    def test_one_known_error_takes_precedence_over_a_missing_stage_or_step(self):
        del self.trace[3]["hits"]
        self.trace[3]["question"] = "Private question"
        self.trace.pop()
        report = self.audit()
        self.assertEqual(
            (report["status"], report["failed"], report["missing"]), ("fail", 1, 1)
        )
        self.assertEqual(report["steps"][3]["missing"], ["hits"])
        self.assertEqual(report["steps"][3]["failures"], ["question"])
        self.assertNotIn("Private question", json.dumps(report))

    def test_stages_match_the_plan_even_when_corrupt_trace_is_internally_consistent(
        self,
    ):
        self.trace[3].update(
            active=self.trace[1]["active"],
            links=[],
            hits=self.trace[0]["hits"],
            answer=self.trace[0]["answer"],
        )
        self.assertEqual(
            self.audit()["steps"][3]["failures"],
            ["active", "links", "hits", "answer", "citations"],
        )

    def test_abstention_requires_observed_empty_hits_no_citations_and_correct_text(
        self,
    ):
        self.trace[4].update(hits=self.trace[1]["hits"], answer=self.trace[1]["answer"])
        self.assertEqual(
            self.audit()["steps"][4]["failures"],
            ["hits", "answer", "decision", "citations"],
        )
        self.trace[0]["hits"] = []
        self.trace[0]["answer"]["citations"] = ["proof-1", "extra-proof"]
        self.assertEqual(self.audit()["steps"][0]["failures"], ["hits", "citations"])

    def test_malformed_plans_and_traces_raise_without_payloads(self):
        secret = "sensitive_value_marker"
        row = self.plan[0]
        observed = self.trace[0]
        for plan in (
            None,
            [],
            {},
            [row, row],
            [dict(row, id=" ")],
            [dict(row, question="")],
            [dict(row, target=[])],
            [dict(row, target=secret)],
            [dict(row, missing=secret)],
            [dict(row, answers=[])],
            [dict(row, answers=[secret, secret])],
            [dict(row, answers=[row["question"]])],
            [dict(row, answers=[{}])],
            [dict(row, active=row["active"] * 2)],
            [dict(row, events=row["events"] * 2)],
            [dict(row, links=[dict(old=secret, new=None, source="e1")])],
            [dict(row, events=[], active=[], target=None)],
        ):
            with self.assertRaises(ValueError) as err:
                audit_timeline(plan, [])
            self.assertNotIn(secret, str(err.exception))
        for trace in (
            None,
            {},
            [None],
            [dict(observed, id=secret)],
            [observed, observed],
            [dict(observed, bad=secret)],
            [dict(observed, complete=1)],
            [dict(observed, events=[dict(id=secret, text=None)])],
            [dict(observed, hits=observed["hits"] * 2)],
            [dict(observed, links=[dict(old=secret, new=0, source="e1")])],
            [dict(observed, answer=None)],
            [dict(observed, answer=dict(abstained=0))],
            [dict(observed, answer=dict(citations=secret))],
            [dict(observed, answer=dict(citations=[{}]))],
        ):
            with self.assertRaises(ValueError) as err:
                audit_timeline(self.plan, trace)
            self.assertNotIn(secret, str(err.exception))

    def test_mutually_consistent_but_impossible_plans_are_rejected(self):
        # Matching a malformed reference must never rescue a bad trace.
        for change in (
            lambda p: p[0]["active"][0].update(source="e3"),
            lambda p: p[0]["active"][0].update(quote="Tues"),
            lambda p: p[0]["active"][0].update(claim=p[0]["question"]),
            lambda p: p[1]["active"][1].update(key="proof"),
            lambda p: p[1]["active"][0].update(claim="Changed in place."),
            lambda p: p[2].update(target="proof-1"),
            lambda p: p[2]["links"].clear(),
            lambda p: p[2]["links"][0].update(old="plates-1"),
            lambda p: p[2]["links"][0].update(new=None),
            lambda p: p[2]["links"][0].update(new="plates-1"),
            lambda p: p[2]["links"][0].update(source="e2"),
            lambda p: p[3]["events"][0].update(text="Rewrite the first event."),
            lambda p: p[4]["links"][1].update(source="e2"),
            lambda p: p[4]["links"][1].update(new="proof-2"),
            lambda p: p[5]["links"][0].update(source="e4"),
            lambda p: p[5]["links"].pop(),
            lambda p: p[5]["active"].append(p[1]["active"][1]),
            lambda p: p[5]["active"].append(dict(p[1]["active"][1], id="fresh-id")),
        ):
            p, t = deepcopy(self.plan), deepcopy(self.trace)
            change(p)
            for s, r in zip(p, t):
                r.update({k: v for k, v in s.items() if k in r})
            with self.assertRaises(ValueError):
                audit_timeline(p, t)

    def test_replacement_source_must_match_even_with_two_fresh_events(self):
        self.plan[2]["events"].append(dict(id="other", text="A different job."))
        self.plan[2]["links"][0]["source"] = "other"
        with self.assertRaises(ValueError):
            self.audit()


class TimelineControls(unittest.TestCase):
    def test_controls_accept_valid_variants_and_reject_known_faults(self):
        report = timeline_challenge()
        self.assertTrue(report["reproduced"])
        self.assertEqual((report["total"], report["passed"]), (26, 26))
        for key in ("merge_equal", "replace_all", "freeze_all", "accept_stale"):
            self.assertEqual(report["cases"][key]["observed"], "fail")
        self.assertEqual(report["cases"]["missing_step"]["observed"], "inconclusive")
        self.assertEqual(report["cases"]["valid"]["observed"], "pass")

    def test_answer_only_grader_misses_complete_looking_faults(self):
        def answer_only(plan, trace):
            if len(plan) != len(trace):
                return "inconclusive"
            return (
                "pass"
                if all(t["answer"]["text"] in p["answers"] for p, t in zip(plan, trace))
                else "fail"
            )

        report = timeline_challenge(answer_only)
        self.assertIn("merge_equal", report["failures"])
        self.assertIn("accept_stale", report["failures"])
        self.assertNotIn("stale_answer", report["failures"])

    def test_mutating_or_failing_callback_cannot_poison_later_inputs_or_log_private_text(
        self,
    ):
        def destructive(plan, trace):
            result = audit_timeline(plan, trace)["status"]
            plan.clear()
            trace.clear()
            return result

        self.assertEqual(timeline_challenge(destructive), timeline_challenge())

        def error(plan, trace):
            raise RuntimeError("private-error")

        for grader in (error, lambda p, t: "private-error", lambda p, t: False):
            report = timeline_challenge(grader)
            self.assertEqual(report["passed"], 0)
            self.assertNotIn("private-error", json.dumps(report))


class TimelineCLI(unittest.TestCase):
    def run_cli(self, *args, data="", code=0):
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "empty_index_eval", "timeline", *args],
            text=True,
            capture_output=True,
            input=data,
            timeout=15,
        )
        self.assertEqual(proc.returncode, code, proc.stdout or proc.stderr)
        self.assertNotIn("sensitive_value_marker", proc.stdout + proc.stderr)
        return proc.stdout or proc.stderr

    def test_public_example_stdin_and_challenge(self):
        data = self.run_cli("--example")
        self.assertEqual(json.loads(data), timeline_example())
        result = json.loads(self.run_cli("-", "--json", data=data))
        self.assertEqual((result["matched"], result["exit_code"]), (6, 0))
        report = json.loads(self.run_cli("--challenge", "--json"))
        self.assertTrue(report["reproduced"])

    def test_separate_plan_stdin_and_redacted_diagnostics(self):
        example = timeline_example()
        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / "plan.json"
            plan.write_text(json.dumps(example["plan"]), encoding="utf-8")
            self.assertIn(
                "6/6",
                self.run_cli(
                    "--plan", str(plan), "-", data=json.dumps(example["trace"])
                ),
            )
            example["trace"][1]["active"].pop(0)
            example["trace"][1]["answer"]["text"] = "sensitive_value_marker"
            data = json.dumps(example["trace"])
            summary = self.run_cli("--plan", str(plan), "-", data=data, code=1)
            self.assertIn("Step 2", summary)
            self.assertIn("active, answer", summary)
            result = json.loads(
                self.run_cli("--plan", str(plan), "-", "--json", data="[]", code=2)
            )
            self.assertEqual((result["missing"], result["status"]), (6, "inconclusive"))

    def test_duplicate_citations_do_not_echo_the_evidence(self):
        sample = timeline_example()
        sample["trace"][0]["answer"]["citations"] = ["sensitive_value_marker"] * 2
        report = json.loads(
            self.run_cli("-", "--json", data=json.dumps(sample), code=2)
        )
        self.assertEqual(report["exit_code"], 2)
        self.assertIn("error", report)

    def test_invalid_inputs_are_distinct_from_incomplete_observations(self):
        for args, raw in (
            (["-"], '{"plan":[],"trace":[],"plan":[]}'),
            (["-"], '{"plan":[],"trace":[],"sensitive_value_marker":true}'),
            (["-"], '{"plan":[],"trace":[]}'),
            (["--plan", "-", "-"], ""),
            (["--plan", "sensitive_value_marker", "--example"], ""),
        ):
            report = json.loads(self.run_cli(*args, "--json", data=raw, code=2))
            self.assertEqual(report["exit_code"], 2)
            self.assertIn("error", report)
