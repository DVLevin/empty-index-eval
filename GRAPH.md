# Check the path behind an answer

Two projects share a name and a project has changed owners. An answer can name the right person by following the wrong project or citing an obsolete roster. The graph grader requires a current citation for every step.

## Try the fictional example

Run these commands from a checkout with Python 3.10 or later. They work offline with the standard library.

```sh
python3 -m empty_index_eval graph --example > run.json
python3 -m empty_index_eval graph run.json
python3 -m empty_index_eval graph --challenge
```

The example asks who owns the project that uses the delayed part. Start at `part-1` and follow `used_by` to `project-1`, then `owned_by` to `person-1`. The two links cite the parts register at revision `b` and the roles register at revision `2`.

Change only the last citation in `answer.chain` to revision `1`. Run the second command again. The answer still names the current owner, but the grader fails the stale citation. Restore the example and switch the second link to `reviewed_by`. This is a true relationship in the register, yet it fails the ownership question.

The challenge runs 25 checks. A successful check means the grader accepted a known good answer or rejected a known bad answer. The checks include explicit abstentions, removed links, reversed direction, unsupported claims, namesakes and changes of ownership.

## Supply a case

Keep a reviewed reference separate from the model's output. Only replace `answer` when comparing systems. The example file has two top-level fields, `case` and `answer`.

| Field | Meaning |
| --- | --- |
| `case.nodes` | Map each distinct string ID to a display label. Labels may repeat. |
| `case.start` | Specify the starting node ID. |
| `case.relations` | List at least two directed relation names in question order. |
| `case.revisions` | Map each source ID to its current revision string. Versions are compared for equality. |
| `case.edges` | Supply reviewed facts. Each edge has five nonempty string fields, `subject`, `relation`, `object`, `source` and `revision`. Historical facts may remain in the list. |
| `answer.answer` | Return the target node ID or JSON `null` to abstain. |
| `answer.chain` | Supply one complete edge per relation, in order, or an empty list for abstention. |

A unique reachable endpoint requires an answer and a complete supported path. Several paths to the same endpoint are acceptable. Zero endpoints or multiple distinct endpoints require the explicit response `{"answer": null, "chain": []}`. Missing output never earns abstention credit. The Python API raises `ValueError` on a malformed reference and returns a failed grade for malformed answers.

## Use the Python API

```python
from empty_index_eval.graph import grade_chain, graph_controls, graph_example

run = graph_example()
assert grade_chain(**run)["passed"]
run["answer"]["chain"][1]["revision"] = "1"
assert grade_chain(**run)["reason"] == "stale_revision"
assert all(check["passed"] for check in graph_controls())
```

Pass a custom grader to `graph_controls(grader)` to test the same examples. It receives `(case, answer)` and returns a dictionary with a Boolean `passed` and optional `reason`. The built-in grader also returns `expected_abstention`.

## Compare retrieval methods

Freeze the reviewed edges, revision map and questions. Run ordinary search and graph-assisted retrieval on the same corpus. Keep the reference hidden from both systems. Compare supported correct answers, unsupported claims, correct abstentions, unnecessary abstentions and elapsed time per question. Record missing outputs separately. These controls test grading behavior. They do not measure whether adding a graph improves retrieval or whether the reviewed facts match the original documents.
