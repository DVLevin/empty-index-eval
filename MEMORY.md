# Check the path from a memory write to a supported answer

A correct sentence can hide a forgotten write. In this fictional booking example an answer-only grader accepts 23 of 29 deliberately faulty traces. The full audit catches all 29 and accepts all four valid traces, including two that correctly abstain.

Run these commands from a checkout or with the package installed.

```sh
python3 -m empty_index_eval memory --example > run.json
python3 -m empty_index_eval memory run.json
python3 -m empty_index_eval memory --challenge
python3 -m empty_index_eval memory --challenge --json
```

Try deleting the correction from `trace.writes` while keeping the final answer intact. The second command now fails on `writes`. Restore the example and swap two values of `trace.index[].input`, leaving the IDs in place. The audit fails on `index`. Reordering intact rows is fine.

For changes across several turns, [audit a timeline](TIMELINE.md) with the local candidate. Its example follows two jobs that share a deadline.

## Capture one controlled turn

Use an isolated fixture with one question and at most one relevant current fact. Prepare the expected case before running the system and keep it outside the model prompt. Capture the trace independently. Combine both as a JSON object with exactly two keys, `case` and `trace`. The two sides of the distributed example were constructed together for demonstration.

| Case field | What to decide in advance |
| --- | --- |
| `question` | Exact text of the question. |
| `sources` | One or more source records with `id` and `text`. Include inputs that should be written but should yield no fact. |
| `facts` | Every expected fact has `id`, a `source` ID, a continuous verbatim `quote` with intact words and numbers in that source and a `claim`. An empty list means no facts should be extracted. |
| `target` | Current fact ID, or JSON `null` when the system should abstain. The author resolves superseded facts. |
| `answers` | Nonempty list of distinct approved answer strings, including allowed paraphrases or the permitted abstention wording. |

| Trace field | What to record |
| --- | --- |
| `complete` | Boolean. True only after observing the entire turn. |
| `question` | Actual question submitted. |
| `writes` | Read back persisted source IDs and text. Use the same row shape as `sources`. |
| `facts` | Read back extracted records in the same shape as the expected facts. |
| `index` | Record each fact `id` and the actual embedding `input` paired with that indexed row. Capture the binding at insertion, retaining the original embedding input through any sorting or filtering. Reconstructing it from the stored claim would conceal a swap. |
| `hits` | Final evidence selected for answering. Expect one record with the target `id` and the exact claim as `text`, or an observed empty list for abstention. |
| `answer` | Visible `text`, boolean `abstained`, and `citations` containing exactly the target ID or an empty list for abstention. |

IDs and text must be nonblank strings. IDs must be unique within each row list. Matching is exact, with no case folding or punctuation changes. The audit compares each stage independently against the declared case. Passing requires every check. A missing stage fails even if the expected list is empty. Duplicate IDs, extra fields, invalid records and ungrounded case quotes raise `ValueError`. Reports contain check names and decisions without the underlying text.

## Challenge another grader

```python
from empty_index_eval.memory import audit_memory, memory_challenge, memory_example

pair = memory_example()
assert audit_memory(**pair)["passed"]

def answer_only(case, trace):
    return trace.get("answer", {}).get("text") in case["answers"]

report = memory_challenge(answer_only)
print(report["passed"], report["total"])  # 10 33
assert "misbound_index" in report["failures"]
```

The callback receives fresh copies of the case and trace, without the expected verdict. Return a Python boolean. Exceptions and other return types fail that control even when a rejection was expected. The challenge covers missing stages, wrong source links, a dropped negation, changed entity or date, a stale hit, question echoes, swapped index inputs, unsupported answers and invalid abstentions.

These are synthetic checks of a grader. They cannot establish production accuracy, the truth of a supplied oracle, the authenticity of a trace, the numerical quality of a vector or the meaning of arbitrary paraphrases. For a live experiment, use independently reviewed cases and collect observed evidence at each stage.
