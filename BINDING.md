# Stop an old result from passing a new run

A policy changes from “only red badges open the lab” to “only blue badges open the lab.” Yesterday's saved answers still say A, B, B, A. Those positions can pass every pair check on both plans even if the judge always chooses red. [Reproduce the mistake](test_binding.py) with `python3 -m unittest test_binding.BindingTests.test_stale_results_would_have_passed` from the checkout.

**Choose a fresh run ID before calling the judge.** Keep the expected metadata with your job configuration. Score against that independent record. Reading the expected run ID back from the returned results would defeat the check.

## Run a local round trip

These commands work with the installed package in a fresh directory. The local rule looks for “30 calendar days” and succeeds on the original pair example. It only demonstrates the file format.

```sh
echo '{"judge_build":"phrase-1","rubric":"returns-v2","run_id":"job-41"}' > run.json
python3 -m empty_index_eval plan --bind run.json --mode pair > plan.json
python3 - <<'PY' > results.json
import json
from pathlib import Path

plan = json.loads(Path("plan.json").read_text())
answers = {}
for key, row in plan["rows"].items():
    answers[key] = "A" if "30 calendar days" in row["a"] else "B"
print(json.dumps({"plan_id": plan["plan_id"], "verdicts": answers}))
PY
python3 -m empty_index_eval judge --bind run.json --mode pair results.json
```

All five checks should pass. Now simulate the next job accidentally picking up the same file.

```sh
echo '{"judge_build":"phrase-1","rubric":"returns-v2","run_id":"job-42"}' > next.json
python3 -m empty_index_eval judge --bind next.json --mode pair results.json
```

Expect a plan mismatch and exit 2. Collect fresh verdicts for the new plan. Never put yesterday's verdicts under today's ID. Keep each run's files separate.

## Use a Python callback

```python
from empty_index_eval.binding import collect_bound, score_bound
from empty_index_eval.judges import CASES

def prefer_first(item):
    return "A"

meta = {"judge_build": "always-first-1", "rubric": "returns-v2", "run_id": "job-43"}
case = CASES["near-copy"]
saved = collect_bound(prefer_first, meta, case, mode="pair")
checks = score_bound(saved, meta, case, mode="pair")
print([c.key for c in checks if c.status == "fail"])
```

This time the file belongs to the right job. The judge still fails both order checks and both correctness checks. `collect_bound` identifies the run before the first callback, calls once per row and stops on an invalid label or exception. For your own data pass a reviewed [JudgeCase](JUDGES.md) to both functions.

## Contract for adapters

| Record | Exact fields |
| --- | --- |
| Expected metadata | `judge_build`, `rubric` and `run_id` as nonempty strings. Version the model, settings and prompt template in the build. Use the exact rubric or an immutable revision. |
| Plan from `bound_plan(meta, case, mode=...)` | `plan_id` and `rows`. Keep the ID and row keys in the adapter. Show the judge only the question, reference, candidates and your rubric. |
| Result for `score_bound` | `plan_id` from the original plan and `verdicts` mapping every row key to one label. Use `accept` or `reject` for single rows, `A`, `B` or `tie` for pairs. |

The plan ID is a SHA-256 digest of the schema, library version, metadata, mode, complete case and planned rows. Preserve the exact text. Changing even an unused case field invalidates the run. The exported plan includes case text, so keep it local when it contains sensitive material.

The CLI rejects mismatched plans, bare labels, unexpected keys, missing rows and invalid verdicts in bound mode with exit 2. The Python functions raise `ValueError` on these input errors. A valid file can still fail factual checks and exit 1. For the original `returns` case, omitting `--bind` retains the [plain verdict format](JUDGES.md), which has no run identity and permits incomplete evidence. Both CLI commands require `--bind` for every other case. Use the same `--case` and `--mode` when generating the plan and scoring the results.

**Trust boundary.** The ID detects accidental mix-ups. An adapter can attach the current ID to invented verdicts or change the inputs it actually sends. Use independent provider records to verify execution, costs and the actual model version. Only a separate review can establish whether the answer key is correct.
