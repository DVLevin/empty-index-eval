# Which decisions would reach customers?

A support team sees **4/4** successful tasks because each eventually passed. The customer saw one decision. Decide when to act, when to call again and when to hand a case to a person. Then replay that rule against independently reviewed decisions.

[Compare rules in your browser](https://dvlevin.github.io/empty-index-eval/#decision) · [Import a Promptfoo export](PROMPTFOO.md) · [Run a team review](ADOPTION.md)

## Try the installed library

```sh
empty-index-eval example > votes.json
empty-index-eval policy votes.json --rule agree2 --costs 1 10 100 --rows
```

**Expect exit 1.** The first two refund votes agree on the wrong decision. The exchange and delivery votes split. The receipt votes agree with the reference. If a team can review only one case, add `--max-reviews 1` to flag that capacity problem as well.

| Rule on these four cases | Calls | Correct automatic | Wrong automatic | Human reviews | Modeled units |
| --- | ---: | ---: | ---: | ---: | ---: |
| `first` takes the first vote | 4 | 2 | 2 | 0 | 204 |
| `agree2` sends a split to a person | 8 | 1 | 1 | 2 | 128 |
| `majority3` always takes three votes | 12 | 2 | 2 | 0 | 212 |
| `tiebreak` uses vote three only after a split | 10 | 2 | 2 | 0 | 210 |

Here each call costs 1 unit, each review 10 and each automatic mistake 100. Reviewing splits costs 8 + 20 + 100 = 128. Always taking three votes saves two reviews but produces one more wrong decision. The two strategies break even when an automatic mistake costs **16 units**, holding everything else fixed. The tiebreak rule saves two calls relative to always taking three votes.

These are modeled costs on four fictional cases. Human resolution and errors during review remain unknown. Compare actual staff time and billing against verified resolutions separately. Never issue real refunds or rerun side effects in this exercise.

## Supply your own votes

```json
{
  "planned": {"return-a": true, "return-b": false, "return-c": true},
  "votes": {
    "return-a": [false, false, true],
    "return-b": [true, false, false],
    "return-c": [null, true, true]
  }
}
```

1. **Write the answer key first.** A reviewer records the decision each case should receive under a named policy. Here true means approve, false means decline. Keep the original plan, release identifier, examples and reviewer evidence together. The library cannot detect an incorrect key or a case omitted from both files.
2. **Preserve raw decisions.** Record the model's actual vote in each slot. A correct decline is false against a false label. The [retry audit](RETRIES.md) takes a different input, where true means the trial met expectations. Never pass those correctness flags as raw votes.
3. **Keep gaps.** Missing rows, trailing votes and explicit nulls count as missing when a rule needs them. A later vote cannot replace a missing one. Extra votes after the stopping point are ignored for the decision. Every supplied value must still be boolean or null. Unknown IDs, empty plans and numeric stand-ins fail validation.
4. **Freeze the rule and budget.** Use the same ordered calls on the same inputs. A majority of three requires all three observations, even if the first two agree. A tiebreak needs a third only on a known split. Collect a new run if the policy changes prompts, tool calls or downstream state. Validate the chosen rule on held-out cases.

```python
from empty_index_eval.policy import Costs, replay_policy

batch = {"planned": {"a": False, "b": True}, "votes": {"a": [False, False], "b": [True, False]}}
report = replay_policy(batch, rule="agree2", costs=Costs(1, 10, 100), max_reviews=1)
assert report["correct"] == 1 and report["review"] == 1
assert report["modeled_cost"]["total"] == 14
assert report["status"] == "pass"
```

## Enforce a decision rule in CI

Choose limits **before** the evaluation. The default rule is `agree2`, the default maximum wrong count is zero and review capacity is unlimited unless set. Limits use counts over the supplied case mix. One small passing sample cannot establish a future error rate.

| Exit | Report |
| --- | --- |
| 0 | All required evidence is available, at least one decision was automatic and both limits held. |
| 1 | A known automatic error count or review count exceeded its limit. Known violations take priority over missing observations. |
| 2 | Input is invalid, a required vote is missing, or no automatic decisions were observed and no limit failed. |

Use `--json` to read `correct`, `wrong`, `review`, `missing`, `automatic`, `cases`, `status`, `reasons` and limits. The four exclusive outcome counts add up to the number of cases. Add `--rows` locally for 1-based positions in the planned object's iteration order. Preserve that order when tracing a row. IDs, labels and vote contents stay out of the report.

`requested_slots` counts the votes required by the rule. `observed_votes` counts known values among those slots. On an unresolved tiebreak prefix the third slot cannot yet be determined. `modeled_cost` is null until all required observations and three explicit unit prices are supplied. Choose one integer scale such as cents for the call, review and automatic mistake. These are scenario estimates. Retries inside an adapter, overhead and the original evaluation's unused calls can still cost money.

## Try to break the summary

```sh
empty-index-eval challenge
empty-index-eval example --history reviews | empty-index-eval policy - --rows
```

The `pilot`, `errors` and `reviews` examples have exactly the same [retry checks](RETRIES.md). Under `agree2`, the last example has no wrong automatic decisions and sends three cases to a person. A team that has capacity for two should reject that plan. From a checkout, run `python3 -m examples.histories`. This [enumeration](examples/histories.py) finds **144** different histories matching all four checks out of the 4,096 possible complete binary histories. This counts possibilities without assigning probabilities.
