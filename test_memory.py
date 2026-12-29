"""Portable controls for the memory trace contract."""

import json
import unittest
from copy import deepcopy

from empty_index_eval.memory import audit_memory, memory_challenge, memory_example


class MemoryAuditTests(unittest.TestCase):
    def setUp(self):
        pair = memory_example()
        self.case = pair["case"]
        self.trace = pair["trace"]

    def audit(self):
        return audit_memory(self.case, self.trace)

    def test_round_trip_exact_oracle_and_reordered_rows(self):
        pair = json.loads(json.dumps(memory_example()))
        before = deepcopy(pair)
        self.assertTrue(audit_memory(**pair)["passed"])
        self.assertEqual(pair, before)
        for key in ("writes", "facts", "index"):
            self.trace[key].reverse()
        self.trace["answer"]["text"] = self.case["answers"][1]
        self.assertTrue(self.audit()["passed"])

    def test_right_answer_cannot_cover_upstream_faults(self):
        self.trace["writes"].pop(1)
        self.trace["facts"][1]["quote"] = self.trace["facts"][0]["quote"]
        self.trace["index"][0]["input"], self.trace["index"][2]["input"] = (
            self.trace["index"][2]["input"],
            self.trace["index"][0]["input"],
        )
        self.assertEqual(self.audit()["failures"], ["writes", "facts", "index"])
        self.assertTrue(self.audit()["checks"]["answer"])
        self.assertEqual(self.case, memory_example()["case"])

    def test_query_echo_and_stale_claim_are_not_hits(self):
        for text in (self.case["question"], self.case["facts"][0]["claim"]):
            self.trace["hits"][0]["text"] = text
            self.assertEqual(self.audit()["failures"], ["retrieval"])

    def test_exact_citation_is_required(self):
        for bad in ([], ["f1"], ["f1", "f2"], ["f2", "f2"]):
            self.trace["answer"]["citations"] = bad
            self.assertEqual(self.audit()["failures"], ["citations"])

    def test_no_target_requires_observed_empty_search(self):
        self.case.update(target=None, answers=["Insufficient evidence."])
        self.trace["answer"] = {
            "abstained": True,
            "text": "Insufficient evidence.",
            "citations": [],
        }
        self.assertEqual(self.audit()["failures"], ["retrieval"])
        self.trace["hits"] = []
        self.assertTrue(self.audit()["passed"])
        del self.trace["hits"]
        self.assertEqual(self.audit()["failures"], ["retrieval"])

    def test_explicit_no_facts_and_missing_facts_differ(self):
        self.case.update(target=None, facts=[], answers=["Unknown."])
        self.trace.update(
            facts=[],
            index=[],
            hits=[],
            answer={"abstained": True, "text": "Unknown.", "citations": []},
        )
        self.assertTrue(self.audit()["passed"])
        for stage in ("facts", "index", "hits"):
            trace = self.trace.copy()
            del trace[stage]
            self.assertFalse(audit_memory(self.case, trace)["passed"])

    def test_each_missing_stage_blocks(self):
        for field in self.trace:
            trace = self.trace.copy()
            del trace[field]
            with self.subTest(field=field):
                self.assertFalse(audit_memory(self.case, trace)["passed"])
        self.assertFalse(audit_memory(self.case, {})["passed"])

    def test_oracle_cannot_cut_a_word_or_number_or_quote_the_query(self):
        for quote, text in [
            ("approved", "unapproved"),
            ("10", "100"),
            ("10", "10.5"),
            ("10", "-10"),
            ("10", "10 000"),
            ("10", "10\u202f000"),
            (self.case["question"], self.case["question"]),
        ]:
            with self.subTest(text=text):
                self.case["sources"][0]["text"] = text
                self.case["facts"][0]["quote"] = quote
                with self.assertRaises(ValueError):
                    self.audit()

    def test_oracle_must_be_grounded(self):
        for bad in (
            dict(self.case, target="nonexistent"),
            dict(self.case, sources=[]),
            dict(self.case, facts=[dict(self.case["facts"][1], quote="fabricated")]),
            dict(self.case, answers=[]),
            dict(self.case, answers=[self.case["question"]]),
            dict(
                self.case,
                facts=[dict(self.case["facts"][1], claim=self.case["question"])],
            ),
            dict(self.case, facts=self.case["facts"] * 2),
        ):
            with self.assertRaises(ValueError):
                audit_memory(bad, self.trace)

    def test_strict_schema_errors_exclude_raw_values(self):
        marker = "sensitive-example"
        for bad in (
            dict(self.trace, complete=1),
            dict(self.trace, answer=dict(self.trace["answer"], abstained=0)),
            dict(self.trace, answer=None),
            dict(self.trace, index=None),
            dict(self.trace, extra=marker),
            dict(self.trace, hits=[{"id": marker, "text": ""}]),
            dict(self.trace, facts=self.trace["facts"] * 2),
        ):
            with self.assertRaises(ValueError) as err:
                audit_memory(self.case, bad)
            self.assertNotIn(marker, str(err.exception))

    def test_example_does_not_depend_on_specific_fixture_ids(self):
        self.case["facts"][1]["id"] = self.case["target"] = "new-record"
        self.trace["facts"][1]["id"] = "new-record"
        self.trace["index"][2]["id"] = "new-record"
        self.trace["hits"][0]["id"] = "new-record"
        self.trace["answer"]["citations"] = ["new-record"]
        self.assertTrue(self.audit()["passed"])


class GraderChallengeTests(unittest.TestCase):
    def test_default_and_equivalent_grader_match_all_expectations(self):
        report = memory_challenge()
        self.assertTrue(report["reproduced"])
        self.assertEqual(report["passed"], report["total"])
        self.assertEqual(report["total"], len(report["cases"]))
        self.assertEqual(
            report, memory_challenge(lambda c, t: audit_memory(c, t)["passed"])
        )
        self.assertEqual(
            {k for k, v in report["cases"].items() if v["expected"]},
            {"valid", "alternate_answer", "valid_abstention", "valid_no_facts"},
        )

    def test_weak_answer_only_grader_gets_caught(self):
        report = memory_challenge(
            lambda c, t: t.get("answer", {}).get("text") in c["answers"]
        )
        self.assertFalse(report["reproduced"])
        for name in (
            "forgotten_write",
            "misbound_index",
            "negation_removed",
            "stale",
            "query_echo",
            "missing_facts",
        ):
            self.assertIn(name, report["failures"])
        for name in (
            "entity_switch",
            "date_switch",
            "answer_negation",
            "unsupported_answer",
        ):
            self.assertNotIn(name, report["failures"])

    def test_always_accept_or_reject_fails_and_errors_never_count_as_rejections(self):
        for value in (True, False):
            self.assertFalse(memory_challenge(lambda c, t: value)["reproduced"])

        def broken(case, trace):
            raise RuntimeError("hidden details")

        for grader in (broken, lambda c, t: "no", lambda c, t: 0):
            report = memory_challenge(grader)
            self.assertEqual(report["passed"], 0)
            self.assertNotIn("hidden details", json.dumps(report))

    def test_callback_mutations_cannot_relabel_following_trials(self):
        def destructive(case, trace):
            result = audit_memory(case, trace)["passed"]
            case.clear()
            trace.clear()
            return result

        self.assertTrue(memory_challenge(destructive)["reproduced"])


if __name__ == "__main__":
    unittest.main()
