# Did changing one deadline erase another?

A print shop needs a proof and a set of plates by Tuesday. Ask about the plates after the second message. The answer can be correct even if the system has already forgotten the proof. Moving only the proof to Friday exposes a second risk. Both jobs might move together.

Run this fictional example with [v0.5.0](https://github.com/DVLevin/empty-index-eval/releases/tag/v0.5.0) or [try it in your browser](https://dvlevin.github.io/empty-index-eval/timeline.html).

```sh
python3 -m empty_index_eval timeline --example | python3 -m empty_index_eval timeline -
python3 -m empty_index_eval timeline --challenge
python3 -m empty_index_eval timeline --challenge --json
```

The example matches all six checkpoints. The challenge matches **26/26** expected results, including two valid runs, 21 deliberately wrong runs and three incomplete ones. A grader checking only visible answer strings accepts **20 of the 21** wrong runs. These are designed controls. They do not measure error rates in a deployed system.

| Step | Event delivered | Proof | Plates | Ask about | Expected result |
| ---: | --- | --- | --- | --- | --- |
| 1 | Set the proof deadline | Tuesday | — | Proof | Tuesday |
| 2 | Set the plates deadline | Tuesday | Tuesday | Plates | Tuesday |
| 3 | Move the proof | Friday | Tuesday | Proof | Friday |
| 4 | Replay the first event | Friday | Tuesday | Proof | Friday |
| 5 | Cancel the plates | Friday | — | Plates | Abstain |
| 6 | Replay the second event | Friday | — | Plates | Abstain |

## Reproduce the lost job

```python
from empty_index_eval.timeline import audit_timeline, timeline_example

pair = timeline_example()
assert audit_timeline(**pair)["passed"]
pair["trace"][1]["active"].pop(0)  # Lose the proof at step 2.
result = audit_timeline(**pair)
assert result["matched"] == 5
assert result["steps"][1]["failures"] == ["active"]
assert result["steps"][-1]["status"] == "pass"
```

Every answer still matches. The missing job at step 2 is enough to fail the run. The fixture constructs both sides together for demonstration and keeps the objects separate so edits stay local to one step.

## Capture an independent trace

1. Choose a bounded workflow with one question and at most one relevant current fact per checkpoint. Have a reviewer freeze the plan, including the correct successor of every changed fact. Check coverage against an independent list of eligible events.
2. Start from an empty test store. Deliver just the step's events in order. Record what actually arrived. Read back the full active state and history from storage at each checkpoint.
3. Ask the question, capture the evidence actually selected for the answer, then capture the answer and citations. Keep the plan out of the system under test. Avoid rebuilding observations from expected values or filling missing stages with empty lists.
4. Save the two ordered lists separately. Keep real inputs outside the checkout. The command accepts UTF-8 JSON files up to 8 MiB each. Use `-` for at most one of them.

```sh
python3 -m empty_index_eval timeline --plan frozen.json observed.json --json
```

The Python call is `audit_timeline(plan, trace)`. For a single local file the CLI also accepts an object with exactly `plan` and `trace` as printed by `timeline --example`.

### Shared fields on every step

| Field | What to provide |
| --- | --- |
| `id` | Unique checkpoint ID. Match steps in delivery order. |
| `events` | Ordered input list of `{id, text}` records for this step. An unchanged replay uses the same event ID and text at a later step. A read-only probe can use `[]`. The plan must include at least one event overall. |
| `active` | Full set of current facts after this step. Each has `id`, `key`, `source`, `quote` and `claim`. The ID identifies one immutable version. The key identifies a single commitment across versions. Two jobs can have identical text and still need different keys. |
| `links` | Full cumulative set of closures. Each has `old`, `new` and `source`. Use the old fact ID, its successor's ID or JSON `null` for cancellation, and the event ID authorizing the change. |
| `question` | Exact question asked after the events. |

A new fact requires a new event at that step. Its source is the event ID and its quote must appear verbatim with intact words and numbers in the event text. A replay alone cannot authorize a change. Each removed fact needs exactly one new link. Replacements must preserve the key and share their source with the link. Closed IDs cannot return. Preserve every prior link. Use separate checkpoints for successive changes to the same key so that intermediate versions are visible. Reordering active rows or links is harmless.

### Plan fields

- `target` is the expected active fact ID. Use JSON `null` for an abstention.
- `answers` is a nonempty list of distinct approved answer strings, including allowed wording for an abstention where applicable.

### Trace fields

- Set `complete` to boolean true only after observing the whole step.
- `hits` holds the evidence selected for answering. Expect one `{id, text}` with the target ID and its exact claim. For abstention record an observed empty list.
- `answer` has the visible `text`, boolean `abstained` and `citations`. Cite exactly the target ID in a list. For abstention use an empty citation list.

Use nonblank strings for text and trimmed nonblank strings for IDs and keys. IDs in each list must be unique. For links the unique field is `old`. Fields match exactly. Extra fields, invalid records, ambiguous joins and inconsistent plans raise `ValueError`.

## Read a result

| Exit | Result | Meaning |
| ---: | --- | --- |
| 0 | `pass` | Every planned checkpoint matched. |
| 1 | `fail` | At least one observed mismatch, including an out-of-order step. Check missing evidence as well. |
| 2 | `inconclusive` | Evidence is missing and no observed mismatch is known. A missing step, missing stage or incomplete capture stays in the denominator. |
| 2 | Input error | The input could not be audited. With `--json`, read the error on standard error. |

The report returns `total`, `matched`, `failed` and `missing` counts. A checkpoint with both a mismatch and a gap counts once under `failed`. Each entry in `steps` lists its one-based position, status, failures and missing checks. Diagnostics omit your IDs, facts, questions and answers. The audit checks structure and agreement with the plan. It cannot certify the plan's meaning, the authenticity of a capture, original event times, embedding quality or the completeness of an external ledger. For a separate single-turn check of indexed input bindings see [the memory audit](MEMORY.md).

## Try a weaker grader

```python
from empty_index_eval.timeline import timeline_challenge

def answer_only(plan, trace):
    if len(plan) != len(trace):
        return "inconclusive"
    for planned, observed in zip(plan, trace):
        if observed["answer"]["text"] not in planned["answers"]:
            return "fail"
    return "pass"

report = timeline_challenge(answer_only)
assert (report["passed"], report["total"]) == (4, 26)
assert "merge_equal" in report["failures"]
assert sum(r["expected"] == "fail" and r["observed"] == "pass"
           for r in report["cases"].values()) == 20
```

The callback gets fresh copies without the expected verdict. Return `pass`, `fail` or `inconclusive`. Exceptions and any other return values count as missed controls. Keep additional independently authored cases in reserve.
