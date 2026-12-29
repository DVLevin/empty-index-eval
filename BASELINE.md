# A rule that never read the answers matched 461 of 529 human majorities

The recorded AI judge matched **481**. Before adopting a judge on the strength of 91% agreement, check how often a much simpler rule would agree on the same decisions.

Consider two models that keep competing. Our rule backs whichever model won more comparisons **on other questions** in that matchup. Each eligible comparison contributes one win, regardless of how many people voted. We hold out both turns of the question being judged. The prediction uses only model identities and the other questions' majority winners.

| On the same 529 comparisons with a machine winner | Matched human majority | Disagreed |
| --- | ---: | ---: |
| Historical matchup winner | 461 (87.1%) | 68 |
| Recorded AI judge | 481 (90.9%) | 48 |

The judge matched the majority on 29 comparisons the rule missed. The rule matched on nine the judge missed. That leaves **20 additional matches** for the judge. An evaluation team could start by reviewing those 38 disputed choices and testing whether they matter for its own decisions.

## Count the decisions left out

We used the [LMSYS MT-Bench human judgments snapshot](https://huggingface.co/datasets/lmsys/mt_bench_human_judgments/tree/f7d2896d2cc5d80f8b55c2bbc722613555233c25/data). This is a separate dataset from the [4,800-pair answer order replay](REPLAY.md).

1. Match the 3,355 recorded human votes to the 2,400 machine comparisons by question, turn and model identities. Check that the conversations match through that turn. Count one vote per reviewer per comparison.
2. Of 1,814 comparisons with human votes, exclude 854 with a single reviewer, 214 without a strict majority and 140 whose majority chose a tie. That leaves 606 comparisons with a human winner.
3. The machine recorded 14 ties and 63 inconsistent verdicts. A policy that escalated both categories would request **77 reviews out of 606**. We have no evidence those reviews took place. Compare both predictors on the remaining 529.

This historical sample favors matchups with repeated human labels. The rule needs those labels and might have no prediction for a new model. The same models and questions recur, and the machine's decision to pick a winner selects the comparison set. Human preference can differ from factual correctness. These figures cannot establish production accuracy, customer impact or statistical superiority.

## Reproduce the result

Run from the checkout in a virtual environment. DuckDB is optional and used only to read the two Parquet files in this example. No model calls or credentials are needed.

```sh
python3 -m pip install duckdb==1.4.4
python3 -m examples.human_baseline --download
```

The [script](examples/human_baseline.py) downloads 1,388,608 bytes into a temporary directory, verifies each file's size and SHA-256 digest before parsing it, checks all 14 published counts and prints aggregates. It stops on mismatched conversations, conflicting reviewer duplicates or an ambiguous baseline. The temporary files are removed on exit.

LMSYS released the [source dataset](https://huggingface.co/datasets/lmsys/mt_bench_human_judgments/blob/f7d2896d2cc5d80f8b55c2bbc722613555233c25/README.md) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [Zheng et al., 2023](https://arxiv.org/abs/2306.05685) for the benchmark. We added the join, filtering, comparison rule and aggregate analysis. This repository contains no source conversations.
