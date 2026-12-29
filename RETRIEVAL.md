# Would the retrieval test catch an empty index?

## When to use it

Run these checks when you add conversation memory, change an index, upgrade a scorer or start using document IDs as proof. They work best when a team can name the source that should count. For open-ended questions with several equally valid references, agree on the accepted set first.

A shop says customers have **30 days** to return a jacket. The live policy, an unapproved draft and yesterday's chat all agree. Which one did search actually find?

| Rule used by the grader | Checks passed | What still gets credit by mistake |
| --- | ---: | --- |
| Find the words anywhere in the prompt | 3/5 | Chat history and the draft |
| Look only at the retrieved text | 4/5 | The draft |
| Require the trusted ID and the words | 5/5 | None of these five cases |
| Add a sixth case with an older revision of the same ID | 5/6 | The old copy |
| Require the current revision as well | 6/6 | None of these six cases |

These are measured results for a fictional shop in [SQLite FTS5](sqlite_demo.py). All versions contain the same words so each change isolates a source of false credit. Passing the checks does not establish accuracy on customer questions.

## Reproduce the failure

```sh
git clone https://github.com/DVLevin/empty-index-eval.git
cd empty-index-eval
python3 demo.py          # original 20/20 failure, standard library only
python3 sqlite_demo.py   # shop example, requires SQLite FTS5
python3 gate.py          # run the corrected grader in CI
```

Try `python3 gate.py --grader context` to see the broken grader exit with status 1. It reports both the stale chat and a decoy source. [The test suite](test_controls.py) also rejects a grader that always returns zero.

## Bring it to a pull request

Run this from the repository root. The [example adapter](sqlite_demo.py) creates a fresh index for every trial and scores the retrieved record. Replace its `measure` call with a small adapter around your own test pipeline.

```python
from empty_index_eval import Trial, assert_retrieval
from sqlite_demo import measure  # example file in the clone

def score(trial: Trial) -> int:
    return measure(trial, "Current revision")

assert_retrieval(score, full_score=1, check_revision=True)
```

Change `"Current revision"` to `"Trusted source"` to reproduce the failure.

```text
1 of 6 retrieval checks failed
FAIL  outdated index, fresh history 1 (expected 0)  Verify the returned source revision.
```

Use [the adapter guide](ADOPTION.md#connect-your-scorer) for the trial contract, isolation rules and failure handling. The library only needs a numeric score. Documents and prompts stay in your test pipeline.

## Can old chat rescue a bad search result?

One faulty scorer requires a search hit before it reads the chat. It passes the empty-index check, even with stale history. It rejects the draft and outdated policy in a fresh conversation. Yet if either document turns up in a conversation containing the answer, this scorer awards full credit.

Run `python3 -m unittest -v test_harder.HarderRetrievalTests` from the checkout to reproduce the failure with SQLite. The faulty scorer passes **6/6** original checks and **6/8** expanded checks. The current-revision scorer passes **8/8**.

To test every selected source with and without old chat, add `cross_history=True` to `audit` or `assert_retrieval`.

```python
assert_retrieval(score, full_score=1, check_revision=True, cross_history=True)
```

| check_revision | cross_history | Calls | Extra trials beyond the original five |
| --- | --- | ---: | --- |
| False | False | 5 | None |
| True | False | 6 | Old revision with fresh chat |
| False | True | 6 | Draft with stale chat |
| True | True | 8 | Old revision with fresh chat, draft and old revision with stale chat |

Both extra stale-history trials expect zero. Start each trial with a clean index and a separate session. Seed the prior answer only when `trial.stale_history` is true. Record how the grader reached its score before treating a failure as evidence of a particular cause.

## How this fits existing evaluations

- **Already using Ragas?** The [reproducible comparison](COMPARISON.md) shows why the same ID precision metric gives different results when you include revision numbers. Keep your metric and probe its inputs.
- **Comparing models or ranking quality?** Keep a separate representative benchmark. These controls check whether your evaluation credits the right evidence before you use that benchmark.

<details>
<summary>Explore the original 20/20 experiment and its limits</summary>

The [synthetic schedule](fixtures.py) has ten fictional planetarium shows. Each room and start time is worth one point. Both graders receive the same search results. The first inspects everything in the prompt. The second requires the expected source and the actual document from the current index.

![The whole-prompt grade stays at 20/20 as documents are removed. Retrieved evidence falls from 20/20 to zero.](controls.svg)

With five listings, seven questions return a result and only five return the right one. For example, the query for Blue Comet finds Amber Comet. The evidence score is 10/20. Token matching can still miss negation. This experiment isolates retrieval attribution.

```sh
python3 demo.py --json
python3 -m unittest -v
python3 plot.py --check
python3 build_replay.py --check
```

The [chart](plot.py) and [browser replay](build_replay.py) are generated from offline runs and checked in CI. The browser does not call a model or accept uploads.

</details>
