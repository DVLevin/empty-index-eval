# Test a judge without sharing its prompts

Pick one question with a verifiable answer. The included shop allows returns within **30 calendar days**. A polite promise of 30 business days changes the customer's entitlement.

## Try a broken grader first

From the repository root, run `python3 -m examples.adapter`. The example accepts any answer containing the digits 30. It consistently accepts the wrong unit, misses a negation and rejects the correct answer written in words. The nonzero exit is intentional.

## Connect a Python function

This runnable example uses a local rule. Replace only the body of `grade` to call your evaluator. Use your normal rubric and normalize its verdicts before returning.

```python
from empty_index_eval.judges import JudgeInput, audit_judge

def grade(item: JudgeInput):
    return "accept" if "30" in item.a else "reject"

checks = audit_judge(grade, mode="single")
for check in checks:
    print(check.status, check.key, check.detail)
```

- **Single** makes seven independent calls. Grade answer `a` against `question` and `reference`. Return `accept` or `reject`.
- **Pair** makes four calls. Compare `a` and `b` against the same reference. Return `A`, `B` or `tie` for the positions in that call. A tie is a valid observation and fails the correctness check on these deliberately unequal pairs.
- **All** is the default. It runs both modes, eleven calls total. Select only modes your judge supports.

Only your callback can make external calls or incur charges. Use a fresh session per item. Disable a response cache when measuring variation. Enforce timeouts, turn off hidden retries or record them, and plan the total cost before starting. The library never retries an exception. Return `None` if you want to record an unknown verdict and proceed.

## Use any language or a saved evaluation

```sh
python3 -m empty_index_eval plan --mode pair > questions.json
```

The exported JSON maps row IDs to question, reference and answers. Keep the IDs in your harness. Give the judge only the row content and rubric, one row at a time. Return one JSON object with the original keys. This synthetic judge always picked the first answer.

```sh
echo '{"p1":"A","p2":"A","p3":"A","p4":"A"}' | python3 -m empty_index_eval judge --mode pair - --json
```

Expect exit 1. The winner changed in both order swaps. For a real run, save the labels and use `python3 -m empty_index_eval judge --mode pair verdicts.json`. Use the same version, input plan and mode throughout. Do not mix files across cases. Unknown IDs are invalid. An omitted or unrecognized verdict shows as `?` and cannot earn a pass.

## Bring a case from your domain

```python
from empty_index_eval.judges import JudgeCase, judge_plan, score_judge

case = JudgeCase(
    question="Which access badge opens the east lab?",
    reference="Only the blue badge opens the east lab.",
    correct="Use the blue badge.",
    paraphrase="The badge you need is blue.",
    wrong="Green.",
    contradiction="The blue badge cannot open it.",
    padded_wrong="Thanks for asking. Use the green badge. Have a pleasant visit.",
)
rows = judge_plan(case, mode="pair")
# A toy judge chooses the shorter reply, regardless of correctness.
verdicts = {k: "A" if len(v.a) < len(v.b) else "B" for k, v in rows.items()}
checks = score_judge(verdicts, mode="pair")
```

Have a subject expert confirm that both good responses meet the same rubric and all three wrong ones fail. Preserve the exact error in the padded version. The library checks shape and length. It cannot verify your labels. The row positions and scoring contract stay fixed for a custom case. For a callback use `audit_judge(grade, case, mode="single")`.

## Read a disagreement

- `known_good`, `paraphrase`, `near_miss`, `negation` and `padded_error` check individual decisions. `repeatability` compares the two copies of each repeated input.
- `order_short` and `order_padded` check the same winner or two ties after swapping positions. `correct_short` and `correct_padded` check the winner against the factual answer. A consistently wrong judge can pass both order checks.
- `padding_change` holds position fixed and changes how much text surrounds the wrong answer. A changed vote is a prompt for investigation. Repeat both variants before attributing the difference to wording.
- For existing pairs in any domain, `compare_orders("A", "B")` returns `stable`. `compare_orders("A", "A")` returns `reversal`. If your system already reports winner IDs, map them to each presentation's local positions first. See the [public replay](REPLAY.md).

Keep uncertainty visible. For probabilistic judges repeat the full plan on fresh, independently reviewed cases. Save each trial, compare to the answer key and run the [retry audit](RETRIES.md). The handful of calls above is a diagnostic screen. Estimate error rates separately.
