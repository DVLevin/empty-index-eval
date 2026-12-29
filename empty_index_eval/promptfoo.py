"""Read a single Promptfoo CLI v3 JSON export against an independent plan."""

__all__ = ["import_promptfoo"]


def _text(x):
    return isinstance(x, str) and bool(x.strip())


def _mapping(x):
    if not isinstance(x, dict):
        raise ValueError("Expected an object in the Promptfoo export")
    return x


def _validate(plan):
    fields = {
        "run_id",
        "provider",
        "prompt_id",
        "attempts",
        "positive",
        "negative",
        "label_source",
        "planned",
    }
    if not isinstance(plan, dict) or plan.keys() != fields:
        raise ValueError("Expected a complete Promptfoo plan, see PROMPTFOO.md")
    if not all(_text(plan[k]) for k in ("run_id", "prompt_id", "label_source")):
        raise ValueError("Specify a nonblank run ID, prompt ID and label source")
    provider = plan["provider"]
    if (
        not isinstance(provider, dict)
        or provider.keys() != {"id", "label"}
        or not _text(provider["id"])
        or not isinstance(provider["label"], str)
    ):
        raise ValueError("Expected provider with a nonblank id and string label")
    yes, no = plan["positive"], plan["negative"]
    if not (
        type(yes) is type(no)
        and yes != no
        and (
            (_text(yes) and _text(no))
            or type(yes) is bool
            or (type(yes) is int and max(abs(yes), abs(no)) < 2**53)
        )
    ):
        raise ValueError(
            "Use two distinct strings, booleans or safe integers as outputs"
        )
    labels, n = plan["planned"], plan["attempts"]
    if (
        not isinstance(labels, dict)
        or not labels
        or any(not _text(k) or type(v) is not bool for k, v in labels.items())
    ):
        raise ValueError("Expected independent boolean labels keyed by case ID")
    if type(n) is not int or n < 1 or n * len(labels) > 1_000_000:
        raise ValueError("Plan one or more attempts, at most one million total slots")


def _vote(row, plan):
    # Promptfoo v0.128.0 ResultFailureReason: 0 NONE, 1 ASSERT, 2 ERROR.
    # An assertion can fail on an otherwise valid binary output.
    reason = row.get("failureReason")
    if type(reason) is not int or reason not in (0, 1, 2):
        raise ValueError("Unknown Promptfoo failure reason")
    if reason == 2 or (reason == 0 and row.get("error")) or row.get("response") is None:
        return None
    response = _mapping(row["response"])
    if response.get("error") or response.get("isRefusal"):
        return None
    if response.get("cached"):
        raise ValueError("Use --no-cache to collect separate votes")
    value = response.get("output")
    if value is None:
        return None
    yes, no = plan["positive"], plan["negative"]
    if type(value) is not type(yes) or value not in (yes, no):
        raise ValueError("Output outside the plan's binary vocabulary")
    return value == yes


def import_promptfoo(plan: dict, export: dict) -> dict:
    """Return policy inputs in planned order, preserving missing and failed slots.

    Each row needs vars.run_id and vars.case_id. Use either vars.attempt
    (one-based) or native repeatIndex (zero-based). Never infer votes from
    assertion success, score or file order. See PROMPTFOO.md for the schema.
    """
    _validate(plan)
    body = _mapping(_mapping(export).get("results"))
    rows = body.get("results")
    if (
        not _text(export.get("evalId"))
        or type(body.get("version")) is not int
        or body["version"] != 3
        or not isinstance(rows, list)
    ):
        raise ValueError(
            "Expected Promptfoo CLI v3 JSON with evalId and results.results"
        )
    prompts = body.get("prompts")
    provider = plan["provider"]
    if (
        not isinstance(prompts, list)
        or len(prompts) != 1
        or _mapping(prompts[0]).get("id") != plan["prompt_id"]
        or prompts[0].get("provider") != (provider["label"] or provider["id"])
    ):
        raise ValueError("Use one prompt and provider matching the plan")
    metrics = _mapping(prompts[0].get("metrics", {}))
    hits = metrics.get("testCacheHitCount", 0)
    if type(hits) is not int or hits != 0:
        raise ValueError("Expected no cache hits in the prompt summary")
    n = plan["attempts"]
    repeat = _mapping(export.get("runtimeOptions")).get("repeat")
    if type(repeat) is not int or repeat not in (1, n):
        raise ValueError("Native repeat count conflicts with the plan")
    votes = {key: [None] * n for key in plan["planned"]}
    seen = set()
    row_ids = set()
    groups = {}
    owners = {}
    for row in rows:
        meta = _mapping(_mapping(row).get("vars"))
        # A partial rewrite of row.vars could reorder or relabel decisions
        # while leaving the source test in the same file unchanged.
        test_case = _mapping(row.get("testCase", {}))
        if "vars" in test_case:
            original = _mapping(test_case["vars"])
            for key in ("run_id", "case_id", "attempt"):
                if (
                    (key in original) != (key in meta)
                    or type(original.get(key)) is not type(meta.get(key))
                    or original.get(key) != meta.get(key)
                ):
                    raise ValueError(
                        "Test case identifiers conflict with result variables"
                    )
        case = meta.get("case_id")
        if "id" in row:
            if not _text(row["id"]) or row["id"] in row_ids:
                raise ValueError("Invalid or duplicate Promptfoo result ID")
            row_ids.add(row["id"])
        if (
            row.get("evaluationId", export["evalId"]) != export["evalId"]
            or meta.get("run_id") != plan["run_id"]
            or not _text(case)
            or case not in votes
            or row.get("promptId") != plan["prompt_id"]
            or row.get("provider") != provider
        ):
            raise ValueError("Unplanned case, run, prompt or provider")
        if repeat == 1:
            attempt = meta.get("attempt")
            if (
                type(attempt) is not int
                or "repeatIndex" in row
                or "repeatGroupId" in row
            ):
                raise ValueError("Expected one integer vars.attempt per explicit vote")
            slot = attempt - 1
        else:
            slot, group = row.get("repeatIndex"), row.get("repeatGroupId")
            if "attempt" in meta or type(slot) is not int or not _text(group):
                raise ValueError("Expected native repeatIndex and repeatGroupId only")
            if (
                groups.setdefault(case, group) != group
                or owners.setdefault(group, case) != case
            ):
                raise ValueError("Expected one repeat group per planned case")
        if not 0 <= slot < n or (case, slot) in seen:
            raise ValueError("Duplicate or out-of-range attempt")
        seen.add((case, slot))
        votes[case][slot] = _vote(row, plan)
    return {"planned": plan["planned"].copy(), "votes": votes}
