# Empty Index Eval

[![Evaluation controls](https://github.com/DVLevin/empty-index-eval/actions/workflows/test.yml/badge.svg)](https://github.com/DVLevin/empty-index-eval/actions/workflows/test.yml) · Python 3.10+ · Zero runtime dependencies · [Apache 2.0](LICENSE)

**Your AI passed its evaluation. Would you trust it to make the decision?**

A customer qualifies for a refund. The system says **deny, deny, refund**. All three replies pass the format check. A dashboard counts a success because the third reply is right. A policy that acts when two votes agree has already turned the customer away.

Empty Index Eval is a Python library and command line tool for testing automated graders and replaying decisions. Give it a judge, saved votes or an agent log. Find the wrong approvals, rejected valid requests and handoffs hidden in a score.

[**Try the decision exercise**](https://dvlevin.github.io/empty-index-eval/#decision) · [Watch the 52-second film](https://dvlevin.github.io/empty-index-eval/#film) · [Run a ten-minute team review](ADOPTION.md)

## Did the fix last?

An assistant reports **19/20** successful tickets. By day seven, the records verify **12/20**. Even if both unknown cases turn out well, the best possible result is 14. [Move the follow-up window in the interactive demo](https://dvlevin.github.io/empty-index-eval/#outcomes) or [replay the fictional support ledger](OUTCOMES.md).

**Already have a grader?** [Test it on two cases](SUITE.md) with one Python callback or a JSON file. [See how retrieval credit, exact wording and citation counts can each mislead a team](FIELD_CASES.md).

## [Case study · Search found nothing. The test still scored 15/20.](CASE_STUDY.md)

In an offline test with zero simulated search hits, two related evaluation scripts scored 15/20, above the 14-point threshold for a limited rollout. We removed the question from the output heading and both scores fell to **0/20**. A valid result still earned **20/20**. [Reproduce the failure offline](examples/query_echo.py) with a fictional trail guide collection.

## Can the right answer hide a broken memory?

A booking assistant correctly says the room is free even after two search index entries have been swapped. A parts assistant names the right owner using an expired source. Both would pass an answer-only test. These fictional examples let you change one step and see exactly where the evidence breaks.

Run these checks after [installation](README.md#install) or from a source checkout.

```sh
python3 -m empty_index_eval memory --example | python3 -m empty_index_eval memory -
python3 -m empty_index_eval graph --example | python3 -m empty_index_eval graph -
python3 -m empty_index_eval memory --challenge
python3 -m empty_index_eval graph --challenge
```

[Audit a memory write through the final answer](MEMORY.md) or [verify a multi-step answer against a graph](GRAPH.md). The challenges test the graders on **33 memory cases and 25 graph cases**. To assess your own assistant, capture its actual trace and compare it with a separately reviewed reference.

**New in 0.5.0** · [Try the six-step timeline audit](https://dvlevin.github.io/empty-index-eval/timeline.html) or [read the guide](TIMELINE.md). A print shop has two Tuesday deadlines. After one moves to Friday, can the other job still be found? A grader checking only answers accepts 20 of 21 deliberately wrong runs. Run `python3 -m empty_index_eval timeline --challenge` to reproduce the comparison.

## A real export with a misleading perfect score

We used Promptfoo's local Echo provider to replay twelve fictional responses. **12/12** passed the format assertion. A separate returns policy gives us the expected decisions. Here is what each rule would do with the same four requests.

| Rule | Calls | Wrong automatic decisions | Human reviews | Modeled cost |
| --- | ---: | ---: | ---: | ---: |
| Use the first vote | 4 | 2 | 0 | 204 |
| Act on two matching votes, review splits | 8 | 1 | 2 | 128 |
| Always take three votes | 12 | 2 | 0 | 212 |
| Ask for a third vote only on splits | 10 | 2 | 0 | 210 |

We assigned one unit per call, ten per review and 100 per automatic mistake. Human outcomes remain unknown. [Change the assumptions](https://dvlevin.github.io/empty-index-eval/#decision) or [replay the actual export](PROMPTFOO.md). The example tests the decision process using synthetic replies. It measures no live model.

## Install

Use a virtual environment and the [published 0.5.0 release](https://github.com/DVLevin/empty-index-eval/releases/tag/v0.5.0).

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install https://github.com/DVLevin/empty-index-eval/releases/download/v0.5.0/empty_index_eval-0.5.0-py3-none-any.whl
empty-index-eval --version
empty-index-eval challenge
```

The challenge runs locally. Expect three counterexamples, including a grader that passes 11 checks while ignoring the question. The original `empty-index-eval demo` still checks 15 deliberate faults, two incomplete records and three clean baselines.

**Try a decision that should fail.** The installed example uses the same pattern of correct and incorrect votes as the export. No downloads or account needed after installation.

```sh
empty-index-eval example | empty-index-eval policy - --rule agree2 --costs 1 10 100 --rows
```

Expect **exit 1**. The first automatic decision is wrong. Two cases need a human and the fourth is correct. The modeled total is 128 units. [Replace the synthetic votes with yours](POLICY.md).

## Test your own evaluation

| What you have | What to run | What to look for |
| --- | --- | --- |
| Your own grading function or boolean verdicts | [Run a fixed suite](SUITE.md) | False accepts, false rejects and missing observations |
| A support ledger | [Check outcomes](OUTCOMES.md) | Reopened cases, refunds and incomplete follow-up |
| A series of memory updates | [Check every step](TIMELINE.md) | Lost commitments, stale replays, wrong replacements and missing evidence |
| A memory trace or graph path | [Check a memory](MEMORY.md) or [verify a chain](GRAPH.md) | Misplaced vectors, unsupported facts and expired edges |
| A decision under review | [Replay the policy](POLICY.md) | Wrong automatic decisions, missing evidence, review capacity, cost |
| A Promptfoo JSON export | [Import binary decisions](PROMPTFOO.md) | Assertions that pass while the outcome is wrong |
| Saved judge verdicts | [Bind results to the run](BINDING.md) | Stale files, changed cases, different judge or rubric |
| A grader that accepts or compares answers | [Use the harder judge cases](JUDGES.md) | Near-copies with one wrong fact, rating cues, strict cutoffs, position changes |
| Repeated trials with reviewed labels | [Audit retries](RETRIES.md) | Best-of-three reporting, failures dropped from the denominator |
| A judge or agent that keeps working | [Check a trace](TRACE.md) | Repeated actions, premature approvals, steps after a decision and cost overruns |
| A search or RAG pipeline | [Test retrieval](RETRIEVAL.md) | Chat leakage combined with a draft or an old revision |

## How we fooled our own checks

My original retrieval test scored 20/20 with an empty index. The grader found every answer in old messages. I built this library so other teams could try breaking their own tests before rollout. Then we applied the same idea to the library.

[![Ten documents disappear from the search index. The original score stays at 20/20.](docs/preview.gif)](https://dvlevin.github.io/empty-index-eval/)

- A word matcher passed **11/11** checks on one question. It chose a near-copy of the reference with the wrong number **4/4** times. [Reproduce the mistake](JUDGES.md).
- A grader needed a search hit but trusted old chat after any hit. It passed **6/6** checks. Two extra combinations exposed both failures. [Cross each source with stale chat](RETRIEVAL.md).
- **144 different trial histories** produced identical retry summaries. The policy that escalates split votes could make zero to two wrong automatic decisions on those histories. [Run the enumeration](POLICY.md).

These are deliberate counterexamples. A passing control tells you what was tested. Keep fresh, independently reviewed cases in reserve.

**Try a judge that always picks the first answer.** This command intentionally exits 1. The candidates changed places, so A now refers to the other answer.

```sh
echo '{"p1":"A","p2":"A","p3":"A","p4":"A"}' | python3 -m empty_index_eval judge --mode pair -
```

Run `python3 -m empty_index_eval plan --mode pair` to see the questions. Send the contents of each row through your judge separately and replace the four verdicts above. For a judge that scores one answer at a time use [single mode](JUDGES.md).

**Put a limit on another call.** The [optional runner](TRACE.md#stop-a-live-loop-between-calls) stops this deliberately repetitive lookup on the second identical observation. The refund is still pending. Hand it off for review.

```python
from empty_index_eval.trace import run_bounded

def check_refund(attempt):
    return dict(action="lookup", input_id="order", observation_id="pending",
                decision="continue", cost_units=2)

run = run_bounded(check_refund, max_attempts=5, max_identical=1)
assert (run.calls, run.stop_reason, run.ok) == (2, "repeat_limit", False)
```

The runner controls calls to your function. Set timeouts and internal retry limits in the function itself. Use the trace audit for completed logs.

### Use in CI

Each input accepts a UTF-8 JSON object up to 8 MiB from a file or `-` for standard input. Use stdin for only one input. Add `--json` to an audit command for structured results. Exit **0** means all selected checks passed, **1** means an observed failure, and **2** means invalid input or incomplete evidence without a known failure. Check individual results even when a failure takes precedence. With `--json`, input errors go to standard error as JSON. Argument parsing errors use the CLI help format. Keep your own data outside the checkout.

The original `returns` case still accepts unbound verdicts for compatibility. Use `--bind` for stored evidence. Additional CLI cases require it. Extra judge calls and retrieval combinations are opt-in.

## What happened on published judgments?

[On another public dataset](BASELINE.md), a judge matched human majorities on 481 of 529 comparisons with a machine winner. A simple rule that knew the model names and the human labels for other questions matched 461. The judge left another 77 eligible comparisons without a clear winner. Compare the baseline and review workload before interpreting the headline percentage.

[We replayed 4,800 recorded MT-Bench pairs](REPLAY.md). With the same answers presented in opposite orders, 413 pairs switched winners and 369 shifted between a winner and a tie. Four pairs contained errors. That leaves **782 changes in 4,796 valid pairs**. This 2023 sample measures disagreement across presentations. It cannot establish why a decision changed or how a current model performs.

In a separate [Ragas experiment](COMPARISON.md), adding revision numbers helped the same metric detect an obsolete policy. A small input change can matter as much as the choice of grader.

## Limits and contributions

These checks are a starting point. Use a held-out sample, independent human review and verified customer outcomes before relying on a benchmark. The CLI works locally. Any external judge you connect through your own Python callback follows that callback's data and billing rules.

Found a failure we missed? [Open an issue](https://github.com/DVLevin/empty-index-eval/issues) with a fictional input, expected decision and observed result. Include the smallest failing test you can. Keep real conversations, credentials and client details private.

[Build, preview and verify](CONTRIBUTING.md) · [Original retrieval example](RETRIEVAL.md) · Created by Dima Levin
