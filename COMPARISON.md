# The same metric can accept an old policy or catch it

A shop requires revision 2 of its returns policy. The search result has the correct ID and says “30 days”, but it comes from revision 1. **If the revision is absent from both IDs, an ID comparison has no way to detect the stale copy.**

We ran the same six fictional SQLite trials through Ragas 0.4.4 [IDBasedContextPrecision](https://docs.ragas.io/en/v0.4.1/concepts/metrics/available_metrics/context_precision/#id-based-context-precision) on Python 3.12. We held the retrieval result fixed and changed only how reference and retrieved IDs were represented. Each trial returns zero or one document.

| Case | Expected retrieval credit | Raw Ragas, plain IDs | Raw Ragas, IDs with revision |
| --- | ---: | ---: | ---: |
| No hit, fresh history | 0 | NaN | NaN |
| No hit, fact in history | 0 | NaN | NaN |
| Draft with matching text | 0 | 0 | 0 |
| Approved policy | 1 | 1 | 1 |
| Approved policy and history | 1 | 1 | 1 |
| Same ID, old revision | 0 | 1 | 0 |

Without revision metadata, both values for the last trial are `returns-policy`. With it, the returned ID is `returns-policy@1` and the reference is `returns-policy@2`. One implementation change makes the discrepancy observable.

**An empty result needs an explicit rule.** Precision has a zero denominator when the retrieved list is empty. The pinned implementation returned NaN in those two trials. We preserve that raw result in the output. Our shop adapter gives no retrieval credit on an empty list. It never silently converts an undefined value on a nonempty result.

Under that rule, the plain ID adapter passes 5/6 controls and the revision-aware adapter passes 6/6. Across the four defined metric outputs, the results agree with the policy in three and four cases respectively. The ID metric cannot see conversation history. The [whole-prompt example](sqlite_demo.py) demonstrates that separate failure.

## Reproduce

From the repository root, with [uv](https://docs.astral.sh/uv/) installed, run the optional example.

```sh
uv run --python 3.12 ragas_demo.py
```

This downloads a separate Ragas environment on first use. The example uses its local ID metric with synthetic records. It needs no model, credentials or customer text. The pinned release warns that the metric import is deprecated. The dependency is confined to this example.

## What this comparison establishes

This is a test of input representation and scoring policy. Ragas with versioned IDs passes the same six checks as the local revision-aware rule. Other tools already support document comparison, including [Haystack's retrieval evaluators](https://github.com/deepset-ai/haystack/blob/main/test/components/evaluators/test_document_recall.py). For questions about the order of relevant passages, use a ranking metric such as [contextual precision](https://deepeval.com/docs/metrics-contextual-precision).

Empty Index Eval provides controlled situations to put through the grader you already use. No answer-quality, speed or model comparison follows from this fixture.
