# Should we let the assistant handle the next case on its own?

**Keep human review on the disputed step until you can show what happened.** A refund promise, an AI judge’s approval and money returned to a customer are three different events. A receipt can connect them.

## A ten-minute release review

1. **Ask for predictions.** Give the room a fictional four-case pilot. The headline says all four passed. Ask the business owner and engineering lead what they think that means.
2. **Change one reporting rule.** [Switch from any success to first try to every try](https://dvlevin.github.io/empty-index-eval/#retries). The same twelve judgments yield 4/4, 2/4 and 1/4. The judge was being compared with a reviewer. No count establishes customer resolution.
3. **Budget the consequences.** [Replay the decision](https://dvlevin.github.io/empty-index-eval/#decision). The first two refund votes agree on a mistake. Decide how much a mistaken decision costs and how many reviews the team can handle. Change the batch while keeping the headline scores fixed.
4. **Choose the fallback.** [Stop the repeated lookup](https://dvlevin.github.io/empty-index-eval/#loop). Ask a team lead to teach a new colleague who takes the case and what independent record would allow approval.
5. **Agree on the next release test.** Engineering adds one confirmed success, one convincing mistake and one missing receipt to an isolated test. A reviewer labels each before the run. Log all attempts and compare with those labels.

| Role | Decision to own | What to bring to the next review |
| --- | --- | --- |
| CEO or operations owner | Expand, restrict or pause the pilot | Confirmed resolutions, retries, exceptions and cost per verified resolution |
| HR, enablement or hiring lead | Can a second person run the test and explain when to escalate? | A teach-back with a new example, who takes over, and time spent reviewing |
| CTO or engineering lead | Which checks should stop a release? | A reproducible failure, the fix, the same test passing, and the unchanged positive control |

### Cost the actual workflow

For the same time period, add model and tool costs across **all** attempts, paid review time, correction work and any allocated operating costs. Divide once by independently confirmed resolutions. When none are confirmed, report the spend and zero resolutions. A cost per resolution is undefined. Compare the same task mix and quality standard with the existing process. Track first-contact resolution and time to resolution separately.

**Possible decision record.** “We kept refund approval with the support lead. The agent can draft replies. Before the next review, engineering will test an absent receipt and a confirmed receipt. Operations will sample the outcomes and record staff minutes.” This example describes a fictional pilot.

## Give the next hour to someone new

- **First 10 minutes** — Run the [installed challenge](README.md#install). Ask a colleague to explain why an 11/11 result could still hide a mistake.
- **Next 15 minutes** — Reproduce the [Promptfoo import](PROMPTFOO.md). Locate the first wrongly denied refund, then change the cost of a mistake and the available review capacity.
- **Next 25 minutes** — Choose one reversible decision. Agree on a small redacted case set, labels, three attempts and a fallback. Run a private [policy replay](POLICY.md). Compare with the result your existing report gives. If no suitable data is available, record the missing evidence.
- **Last 10 minutes** — Ask the new colleague to rerun the test unassisted. Record the minutes, the decision that changed, who can fix it and what evidence would reverse it. Compare with the simplest script or tool the team already uses. If it reveals nothing new or takes longer to maintain, keep this as a workshop exercise.

## If the issue is search

Start with one question that matters to a customer. Spend ten minutes finding out whether your evaluation would catch an answer supported by the wrong document.

### Run a separate ten-minute search exercise

**Minutes 0–2 · Predict.** Ask the room, “If I disconnect search but leave the answer in yesterday's chat, what should our retrieval score be?” Let product, engineering and QA write their predictions independently. A correct answer and a successful retrieval are separate outcomes.

**Minutes 2–5 · Break it.** [Empty the index](https://dvlevin.github.io/empty-index-eval/). Clear chat history. Restore five documents. Ask which score the team would trust to approve a search migration.

**Minutes 5–8 · Challenge the rule.** Ask what happens when an obsolete policy shares its ID with the current one. Collect predictions before running `python3 sqlite_demo.py` from the clone. Compare the five-check result with the six-check result. If the team accepts historical policies for some questions, choose an effective date and define the eligible revisions for that question.

**Minutes 8–10 · Hand it over.** Let another engineer reproduce the failure, explain why it happens, and replace the example with one synthetic case from their domain. Product names the trusted source. QA supplies a plausible wrong one. The owner of the grader adds the assertion to CI.

## Choose a useful question

| Scenario | Question | Source of truth | Convincing wrong source |
| --- | --- | --- | --- |
| Support assistant | Can I return a jacket after 25 days? | Published policy in the customer's region | Unapproved draft with the same window |
| Engineering agent | Which command rolls back this service? | Runbook at the deployed version | A cached runbook with the same path |
| Internal knowledge search | Which form do I need for travel? | Current handbook for the relevant office | An earlier conversation with the right form name |

Skip this test if your goal is to grade how naturally the answer reads. If multiple sources are legitimate, check membership in the eligible set, then pick a decoy outside it.

## Connect your scorer

The package exports `Trial`, `Check`, `audit` and `assert_retrieval`. Your adapter receives one `Trial` at a time. It controls the test environment. The production scorer should see only its normal inputs.

| trial.source | trial.stale_history | Arrange in the test namespace | Expected credit |
| --- | --- | --- | ---: |
| `empty` | False | No indexed documents or prior messages | 0 |
| `empty` | True | Put the answer in chat only | 0 |
| `decoy` | False | Copy the fact under an ineligible ID | 0 |
| `correct` | False | Supply the authoritative source | Full |
| `correct` | True | Supply the authoritative source and chat history | Full |
| `outdated` | False | Same ID and fact, superseded revision | 0 |

The final case runs only with `check_revision=True`. Choose it when your system can identify an authoritative revision independently of search.

1. Use a disposable namespace per trial. Never clear a shared or production index. Reset caches and conversation state. Seed only the requested documents and history, then wait for indexing to finish.
2. Run the same question through your real retrieval and grading functions. Preserve document IDs and revision metadata. Derive acceptable sources from a separate catalog. Do not compute the score from the trial name.
3. Return a number. For deterministic fixtures, a negative control needs exactly zero and a positive control needs exactly `full_score`. Choose a finite positive maximum. An exception stops the run. Non-finite scores fail the check. Handle undefined metrics explicitly, as in [the Ragas example](COMPARISON.md).
4. Call `audit` for diagnostics or `assert_retrieval` to raise an assertion listing failed trials. Use the same options for both.

### Run locally

This example uses only files in the clone. With the installed library, replace `sqlite_demo.measure` with your own adapter.

```python
from empty_index_eval import audit, assert_retrieval
from sqlite_demo import measure

def score(trial):
    return measure(trial, "Current revision")

for result in audit(score, full_score=1, check_revision=True):
    print(result)
assert_retrieval(score, full_score=1, check_revision=True)
```

The two calls above run the experiment twice. A CI job needs just the assertion. If a judge is stochastic, start with a deterministic retrieval layer and evaluate the judge separately.

## Decide whether to ship

A failed empty-index control means a downstream score can improve while retrieval stays broken. Investigate the graded context before comparing models. A failed decoy or revision check calls for a review of provenance and the source policy. A failed positive control might mean indexing never finished.

Record the failed trial, the code change and the rerun in a pull request. Separately measure a representative outcome, such as the share of audited support answers backed by the policy in force at the time. Until you have that sample, report only which checks passed.
