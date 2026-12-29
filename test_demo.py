"""The empty-index check, positive control, and failure cases for the grader."""

import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from demo import evidence_score, evaluate, leaky_score, retrieve, run
from fixtures import QUESTIONS, SCHEDULE


class RetrievalControls(unittest.TestCase):
    def test_empty_index_reproduces_the_false_perfect_score(self):
        stale, fresh, _, _ = run()
        self.assertEqual(stale.possible, 20)
        self.assertEqual((stale.documents, stale.returned), (0, 0))
        self.assertEqual((stale.leaky, stale.evidence), (20, 0))
        self.assertEqual((fresh.leaky, fresh.evidence), (0, 0))

    def test_every_question_retrieves_the_right_document_when_populated(self):
        for question in QUESTIONS:
            with self.subTest(question=question.prompt):
                hit = retrieve(question.prompt, SCHEDULE)
                self.assertIsNotNone(hit)
                self.assertEqual(hit.id, question.source_id)
                self.assertEqual(evidence_score(question, hit, SCHEDULE), 2)

    def test_removing_each_source_costs_exactly_two_points_even_with_history(self):
        with TemporaryDirectory() as state:
            path = Path(state)
            log = path / "recent.txt"
            log.write_text("\n".join(doc.text for doc in SCHEDULE), encoding="utf-8")
            for removed in SCHEDULE:
                with self.subTest(removed=removed.id):
                    index = tuple(doc for doc in SCHEDULE if doc != removed)
                    result = evaluate("one missing", index, path)
                    self.assertEqual(result.leaky, 20)
                    self.assertEqual(result.evidence, 18)

    def test_history_cannot_change_retrieval_credit(self):
        with TemporaryDirectory() as state:
            path = Path(state)
            for size in range(len(SCHEDULE) + 1):
                with self.subTest(size=size):
                    index = SCHEDULE[:size]
                    for history in (
                        "",
                        "A1 at 09:15",
                        " ".join(d.text for d in SCHEDULE),
                    ):
                        (path / "recent.txt").write_text(history, encoding="utf-8")
                        self.assertEqual(
                            evaluate("probe", index, path).evidence, 2 * size
                        )

    def test_half_and_full_controls(self):
        _, _, half, full = run()
        self.assertEqual((half.returned, half.leaky, half.evidence), (7, 20, 10))
        self.assertEqual((full.leaky, full.evidence), (20, 20))


class EvidenceChecks(unittest.TestCase):
    def test_copied_answers_in_wrong_source_get_no_credit(self):
        decoy = replace(SCHEDULE[0], id="unrelated")
        hit = retrieve(QUESTIONS[0].prompt, (decoy,))
        self.assertEqual(leaky_score(QUESTIONS[0], hit, ""), 2)
        self.assertEqual(evidence_score(QUESTIONS[0], hit, (decoy,)), 0)

    def test_old_version_of_same_id_cannot_be_substituted(self):
        old = SCHEDULE[0]
        updated = replace(old, text="Amber Comet now plays in A1 at 22:30.")
        self.assertEqual(evidence_score(QUESTIONS[0], old, (updated,)), 0)
        self.assertEqual(evidence_score(QUESTIONS[0], updated, (updated,)), 1)

    def test_room_name_is_a_whole_token(self):
        doc = replace(SCHEDULE[0], text="Amber Comet plays in A10 at 09:15.")
        self.assertEqual(evidence_score(QUESTIONS[0], doc, (doc,)), 1)

    def test_ambiguous_and_unknown_queries_abstain(self):
        self.assertIsNone(retrieve("Amber", SCHEDULE))
        self.assertIsNone(retrieve("No such show", SCHEDULE))


if __name__ == "__main__":
    unittest.main()
