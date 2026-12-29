"""Example of connecting a local judge without giving it an answer key."""

from empty_index_eval.judges import JudgeInput, audit_judge


def grade(item: JudgeInput) -> str:
    """An intentionally weak proxy for a correct answer."""
    return "accept" if "30" in item.a else "reject"


if __name__ == "__main__":
    results = audit_judge(grade, mode="single")
    for result in results:
        print(result.status.upper(), result.key, result.detail)
    raise SystemExit(1 if any(r.status != "pass" for r in results) else 0)
