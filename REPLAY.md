# The verdict changed in 782 of 4,796 valid pairs

Imagine choosing a support assistant by asking an AI judge which of two replies is better. If you show the same replies in reverse order, do you still pick the same one?

We replayed the recorded verdicts in the [July 2023 LMSYS MT-Bench snapshot](https://huggingface.co/spaces/lmsys/mt-bench/blob/6e465b26cb18b64e48b3858d54ac655736cf07b6/data/mt_bench/model_judgment/gpt-4_pair.jsonl). Each pair contains two GPT-4 judgments, one for each order. We used the published labels and made no new model calls.

| What happened across both presentations | Pairs |
| --- | ---: |
| Same winner | 3,625 |
| Tie both times | 389 |
| Opposite winners | 413 |
| Winner in one order, tie in the other | 369 |
| At least one error label | 4 |
| **Total** | **4,800** |

**16.3% changed verdict** among pairs with two valid labels. That includes 413 reversals and 369 changes involving a tie. Restricting the question to pairs with a winner in both orders, **413 of 4,038 (10.2%)** reversed. Keeping these counts separate matters when a tie sends the decision to a human.

## What to do before choosing a system

Keep answer identities fixed, score both orders and report ties and errors separately. Repeat each order on a sample to estimate how much the judge changes its mind even with identical inputs. Have reviewers check disagreements against the rubric before using a narrow score difference to choose a supplier.

This historical sample covers 80 questions, two turns and 30 models compared with a common GPT-3.5 Turbo baseline. The rows share questions and models. Two judgments per pair cannot isolate the effect of order from other variation. A consistent winner can still be wrong. The figures describe this snapshot only. See [Zheng et al., 2023](https://arxiv.org/abs/2306.05685) for the benchmark and its limitations.

## Reproduce the counts

From the repository root with Python 3.10+ and curl, download the public file outside the checkout. The [example](examples/mt_bench.py) reads it locally, checks the exact byte size and SHA-256 before parsing, and prints aggregate counts only.

```sh
work=$(mktemp -d)
curl --fail --location --proto '=https' --max-filesize 48043462 \
  --output "$work/gpt-4_pair.jsonl" \
  'https://huggingface.co/spaces/lmsys/mt-bench/resolve/6e465b26cb18b64e48b3858d54ac655736cf07b6/data/mt_bench/model_judgment/gpt-4_pair.jsonl'
python3 -m examples.mt_bench "$work/gpt-4_pair.jsonl"
```

[The published scoring code](https://huggingface.co/spaces/lmsys/mt-bench/blob/6e465b26cb18b64e48b3858d54ac655736cf07b6/common.py#L313-L324) already converts positions to model identities. Our adapter restores local positions before calling `compare_orders`. For example, a win for the same model twice becomes A then B. Errors stay inconclusive.

The [LMSYS file](https://huggingface.co/spaces/lmsys/mt-bench/tree/6e465b26cb18b64e48b3858d54ac655736cf07b6/data/mt_bench/model_judgment) is 48,043,462 bytes. Its SHA-256 is `d662c0b7d1d297f0494fcb4cc09fe8f054fa22d75deb4754a483a921984bc585`. This repository includes only the analysis code, synthetic tests and aggregate results.
