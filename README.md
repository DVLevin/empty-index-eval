# My retrieval eval scored 20/20 with an empty index

[![Retrieval controls](https://github.com/DVLevin/empty-index-eval/actions/workflows/test.yml/badge.svg)](https://github.com/DVLevin/empty-index-eval/actions/workflows/test.yml)

**Ten questions. Zero documents returned. All 20 expected facts still earned credit.**

My grader was searching the entire prompt. A previous run had left the answers in recent messages. With all ten documents indexed, both graders looked perfect. Removing documents one at a time made the bug visible.

![As the index grows from zero to ten documents, the whole-context score stays at 20/20 while the retrieved-evidence score rises from 0 to 20.](controls.svg)

This is a synthetic reproduction using a fictional planetarium schedule. Each show has a room and a start time, worth one point each. [The chart](plot.py) runs the same ten questions at eleven index sizes with history held constant. CI checks it against the code.

## Break it, then fix it

Python 3.10+ and the standard library. The experiment runs offline.

```sh
git clone https://github.com/DVLevin/empty-index-eval.git
cd empty-index-eval
python3 demo.py
python3 gate.py --grader context    # deliberately exits 1
python3 gate.py --grader evidence   # exits 0
```

The first grader fails two independent checks.

```text
FAIL  empty index, stale history    20 (expected 0)  Check for credit from previous messages.
FAIL  decoy index, fresh history    20 (expected 0)  Verify the returned source ID.
```

The second failure matters. **Clearing history alone leaves a hole.** A copy of the right text from an unrelated source can still earn full marks. The [corrected grader](demo.py) requires a result with the expected source ID and content present in the current index before it scores any facts.

## Follow one retrieval

> Where and when is Blue Comet?

History contains the answer, room K10 at 18:30. Watch what happens as the index changes.

| Indexed shows | Top result | Whole context | Retrieved evidence |
| --- | --- | ---: | ---: |
| None | No result | 2/2 | 0/2 |
| First five | Amber Comet, A1 at 09:15 | 2/2 | 0/2 |
| All ten | Blue Comet, K10 at 18:30 | 2/2 | 2/2 |

With five listings, the only title matching *Comet* is the wrong show. Across all ten questions, seven return a document and only five return the right one. The evidence score is 10/20.

## Bring the check to a pull request

Start with one question whose answer must come from a known source. Ask a teammate to predict the score with the index disconnected. Run the check together, inspect the first disagreement, then keep the test in CI.

[controls.py](controls.py) has no dependency on the example. Pass it a function that creates fresh state for each trial, loads the requested source and history, runs your pipeline, and returns its retrieval score. [gate.py](gate.py) is a working adapter.

```python
from controls import audit
from gate import measure

checks = audit(lambda trial: measure(trial, "evidence"), full_score=20)
for check in checks:
    print(check)
if any(not check.passed for check in checks):
    raise SystemExit(1)
```

| Trial | Expected | Investigate if it fails |
| --- | ---: | --- |
| Empty index, fresh history | 0 | Cached results or default credit |
| Empty index, history contains the answer | 0 | Credit leaking from previous messages |
| Identical text under a different source ID | 0 | Source attribution |
| Trusted source, fresh history | Full | Retrieval failure or a grader stuck at zero |
| Trusted source, history contains the answer | Full | History interfering with valid evidence |

These are exact checks for a deterministic fixture with one authoritative source. If several sources are valid, define the accepted set before treating a duplicate as a failure. For a live system, run this check in an isolated test namespace and keep a separate benchmark for real-world retrieval quality.

## Inspect the evidence

```sh
python3 -m unittest -v
python3 demo.py --json
python3 plot.py --check
```

The [tests](test_demo.py) remove each document in turn, substitute an older version and check partial credit. [The gate tests](test_controls.py) confirm that CI rejects the broken grader and a scorer that always returns zero.

Search uses word overlap and abstains on ties. The grader checks whole tokens, so a sentence denying a fact could still contain the expected words. The experiment measures retrieval attribution. It does not evaluate generated answers or rank embedding models.
