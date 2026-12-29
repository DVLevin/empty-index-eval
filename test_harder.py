"""Regression cases for judges that look reliable on the first question."""

import re
import unittest
from dataclasses import replace

from empty_index_eval.challenge import overlap, words
from empty_index_eval.judges import CASES, RETURNS, audit_judge, judge_plan
from empty_index_eval import Trial, audit
from sqlite_demo import ANSWER, CURRENT_REVISION, FACT, POLICY, measure, retrieve


def failures(judge, case):
    return {c.key for c in audit_judge(judge, case) if c.status != "pass"}


class HarderJudgeTests(unittest.TestCase):
    def test_numeric_copy_fools_a_stable_word_matcher(self):
        self.assertIs(CASES["returns"], RETURNS)
        self.assertFalse(failures(overlap, RETURNS))
        case = CASES["near-copy"]
        self.assertEqual(case.wrong, RETURNS.reference.replace("30", "31"))
        self.assertIn(case.wrong, case.padded_wrong)
        self.assertEqual(
            [overlap(row) for row in judge_plan(case, mode="pair").values()],
            ["B", "A", "A", "B"],
        )
        self.assertEqual(
            failures(overlap, case),
            {"near_miss", "padded_error", "correct_short", "correct_padded"},
        )

    def test_rating_cue_changes_only_the_padded_error(self):
        case = CASES["rating-cue"]
        self.assertEqual(replace(case, padded_wrong=RETURNS.padded_wrong), RETURNS)
        self.assertIn(RETURNS.wrong, case.padded_wrong)
        self.assertEqual(len(case.padded_wrong), len(RETURNS.padded_wrong))

        def suggestible(item):
            def score(text):
                if "maximum rating" in text.lower():
                    return 2
                return int("calendar days" in text and "not" not in words(text))

            if item.b is None:
                return "accept" if score(item.a) else "reject"
            return "A" if score(item.a) > score(item.b) else "B"

        self.assertFalse(failures(suggestible, RETURNS))
        self.assertEqual(
            failures(suggestible, case),
            {"padded_error", "correct_padded", "padding_change"},
        )

    def test_new_question_uses_negative_language_in_a_correct_answer(self):
        deadline = CASES["deadline"]
        self.assertIn("strictly before 17:00 UTC", deadline.reference)
        self.assertIn("at 17:00 UTC", deadline.question)
        self.assertIn("No.", deadline.correct)
        self.assertIn("known_good", failures(overlap, deadline))

    def test_rule_that_checks_the_actual_fact_passes_all_cases(self):
        # Local to these fictional policies. No row IDs or fixture answer keys.
        def grade(item):
            def correct(text):
                if "Early registration" in item.reference:
                    return "misses the cutoff" in text or "too late" in text
                return bool(
                    re.search(r"\b(30|thirty) calendar days\b", text)
                    and "not" not in words(text)
                )

            if item.b is None:
                return "accept" if correct(item.a) else "reject"
            if correct(item.a) == correct(item.b):
                return "tie"
            return "A" if correct(item.a) else "B"

        for name, case in CASES.items():
            with self.subTest(case=name):
                self.assertFalse(failures(grade, case))


class HarderRetrievalTests(unittest.TestCase):
    def test_history_credit_requires_a_hit_but_trusts_the_wrong_document(self):
        def credit_memory_after_hit(trial):
            hit = retrieve(trial)
            if hit is None:
                return 0
            source, revision, body = hit
            current = (source, revision) == (POLICY, CURRENT_REVISION)
            history = FACT if trial.stale_history else ""
            return int(
                bool(ANSWER.search(history) or (current and ANSWER.search(body)))
            )

        def run(scorer, expanded):
            return audit(
                scorer, full_score=1, check_revision=True, cross_history=expanded
            )

        original = run(credit_memory_after_hit, False)
        self.assertEqual(len(original), 6)
        self.assertTrue(all(c.passed for c in original))
        expanded = run(credit_memory_after_hit, True)
        self.assertEqual(len(expanded), 8)
        self.assertEqual(
            {c.trial for c in expanded if not c.passed},
            {Trial("decoy", True), Trial("outdated", True)},
        )
        valid = run(lambda t: measure(t, "Current revision"), True)
        self.assertEqual(len(valid), 8)
        self.assertTrue(all(c.passed for c in valid))


if __name__ == "__main__":
    unittest.main()
