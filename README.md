# Empty Index Eval

[![Evaluation controls](https://github.com/DVLevin/empty-index-eval/actions/workflows/test.yml/badge.svg)](https://github.com/DVLevin/empty-index-eval/actions/workflows/test.yml) · Python 3.10+ · Zero runtime dependencies · [Apache 2.0](LICENSE)

**Would your AI test still pass if the system broke?** My retrieval test scored 20/20 with an empty index. The grader found every answer in old messages.

I built Empty Index Eval so another team could find that kind of mistake before a rollout. Give it a grader, a set of verdicts or a log from an agent. It checks where a good score can hide a failure and shows which evidence to inspect.

[**Try the browser demo**](https://dvlevin.github.io/empty-index-eval/) · [Watch the 52-second film](https://dvlevin.github.io/empty-index-eval/#film) · [Explore ten failure hypotheses](RESEARCH.md)

[![Ten documents disappear from the search index. The original score stays at 20/20.](docs/preview.gif)](https://dvlevin.github.io/empty-index-eval/)

## A decision that changes without changing the model

A fictional support team asks an AI judge to review four cases three times each. A pass means the judge agrees with the human reviewer. Look at the same twelve decisions three ways.

| Reporting rule | Cases passing | What you can say |
| --- | ---: | --- |
| Pick any successful try | **4/4** | It got each case right at least once. |
| Use the first try | **2/4** | It got half right on the first attempt. |
| Require every try to pass | **1/4** | One case was consistently right. |

[Change the rule yourself](https://dvlevin.github.io/empty-index-eval/#retries). Before expanding the pilot, a business owner needs the cost per resolved case, including repeat calls and staff time. A team lead needs to know when a person should take over. An engineer needs a failing example they can reproduce and a stop rule they can test. [Run that review together](ADOPTION.md).

## Install

In a virtual environment, install the [GitHub release](https://github.com/DVLevin/empty-index-eval/releases/tag/v0.2.0). From a clone, `python3 -m pip install .` works too.

```sh
python3 -m pip install https://github.com/DVLevin/empty-index-eval/releases/download/v0.2.0/empty_index_eval-0.2.0-py3-none-any.whl
python3 -m empty_index_eval demo
```

The self-test checks 15 deliberate faults, two incomplete records and three clean baselines. It uses no API key or network. A successful self-test means the controls behaved as expected on these fixtures. To test your system, choose a path below.

## Test your own evaluation

| What you have | What to run | What to look for |
| --- | --- | --- |
| A grader that accepts or compares answers | [Python adapter or JSON plan](JUDGES.md) | Wrong units, negations, position changes, inconsistent votes, longer wrong answers |
| Repeated trials with reviewed labels | [`empty-index-eval retries runs.json`](RETRIES.md) | Best-of-three reporting, failures dropped from the denominator |
| A judge or agent that keeps working | [`empty-index-eval trace run.json`](TRACE.md) | Repeated actions, premature approvals, steps after a decision and cost overruns |
| A search or RAG pipeline | [`audit` and `assert_retrieval`](RETRIEVAL.md) | Chat leakage, empty results, drafts, stale revisions and false rejections |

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

The three file commands read one UTF-8 JSON object up to 8 MiB from a file or `-` for standard input. Add `--json` for structured results. Exit **0** means all selected checks passed, **1** means an observed failure, and **2** means invalid input or incomplete evidence without a known failure. Check individual results even when a failure takes precedence. Parse errors go to standard error. Keep your own data outside the checkout.

## What happened on published judgments?

[We replayed 4,800 recorded MT-Bench pairs](REPLAY.md). With the same answers presented in opposite orders, 413 pairs switched winners and 369 shifted between a winner and a tie. Four pairs contained errors. That leaves **782 changes in 4,796 valid pairs**. This 2023 sample measures disagreement across presentations. It cannot establish why a decision changed or how a current model performs.

In a separate [Ragas experiment](COMPARISON.md), adding revision numbers helped the same metric detect an obsolete policy. A small input change can matter as much as the choice of grader.

## Limits and contributions

These checks are a starting point. Use a held-out sample, independent human review and verified customer outcomes before relying on a benchmark. The CLI works locally. Any external judge you connect through your own Python callback follows that callback's data and billing rules.

Found a failure we missed? [Open an issue](https://github.com/DVLevin/empty-index-eval/issues) with a fictional input, expected decision and observed result. Include the smallest failing test you can. Keep real conversations, credentials and client details private.

[Build, preview and verify](CONTRIBUTING.md) · [Original retrieval example](RETRIEVAL.md) · Created by Dima Levin
