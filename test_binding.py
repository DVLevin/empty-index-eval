"""A valid-looking result from another run must never silently pass in strict mode."""

import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import patch

from empty_index_eval.binding import bound_plan, collect_bound, score_bound
from empty_index_eval.judges import (
    RETURNS,
    JudgeCase,
    JudgeInput,
    judge_plan,
    score_judge,
)

META = {"judge_build": "local-4", "rubric": "window-v3", "run_id": "trial-ñ-1"}


def correct(item):
    valid = item.a in (RETURNS.correct, RETURNS.paraphrase)
    if item.b is None:
        return "accept" if valid else "reject"
    return "A" if valid else "B"


class BindingTests(unittest.TestCase):
    def test_blind_inputs_and_json_roundtrip(self):
        for mode in ("single", "pair", "all"):
            rows = judge_plan(mode=mode)
            plan = bound_plan(META, mode=mode)
            self.assertEqual(set(plan), {"plan_id", "rows"})
            self.assertEqual(plan["rows"], {k: asdict(v) for k, v in rows.items()})
            self.assertNotIn(META["judge_build"], json.dumps(plan))
            seen = []

            def grade(item):
                self.assertIsInstance(item, JudgeInput)
                seen.append(item)
                return correct(item)

            saved = json.loads(json.dumps(collect_bound(grade, META, mode=mode)))
            self.assertEqual(list(rows.values()), seen)
            self.assertEqual(saved["plan_id"], plan["plan_id"])
            self.assertEqual(saved.keys(), {"plan_id", "verdicts"})
            expected = dict(reversed(list(META.items())))
            checks = score_bound(saved, expected, mode=mode)
            self.assertEqual({c.status for c in checks}, {"pass"})

    def test_stale_results_would_have_passed(self):
        def badge(good, bad):
            return JudgeCase(
                "Which badge opens the door?",
                f"Only {good}.",
                good,
                f"Use {good}.",
                bad,
                f"Never {good}.",
                f"Please use {bad}.",
            )

        def prefer_red(row):
            return "A" if "red" in row.a else "B"

        red, blue = badge("red", "blue"), badge("blue", "red")
        old = collect_bound(prefer_red, META, red, mode="pair")
        fresh = collect_bound(prefer_red, META, blue, mode="pair")
        self.assertTrue(
            all(c.status == "pass" for c in score_judge(old["verdicts"], mode="pair"))
        )
        with self.assertRaisesRegex(ValueError, "mismatch"):
            score_bound(old, META, blue, mode="pair")
        self.assertEqual(
            {
                c.key
                for c in score_bound(fresh, META, blue, mode="pair")
                if c.status == "fail"
            },
            {"correct_short", "correct_padded"},
        )

    def test_every_field_build_mode_and_package_version_are_bound(self):
        saved = collect_bound(correct, META, mode="pair")
        for field in META:
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "mismatch"),
            ):
                score_bound(saved, META | {field: "changed"}, mode="pair")
        for field, value in asdict(RETURNS).items():
            changed = replace(RETURNS, **{field: value + "!"})
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "mismatch"),
            ):
                score_bound(saved, META, changed, mode="pair")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            score_bound(saved, META, mode="single")
        reordered = dict(reversed(list(judge_plan(mode="pair").items())))
        with patch("empty_index_eval.binding.judge_plan", return_value=reordered):
            with self.assertRaisesRegex(ValueError, "mismatch"):
                score_bound(saved, META, mode="pair")
        with patch("empty_index_eval.binding.__version__", "future-release"):
            with self.assertRaisesRegex(ValueError, "mismatch"):
                score_bound(saved, META, mode="pair")

    def test_bad_metadata_stops_before_collection(self):
        for meta in [
            None,
            [],
            {},
            META | {"extra": "ignore"},
            *[
                META | {k: value}
                for k in META
                for value in (None, True, 0, " ", [], {}, "\ud800")
            ],
        ]:
            with self.subTest(meta=meta), self.assertRaises(ValueError):
                collect_bound(lambda _: self.fail("Judge was called"), meta)

    def test_unbound_incomplete_and_malformed_results_are_rejected(self):
        saved = collect_bound(correct, META)
        answers = saved["verdicts"]
        for invalid in (
            answers,
            None,
            [],
            {},
            saved | {"extra": 1},
            saved | {"plan_id": None},
            saved | {"plan_id": "garbage"},
            {"verdicts": answers},
            {"plan_id": saved["plan_id"]},
        ):
            with self.assertRaises(ValueError):
                score_bound(invalid, META)
        for incomplete in (None, [], {}, answers | {"unknown": "A"}):
            with self.assertRaises(ValueError):
                score_bound(saved | {"verdicts": incomplete}, META)
        for key in answers:
            subset = answers.copy()
            del subset[key]
            with self.assertRaises(ValueError):
                score_bound(saved | {"verdicts": subset}, META)
            for bad in (
                None,
                "",
                True,
                1,
                {},
                [],
                "A" if key.startswith("s") else "accept",
            ):
                with self.assertRaises(ValueError):
                    score_bound(saved | {"verdicts": answers | {key: bad}}, META)

    def test_valid_tie_still_fails_correctness(self):
        saved = collect_bound(lambda _: "tie", META, mode="pair")
        results = score_bound(saved, META, mode="pair")
        self.assertEqual(
            {c.key for c in results if c.status == "fail"},
            {"correct_short", "correct_padded"},
        )

    def test_capture_before_callback_and_stop_on_first_error(self):
        changed = META.copy()

        def mutate(item):
            changed["run_id"] = "next"
            return correct(item)

        saved = collect_bound(mutate, changed)
        self.assertEqual(saved["plan_id"], bound_plan(META)["plan_id"])
        with self.assertRaises(ValueError):
            score_bound(saved, changed)
        seen = []
        with self.assertRaises(ValueError):
            collect_bound(seen.append, META)
        self.assertEqual(len(seen), 1)

        def unavailable(item):
            raise RuntimeError("offline")

        with self.assertRaises(RuntimeError):
            collect_bound(unavailable, META)

    def test_cli_checks_the_expected_case_and_job(self):
        def run(*args, data=None, expected=0):
            proc = subprocess.run(
                [sys.executable, "-B", "-m", "empty_index_eval", *args],
                input=json.dumps(data).encode(),
                capture_output=True,
                timeout=10,
            )
            self.assertEqual(proc.returncode, expected, proc.stderr)
            self.assertNotIn(b"Traceback", proc.stderr)
            self.assertNotIn(b"local-4", proc.stdout + proc.stderr)
            return proc.stdout

        with tempfile.TemporaryDirectory() as folder:
            meta = Path(folder) / "job.json"
            meta.write_text(json.dumps(META), encoding="utf-8")
            args = ["--mode", "pair", "--bind", str(meta)]
            plan = json.loads(run("plan", *args))
            self.assertEqual(plan, bound_plan(META, mode="pair"))
            saved = collect_bound(correct, META, mode="pair")
            run("judge", *args, "-", data=saved)
            run("judge", *args, "-", data=saved["verdicts"], expected=2)
            run("judge", *args, "--case", "near-copy", "-", data=saved, expected=2)
            run("plan", "--case", "near-copy", expected=2)
            run(
                "judge",
                "--case",
                "near-copy",
                "--mode",
                "pair",
                "-",
                data=saved["verdicts"],
                expected=2,
            )
            meta.write_text(json.dumps(META | {"run_id": "next"}), encoding="utf-8")
            run("judge", *args, "-", data=saved, expected=2)
            meta.write_text("{}", encoding="utf-8")
            run("plan", *args, expected=2)


if __name__ == "__main__":
    unittest.main()
