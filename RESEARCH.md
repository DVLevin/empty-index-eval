# Which failures would change a release decision?

A support assistant promises a refund. Its evaluator likes the answer. The customer still has no receipt. Before funding a rollout, ask whether the evaluator would notice the missing refund, whether it would keep checking and how many failures disappeared from the report.

**Start with one decision the team would reverse if the score were wrong.** For that decision, write the expected outcome independently, change one thing, and see whether the evaluator responds as expected. Keep a valid example alongside every failure. A judge that rejects everything is easy to mistake for a strict judge.

## What we measured

- **Historical model decisions.** In a [replay of public MT-Bench judgments](REPLAY.md), 413 of 4,796 valid pairs switched winners and another 369 changed to or from a tie. Four pairs had errors. The two presentations used opposite orders. Two observations cannot separate order from other variation. This is a reason to run both orders on your own data.
- **An installed metric.** In [the Ragas 0.4.4 comparison](COMPARISON.md), the same ID metric with the same six fictional inputs went from five successful checks to six when we supplied revision information. The adapter assigned zero credit to empty results. The raw metric returned NaN there.
- **Controlled faults.** Run `python3 -m empty_index_eval demo`. The [experiment code](empty_index_eval/experiments.py) expects 15 failures, two inconclusive results and three clean baselines. These are assertions on constructed examples. Several inspect the same run. They give no estimate of real-world error rates or the share of all possible bugs caught.

## Ten claims to try to disprove

These are testable hypotheses about a team's own setup. They are not allegations about a particular vendor. Each row points to an executable check. Use known answers for these experiments and keep them separate from a held-out sample.

| # | Assumption behind a decision | Controlled change | If it breaks |
| --- | --- | --- | --- |
| 1 | The search upgrade found the answer | [Empty the index](ADOPTION.md) and leave the fact in an earlier message | Trace what reached the grader. Hold the search comparison. |
| 2 | A matching document proves the policy is current | [Supply a draft, then the right ID with an expired revision](COMPARISON.md) | Check eligibility and effective date against an independent catalog. |
| 3 | The chosen supplier wins on content | [Swap the answers](JUDGES.md) and remap positions to identities | Review both orders. Count outright reversals separately from ties. |
| 4 | Better writing means better answers | [Pad a wrong answer](JUDGES.md) while preserving the error | Score facts before style. Compare both lengths in both positions. |
| 5 | The judge catches material errors | [Change calendar days to business days or negate the answer](JUDGES.md) | Ask the policy owner to label the exact difference. |
| 6 | A stricter rule improves quality | [Paraphrase a valid answer and repeat the original](JUDGES.md) | Measure false rejections and the human review queue. |
| 7 | Consistent decisions are correct | [Repeat identical inputs and compare to known outcomes](JUDGES.md) | A stable mistake needs a rubric or reference fix. Measure noisy decisions on more trials. |
| 8 | The dashboard represents a customer's first attempt | [Recount a fixed plan using first, any and every try, then remove a case](RETRIES.md) | Report coverage, failed cases and uncertainty. Compare to the real retry policy. |
| 9 | More judge calls gather better evidence | [Repeat unchanged observations, overrun a budget or continue after a decision](TRACE.md) | Set a shared attempt limit, detect repeated work and escalate before the next expense. |
| 10 | A successful transcript means the job was done | [Keep the claim but remove the independent receipt](TRACE.md) | Verify the actual state transition. Missing verification is inconclusive. Confirmed noncompletion fails. |

## Where these ideas come from

Sources reviewed 29 December 2026. Research motivates the hypotheses. The test fixtures, exact limits and business decisions above are our own.

- [CheckList, Ribeiro et al., 2020](https://arxiv.org/abs/2005.04118) tests specific behaviors and changes that should or should not alter a prediction. We apply that method to the evaluator.
- [MT-Bench, Zheng et al., 2023](https://arxiv.org/abs/2306.05685) investigates position and verbosity effects. [Judging the Judges, 2024](https://arxiv.org/abs/2406.07791) distinguishes repeat stability from position consistency. Our order test can flag a discrepancy. It cannot diagnose a general preference from one pair.
- [LLMBar, 2023](https://arxiv.org/abs/2310.07641) and [JudgeBench, 2024](https://arxiv.org/abs/2410.12784) motivate using hard, independently labeled alternatives where surface appeal can mislead. The returns examples here are original.
- [τ-bench, 2024](https://arxiv.org/abs/2406.12045) checks the ending database state and repeated success. [Anthropic's agent evaluation guide, January 2026](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) distinguishes the recorded interaction from its outcome. We report observed fractions of planned cases. We do not estimate success probabilities.
- [AI Agents That Matter, 2024](https://arxiv.org/abs/2407.01502) argues for considering cost alongside accuracy. A repeat fingerprint is a local policy choice. For example, legitimate polling may return the same state twice. Count and bound it according to the service contract.

## How this fits the evaluation tools teams already use

| Existing approach | What it provides | Where to insert a check |
| --- | --- | --- |
| [LangSmith pairwise evaluation](https://docs.langchain.com/langsmith/evaluation-types) and [reviewer corrections](https://docs.langchain.com/langsmith/create-few-shot-evaluators) | Compare outputs and improve a judge with human examples | Hold back reviewed cases. Score the same pair in both orders after a rubric edit. |
| [Promptfoo model-graded assertions](https://www.promptfoo.dev/docs/configuration/expected-outputs/model-graded/) | Evaluate a rubric or the goal of a recorded trajectory | Compare the verdict with an external receipt and run the trace audit on your normalized steps. |
| [Ragas ID precision](https://docs.ragas.io/en/v0.4.1/concepts/metrics/available_metrics/context_precision/#id-based-context-precision) | Compare retrieved and reference IDs | Run the [working adapter](ragas_demo.py) with and without revision metadata. |

The first two rows are integration suggestions based on documentation. Only the Ragas adapter was exercised here. No plugins or accounts are required to run the local controls.

## What a team should measure next

Before changing the rubric, set aside a representative sample and have reviewers label it independently. Record disputed cases instead of silently turning them into ground truth. Report false approvals among known bad cases, false rejections among known good cases, missing outputs, staff review minutes and cost per independently confirmed resolution. Separate results by language or task type when the sample permits. Compare the old and new grader on the same held-out items. Define a tolerable error budget with the person who owns the consequences.

A pass here cannot establish fairness, factual accuracy outside these examples, freedom from contamination, calibration of numeric scores or production reliability. Capture cases that escape the suite, add the smallest fictional reproduction, and verify that the previous version fails it.
