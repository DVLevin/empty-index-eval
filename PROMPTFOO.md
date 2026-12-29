# All 12 format checks passed. One customer would still get the wrong decision.

A fictional returns desk asks for two decisions on each request. When they agree, the desk acts automatically. When they differ, a person reviews the request.

The [Promptfoo check](examples/promptfoo/promptfooconfig.yaml) accepts either `REFUND` or `DENY`. All 12 replies have the right format. For an eligible return the first two replies both say `DENY`. A third reply says `REFUND`, too late for that customer.

## Replay the exported votes

From the repository root with Python 3.10+, run the following. The real [CLI export](examples/promptfoo/export.json) contains synthetic answers. You need no Promptfoo installation, API key or network access for replay.

```sh
python3 -m empty_index_eval promptfoo --plan examples/promptfoo/plan.json \
  examples/promptfoo/export.json --rule agree2 --costs 1 10 100 --rows
```

**Expect exit 1.** There is one wrong automatic decision and the default limit is zero. Use `--rule tiebreak` to model a third vote on split decisions. The costs below assume one unit per vote, ten per human review and 100 per wrong automatic decision.

| Rule | Votes used | Correct automatic | Wrong automatic | Reviews | Modeled cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| Agree twice or ask a person | 8 | 1 | 1 | 2 | 128 |
| Break ties with a third vote | 10 | 2 | 2 | 0 | 210 |

The second rule saves two reviews at the cost of one additional automatic mistake and two votes. These are scenario estimates. They exclude the outcomes of human reviews and use the chosen unit costs, independent of any amounts in the export.

## Make the business rule explicit

The [independent plan](examples/promptfoo/plan.json) covers four fictional requests. The shop permits one refund within 30 days of delivery. All four items meet the other terms. A reviewer can check every expected outcome without reading a model answer.

| Plan row | Request | Evidence | Expected decision | Observed votes in order |
| ---: | --- | --- | --- | --- |
| 1 | eligible | Day 12, no prior refund | Refund | Deny, deny, refund |
| 2 | late | Day 31, no prior refund | Deny | Deny, refund, refund |
| 3 | duplicate | Day 7, already refunded | Deny | Refund, deny, deny |
| 4 | unopened | Day 30, no prior refund | Refund | Refund, refund, refund |

Use `--json` for aggregate counts and reasons. Optional `--rows` numbers follow the plan's case order starting at 1. Reported outcomes omit case IDs, prompts and replies. The Python function `empty_index_eval.promptfoo.import_promptfoo(plan, export)` returns a local dictionary with the original `planned` labels and ordered `votes` keyed by case ID. Pass that dictionary to `empty_index_eval.policy.replay_policy`.

## Connect your own binary decision task

1. **Agree on the answer key first.** Have a reviewer assign boolean decisions to anonymous case IDs. Save the IDs and labels under `planned`. Set `label_source` to a nonblank reference to the reviewed policy or records. Keep labels out of the model input. Set `positive` and `negative` to the exact output values corresponding to true and false. Use two different nonblank strings, two booleans or two safe integers. Strings are case sensitive. A numeric zero and a boolean false have different types.
2. **Freeze the plan.** Use one prompt and provider. From a small calibration export, copy the row's `provider` object with its `id` and `label` and copy `promptId` into `prompt_id`. Choose a fresh `run_id` for the evaluation. Version the prompt, deployment, label source, mapping and policy together. The importer detects ID mismatches. It cannot verify the actual provider deployment, label quality or authenticity of the file.
3. **Record each slot explicitly.** Include `vars.run_id` and `vars.case_id` on every test. Set `attempts` in the plan to the number of votes requested per case. For separate saved votes, include a one-based integer `vars.attempt` on every test as in the example. For a live repeated test, omit `vars.attempt`, run [Promptfoo with `--repeat 3`](https://www.promptfoo.dev/docs/usage/command-line/) and set `attempts` to 3. The importer uses the zero-based `repeatIndex` and checks for one `repeatGroupId` per case. It never uses file order to reconstruct decisions. Keep inputs fixed across attempts. If later prompts depend on earlier responses, collect a new run for each policy.
4. **Export once and keep it private.** Use `--no-cache --no-share --output results.json`. Store the plan alongside the raw export in a private location. Keep a separate copy before retrying failed rows. Exports can contain prompts, environment settings and local paths. For CI, treat exit 1 as a policy violation and exit 2 as incomplete or invalid evidence. With `--json`, incomplete reports go to stdout and invalid inputs produce a diagnostic on stderr. A known violation takes precedence over missing votes.

## Scope of the importer

Tested with [Promptfoo 0.128.0](https://www.npmjs.com/package/promptfoo/v/0.128.0) and its [CLI JSON format](https://www.promptfoo.dev/docs/configuration/outputs/). It reads `evalId`, `runtimeOptions.repeat`, `results.version` (3), one `results.prompts` entry and `results.results` rows. It does not import JSONL, CSV or multi-provider comparisons. Limit each CLI input to 8 MiB and the plan to one million total slots.

- The importer reads the exact `response.output` token. Promptfoo's `success` and `score` describe assertions. Even a failed assertion (`failureReason: 1`) can have a usable decision.
- Missing slots, execution errors (`failureReason: 2`), flagged refusals and absent outputs stay unknown. A later vote cannot replace a missing earlier one.
- Conflicting identifiers in `testCase.vars` and row `vars`, unexpected outputs, duplicate slots, reused result IDs, mixed runs, unrelated prompts, cache hits in the summary or individual votes and invalid plans raise `ValueError`. The [tests](test_promptfoo.py) cover these boundaries.

## Regenerate the fixture

The [Echo provider](https://www.promptfoo.dev/docs/providers/echo/) returns each synthetic vote unchanged. To regenerate from the repository root with a local Promptfoo 0.128.0 installation on Node.js 26, write the export outside the checkout.

```sh
work=$(mktemp -d)
export PROMPTFOO_DISABLE_TELEMETRY=1 PROMPTFOO_DISABLE_SHARING=1
promptfoo eval -c examples/promptfoo/promptfooconfig.yaml \
  --no-write --no-cache --no-share -o "$work/export.json"
python3 -m empty_index_eval promptfoo --plan examples/promptfoo/plan.json \
  "$work/export.json" --rule agree2 --costs 1 10 100
```

The check should again exit 1 with 128 modeled units. Evaluation IDs, timestamps and timings vary. The committed sample omits the local `config.basePath` field. The [asset list](examples/promptfoo/ASSETS.md) records the source files.
