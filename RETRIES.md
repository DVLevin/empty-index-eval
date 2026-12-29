# Did the judge get it right on the first try?

**Both cases passed at least once. Only one passed every time.** If the customer gets one answer, a report that selects the best of three attempts can hide a failure the customer would see.

Imagine a shop testing its refund assistant. A reviewer labels one response as an unsupported promise and another as a correct explanation. The automated judge should reject the first and accept the second. The team runs each judgment three times with the same inputs and a fresh session.

Save this fictional example as `runs.json`.

```json
{
  "planned": ["a", "b"],
  "runs": 3,
  "results": {
    "a": [false, false, true],
    "b": [true, true, true]
  }
}
```

```sh
python3 -m empty_index_eval retries runs.json
```

The example intentionally fails. The judge accepted the unsupported promise twice before rejecting it. The same six judgments tell three stories.

| Decision rule | Cases meeting the rule | Question answered |
| --- | ---: | --- |
| First try | 1/2 | What happened on the first attempt? |
| Any try | 2/2 | Was there ever a correct decision? |
| Every try | 1/2 | Did the judge get the case right every time? |

If the live process retries, check how it decides when to stop. Selecting the correct attempt after seeing the answer key can overstate what that process delivers. Use a [single-run trace](TRACE.md) to investigate repeated work and cost within one attempt.

## Connect your own results

Export the plan before execution. Use the same inputs, rubric and expected outcome across repetitions. Reset judge state between trials and preserve the original order. Keep prompts and customer material out of this file.

- `planned` lists unique, nonblank string IDs for the scheduled cases. Use one opaque ID per case.
- `runs` is the scheduled number of attempts per case, including the first. It must be an integer from 2 through 9,007,199,254,740,991.
- `results` maps each recorded ID to an ordered array. Enter `true` when the decision matches the answer key, including a correct rejection. Enter `false` for an incorrect decision. An all-false row means every attempt missed the expected outcome.
- Use `null` for an unknown result. Preserve the slot of a missing first or middle attempt. Missing rows and trailing slots also count as unknown. Do not drop a case when it times out. If a timeout itself violates the written policy, record a failure.
- Extra fields, unplanned IDs, repeated planned IDs, extra attempts and nonboolean scores such as `0` or `1` are invalid. Reject duplicate JSON keys before converting to a Python dictionary.

```python
from empty_index_eval.retries import audit_retries

batch = {
    "planned": ["a", "b"],
    "runs": 3,
    "results": {"a": [False, False, True], "b": [True, True, True]},
}
for check in audit_retries(batch):
    print(check.key, check.status, check.detail)
```

## Read the checks

| Check | What to investigate |
| --- | --- |
| `coverage` | Compare recorded trials with the original plan. A missing result leaves coverage inconclusive. |
| `consistency` | Locate cases with both successful and unsuccessful judgments. Check whether the rubric leaves room for disagreement. |
| `retry_masking` | Compare first, any and every try. A gap between any and every means the best attempt hides a failure. |
| `expected_outcome` | Review each known miss, even when the judge was consistently wrong. |

The middle two checks describe the same disagreement from two angles. Count it once when prioritizing fixes. Missing evidence prevents every check from passing until the record is complete. An observed violation still fails. A range such as `1-2/2` means at least one of two planned cases met the rule and the other is unresolved.

Results summarize the supplied trials. A small sample cannot establish a future success rate, infer the cause of variation or prove that the plan included every production case. Agree on a representative evaluation set and release criteria before acting on the counts.

## Inspect the counts directly

With `--json`, the `counts` object gives `cases`, `runs`, `mixed`, `passed`, `failed` and `missing`. The `first`, `any` and `every` fields hold inclusive [lower, upper] counts of cases, equal when fully known. In Python, `checks, counts = retry_report(batch)` from `empty_index_eval.retries` returns the same values. Use [policy replay](POLICY.md) for the actual votes and the decision a customer would receive.
