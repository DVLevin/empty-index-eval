"""Bind saved verdicts to a judge run to detect accidental file reuse."""

import json
from collections.abc import Callable
from dataclasses import asdict
from hashlib import sha256

from . import __version__
from .judges import RETURNS, JudgeCase, JudgeCheck, JudgeInput, judge_plan, score_judge


def _prepare(
    meta: dict, case: JudgeCase, mode: str
) -> tuple[str, dict[str, JudgeInput]]:
    if (
        not isinstance(meta, dict)
        or meta.keys() != {"judge_build", "rubric", "run_id"}
        or any(type(v) is not str or not v.strip() for v in meta.values())
    ):
        raise ValueError(
            "Supply exactly judge_build, rubric and run_id as nonempty strings."
        )
    if not isinstance(case, JudgeCase):
        raise ValueError("Use a JudgeCase for the expected case.")
    rows = judge_plan(case, mode=mode)
    # Bind the full case even when a subset of its fields appears in this mode.
    manifest = {
        "schema": "empty-index-eval/judge-plan/1",
        "version": __version__,
        "meta": meta,
        "mode": mode,
        "case": asdict(case),
        "rows": [(k, asdict(v)) for k, v in rows.items()],
    }
    encoded = json.dumps(
        manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    try:
        digest = sha256(encoded.encode("utf-8")).hexdigest()
    except UnicodeEncodeError:
        raise ValueError("Use valid Unicode in the case and run metadata.") from None
    return digest, rows


def bound_plan(meta: dict, case: JudgeCase = RETURNS, *, mode: str = "all") -> dict:
    """Export a plan ID and blind rows. Only the row contents go to the judge."""
    plan_id, rows = _prepare(meta, case, mode)
    return {"plan_id": plan_id, "rows": {k: asdict(v) for k, v in rows.items()}}


def _validate(item: JudgeInput, value: object) -> None:
    labels = ("accept", "reject") if item.b is None else ("A", "B", "tie")
    if type(value) is not str or value not in labels:
        raise ValueError("Each verdict must use a valid label for that row.")


def collect_bound(
    judge: Callable[[JudgeInput], str],
    meta: dict,
    case: JudgeCase = RETURNS,
    *,
    mode: str = "all",
) -> dict:
    """Identify the plan first. Stop on the first invalid verdict or callback error."""
    plan_id, rows = _prepare(meta, case, mode)
    verdicts = {}
    for key, item in rows.items():
        value = judge(item)
        _validate(item, value)
        verdicts[key] = value
    return {"plan_id": plan_id, "verdicts": verdicts}


def score_bound(
    data: dict,
    meta: dict,
    case: JudgeCase = RETURNS,
    *,
    mode: str = "all",
) -> list[JudgeCheck]:
    """Require the expected plan and every verdict before scoring correctness."""
    plan_id, rows = _prepare(meta, case, mode)
    if not isinstance(data, dict) or data.keys() != {"plan_id", "verdicts"}:
        raise ValueError("Expected a bound result with exactly plan_id and verdicts.")
    if data["plan_id"] != plan_id:
        raise ValueError("Plan mismatch. Collect fresh verdicts for the expected run.")
    verdicts = data["verdicts"]
    if not isinstance(verdicts, dict) or verdicts.keys() != rows.keys():
        raise ValueError("Expected exactly one verdict per planned row.")
    for key, item in rows.items():
        _validate(item, verdicts[key])
    return score_judge(verdicts, mode=mode)
