# Test a grader you already use

Start with two cases you can settle independently. Give your grader one valid item it should accept and one plausible mistake it should reject. Write the expected answers down before you run it. A grader that rejects everything should fail the first case.

## Try it with saved decisions

Copy the following line into a terminal after [installation](README.md#install).

```sh
echo '{"plan":{"valid":true,"expired":false},"verdicts":{"valid":true,"expired":true}}' | empty-index-eval suite - --json
```

The example exits **1**. The second row is a false acceptance. Set the second verdict to `false` and both cases pass. Delete the second verdict and the result is inconclusive, even though rejection was expected. To use a file, save the JSON object as `cases.json` and run `empty-index-eval suite cases.json --json`.

| Result | Exit | Meaning |
| --- | ---: | --- |
| pass | 0 | All planned decisions matched |
| fail | 1 | At least one decision was wrong. Look at missing rows too. |
| inconclusive | 2 | Some observed decisions cannot be established and no wrong decision was proven |
| invalid input | 2 | No trustworthy comparison could run. Read the error on stderr. |

A valid JSON report goes to stdout. Only a **0** clears the check. The plan must contain at least one boolean expectation. Use distinct, nonblank string IDs without surrounding whitespace. Unexpected IDs or duplicate keys invalidate the input. Omitted verdicts count as missing, JSON null counts as unknown, and non-boolean verdicts count as errors. A confidence such as `0.98` counts as a row error. Only submit a boolean after applying a threshold agreed in advance. Use UTF-8 JSON up to 8 MiB with finite numbers. Row numbers start at one in the original plan order.

## Use your own Python function

```python
from empty_index_eval.suite import audit_suite

plan = {"live": True, "expired": False}
records = {"live": {"expiry": 200}, "expired": {"expiry": 99}}

def is_current(record):
    return record["expiry"] >= 100

report = audit_suite(plan, records, is_current)
assert report["matched"] == 2 and report["passed"]
assert audit_suite(plan, records, lambda record: True)["false_accept"] == 1
assert audit_suite(plan, {}, is_current)["status"] == "inconclusive"
```

Your callback receives one observation, with no plan or expected label supplied. Return a Python boolean, or `None` if you cannot decide. A missing row or a null observation skips the callback. A callback exception counts as an error. The report contains positions and counts and omits payloads, identifiers and exception messages. Your callback runs in your process and controls its own logs and network access.

For real use, store the plan separately, keep a record of how each verdict was obtained, and test common mistakes and rare expensive ones separately. A perfect result covers just the cases you selected. This comparison cannot authenticate a file or tell whether someone chose the labels after seeing the results. [Bind saved runs to their inputs](BINDING.md) when you need that check.

[Try two worked examples with deliberately weak graders](FIELD_CASES.md) · [Check whether an action actually worked](OUTCOMES.md)
