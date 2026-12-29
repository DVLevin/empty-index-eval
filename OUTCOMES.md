# Automation reported 95% success. The records verify 60%.

A fictional support assistant marks 19 of 20 tickets successful. The support team checks what happened over the first seven days. It can verify **12 fixes**, and even if both unknown cases succeed, the result can reach only **14/20 (70%)**.

| What the support ledger shows | Cases | How they count |
| --- | ---: | --- |
| Fixed by day seven, with no reopening or compensatory refund | 12 | Verified successes |
| Reopened | 3 | Known failures |
| Refunded after an attempted fix | 2 | Known failures |
| Still unresolved at the deadline | 1 | Known failure |
| Missing receipt | 1 | Unknown |
| Only two days of follow-up | 1 | Unknown |

The ledger settles **18/20 (90%)** outcomes. Of the 19 positive automation claims, five contradict the records and two still lack evidence. The assistant correctly flagged the one unresolved ticket. Keep both unknowns in the denominator. The 60–70% range describes what the missing evidence could change in these 20 tickets. It says nothing about statistical uncertainty in a larger population.

## Run the example offline

```sh
python3 -m empty_index_eval outcomes --example > support.json
python3 -m empty_index_eval outcomes support.json --json
python3 -m empty_index_eval outcomes --challenge
```

The example audit exits **1** because six customers missed the target. The separate challenge exits **0** when the evaluator reproduces the expected results across the synthetic controls.

```python
from empty_index_eval.outcomes import audit_outcomes, outcome_challenge, outcome_example

batch = outcome_example()
report = audit_outcomes(batch)
assert report["automated_rate"] == 0.95
assert report["verified_rate"] == 0.60
assert report["verified_upper_rate"] == 0.70
assert report["false_success"] == 5
assert outcome_challenge()["reproduced"]

# Remove the entire evidence feed and keep every automation claim.
batch["receipts"] = []
missing = audit_outcomes(batch)
assert missing["status"] == "inconclusive"
assert missing["unknown"] == missing["planned"] == 20
assert missing["known_failure"] == 0
```

## Prepare a support audit

Choose a cohort that needs a **working fix**. Here a refund compensates for a failed repair. A returns queue where the customer requested a refund needs a different success rule. Freeze the planned cases, start times and measurement window before reviewing the results. Capture the automation declarations at decision time. Obtain the ledger records separately, including the reopen and payment history.

Use exactly these five fields. All timestamps are nonnegative Unix seconds in UTC. All numbers must be integers less than 2⁵³. Use opaque IDs without surrounding whitespace. Keep real records outside this repository.

| Field | Contract |
| --- | --- |
| `planned` | Nonempty list. Each row has `case_id`, `receipt_id` and `started_at`. Reserve the independent ledger key at enrollment. Each case must have started by the audit cutoff. |
| `automated` | Object mapping a planned case ID to a boolean from the assistant or judge. An absent key or `null` means no declaration was observed. |
| `receipts` | List of independent snapshots. Omit a row when no receipt exists. An empty list means no evidence was collected. |
| `horizon_hours` | Positive integer. Each window runs from its case start through the deadline, inclusive. The example uses 168 hours. |
| `as_of` | Audit cutoff. Use only evidence that was available by this instant. |

For a one-hour window starting at second 100, a valid receipt could look like this.

```json
{
  "case_id": "ticket-01",
  "receipt_id": "ledger-01",
  "started_at": 100,
  "source": "support_ledger",
  "through": 3700,
  "recorded_at": 3800,
  "complete": true,
  "resolved_at": 200,
  "reopened_at": null,
  "refunded_at": null
}
```

Match the first three fields to the plan exactly. Use `source: "support_ledger"` only for an independently obtained export. The source name alone cannot authenticate a record. Retain the earliest confirmed fix, first reopening and first compensatory refund. A later fix cannot erase an earlier reopening.

- `through` is the last instant the snapshot covers. `recorded_at` is when that snapshot became available. In the example above the cutoff must be at least 3800.
- Set `complete` to true only when the ledger covers **all three event types** continuously from the start through that instant. Then `null` means the event did not occur in that interval. If a feed has gaps, use `complete: false`.
- Every recorded event must lie between `started_at` and `through`. Events after the deadline have no effect on a valid window. A late fix leaves the case unresolved at the deadline.

## Read the decision

`audit_outcomes(batch)` returns aggregate counts, rates and fixed labels. `planned` is the denominator of every rate. `automated_observed` counts available declarations, and `automated_success` counts positive ones. `verified_success` requires a confirmed fix and full follow-up without an in-window reversal. `coverage` is the share of cases with either a verified fix or a known failure. `verified_upper_rate` adds every unknown to the verified numerator before dividing.

Each case occupies exactly one category in `breakdown`. An observed in-window refund takes precedence over a reopening. Either is decisive even before the deadline when the receipt is complete through that event. A case with full coverage and no timely fix is `unresolved`. These three categories sum to `known_failure`. Positive automation claims on those cases count as `false_success`. Positive claims on unknown cases count separately as `unverified_success`.

| Unknown category | What to check |
| --- | --- |
| `missing`, `untrusted`, `mismatched` | Retrieve the independent record and check the receipt key and start time. An agent or judge assertion cannot verify itself. |
| `invalid_time`, `future` | Check event order, coverage and whether the receipt was recorded after the cutoff. |
| `incomplete` | Restore continuous coverage of all three event types. |
| `pending`, `stale` | Wait until the deadline if it is still ahead. If it has passed, collect a snapshot covering the whole window. |

The default gate is strict. Any known failure gives `status="fail"` and exit 1. Otherwise an unknown outcome or missing automation declaration gives `"inconclusive"` and exit 2. Only `"pass"` gives `passed=True` and exit 0. This requires a verified fix for every planned case and complete declaration coverage. A negative automation declaration can coexist with a verified fix. This check measures customer outcomes and does not attribute the fix to automation or estimate its causal effect.

Invalid structures raise `ValueError` and exit 2 in the CLI. This includes unexpected fields, unplanned cases, duplicate case IDs or reused receipt IDs within either list. The report and validation errors omit submitted IDs. Verify provenance and completeness upstream. The audit cannot detect a forged export or cases excluded before the plan was supplied.
