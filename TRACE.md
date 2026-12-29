# Did the judge stop when it decided?

A support assistant says it cancelled a subscription. The automated judge accepts that claim, checks again and finally sees a cancellation receipt. A dashboard that keeps only the last answer would hide the premature approval and the extra work.

In this fictional example, the lookup returns the same response each time. A separate billing record confirms the cancellation only on the last check. The team allows two attempts, one occurrence of an unchanged lookup and five cost units per case. These limits illustrate a policy you can change.

## Reproduce the failure

Run this with the library installed or from the repository root. The audit reads a finished log locally. It makes no requests.

```python
from empty_index_eval.trace import audit_trace

lookup = dict(action="lookup", input_id="case-1", observation_id="queued", cost_units=2)
trace = {
    "complete": True,
    "max_attempts": 2,
    "max_identical": 1,
    "max_cost_units": 5,
    "attempts": [
        dict(lookup, decision="continue"),
        dict(lookup, decision="accept", verified=False),
        dict(lookup, decision="accept", verified=True),
    ],
}

for check in audit_trace(trace):
    print(check.status, check.key, check.detail)
```

All five checks fail. The final confirmation cannot undo the earlier acceptance.

| Check | What happened | What to change |
| --- | --- | --- |
| `attempt_limit` | 3 attempts with a limit of 2 | Enforce a shared limit across retries and hand off unresolved cases. |
| `repeat_limit` | 3 identical lookups with a limit of 1 | Wait for a state change or request new evidence. |
| `stop_on_decision` | 1 more attempt after acceptance | Return on a final decision. Mark provisional votes as `continue`. |
| `verified_acceptance` | 1 acceptance failed independent verification | Check the billing record before declaring success. |
| `spend_limit` | 6 units spent against a budget of 5 | Reserve the next call's budget before dispatch. |

For a passing example, change the second attempt to a new observation with a confirmed receipt and end the run there.

```python
fixed = dict(trace, attempts=[
    dict(lookup, decision="continue"),
    dict(lookup, observation_id="receipt", decision="accept", verified=True),
])
assert all(c.status == "pass" for c in audit_trace(fixed))
```

These scenarios illustrate two possible histories. Keep the original trace intact when investigating a real incident.

## Connect a recorded run

Use one object per case. Choose the policy outside the judge and before inspecting results. Record each attempt once in execution order, including failed calls and retries. Use one consistent unit of work, such as a tool call or a judging round. Map concurrent branches separately if their decisions are independent.

| Field | Contract |
| --- | --- |
| `complete` | Boolean. True only when the log covers the full run including any work after the first final decision. |
| `max_attempts` | Positive integer. Total allowed attempts, including the first. |
| `max_identical` | Positive integer. Allowed occurrences of the same action, input and observation anywhere in the run, including the first. |
| `max_cost_units` | Optional nonnegative integer. Include to enable the spending check. |
| `reserve_units` | Optional positive integer with `max_cost_units`. Enables a separate `reservation` check on each recorded call. |
| `attempts` | Ordered list of step objects with the fields below. |

| Step field | Contract |
| --- | --- |
| `action`, `input_id`, `observation_id` | Three nonblank strings. Reuse an opaque ID for equivalent content within a run. Comparison uses exact string equality. |
| `decision` | `continue`, `accept` or `reject`. Both acceptance and rejection end the run under this policy. |
| `verified` | Optional boolean permitted only on `accept`. True means an independent outcome check succeeded at that step. False means it failed. Omit if unknown. |
| `cost_units` | Optional nonnegative integer in the same unit as the budget. Record incremental cost for that attempt. Use zero only for known free work. |

Keep identifiers local and opaque. Exclude timestamps and request IDs from the comparison if those change on every retry. Include meaningful changes in state. Never copy customer data, prompts or credentials into shared examples. Results contain counts and cost totals, which may themselves be sensitive.

The function returns a list of `TraceCheck` records with `key`, `status` and `detail`. It raises `ValueError` on malformed records, including unknown fields. Integer inputs must be at most 9,007,199,254,740,991. Booleans and floating-point values are invalid for counts and costs.

### A run can stay under budget and break its reservation

With a budget of 10 and a reservation of 2, one call costing 3 passes `spend_limit` and fails `reservation`. The latter also checks whether the full reservation was available before each dispatch. Starting a call with only one unit left breaks that rule even if it ends up costing one.

Recorded logs without `reserve_units` skip this check. Missing costs make it inconclusive unless a violation can already be proved from known costs. A trace can show the policy was violated. It cannot prove the runner actually set money aside.

## Decide what to trust

- **Fail.** A violation was observed. Investigate it even if other events are missing.
- **Inconclusive.** A partial log, an empty run or a missing final decision prevents any pass. Missing cost or verification data blocks the corresponding check. Recover the evidence before relying on the result.
- **Pass.** The recorded run met that specific policy. A rejected run has zero acceptances to verify. Use separate known-good cases to catch a judge that rejects everything.

For a release gate require every configured status to equal `pass`. Report failures and inconclusive runs separately. A repeated observation can be legitimate during polling, and changing fingerprints can hide a loop. The check cannot establish that the logger captured every event or that the verifier is trustworthy. Enforce live stop rules and budgets inside the running system.

## Stop a live loop between calls

`run_bounded` is optional. It calls a synchronous function you supply. Each call receives a one-based attempt number and returns a single step in the same format as the log. Start with this local simulation.

```python
from empty_index_eval.trace import run_bounded

def check_receipt(number):
    return dict(action="lookup", input_id="case-1", observation_id="queued",
                decision="continue", cost_units=2)

result = run_bounded(check_receipt, max_attempts=10, max_identical=1,
                     max_cost_units=5, reserve_units=2)
assert (result.stop_reason, result.calls, result.ok) == ("repeat_limit", 2, False)
```

The second lookup reveals that nothing changed. The runner prevents a third call. Raising `max_identical` to 3 in this example triggers a different stop after two calls. There is only one unit left and the next call needs a reservation of two.

| `stop_reason` | When execution ends |
| --- | --- |
| `accept` or `reject` | The step returns a final decision, even if verification failed. |
| `attempt_limit` | The last allowed call still needs another step. |
| `repeat_limit` | An observed fingerprint exceeds the allowed count. The excess call already ran. |
| `insufficient_budget` | The next reservation would exceed the total budget. This can prevent even the first call. |
| `missing_cost` or `invalid_cost` | A budgeted step omitted its cost or supplied an invalid value. The replay keeps the attempt and treats its cost as unknown. |
| `reservation_exceeded` | The reported cost of one call exceeded its reservation, even if the total still fits. |

Supply both `max_cost_units` and a positive integer `reserve_units` to enable budgeting. Choose a conservative upper bound for one call. The runner checks the remaining budget before dispatch and deducts the actual reported cost after each call. It cannot reverse an overcharge. Cost stops take priority over repeat stops, which take priority over the step's decision.

Use **`result.ok and result.stop_reason == "accept"`** before acting on an approval. A valid rejection can also have `ok=True`. The `checks` tuple reports the offline audit of `result.trace`. Budgeted runs retain `reserve_units` for replay. Read `result.trace` to get a fresh copy. Editing an exported copy leaves the original evidence and checks unchanged. Keep the stop reason alongside the trace because it can explain why an unfinished run stopped. The trace contains your identifiers and should stay private.

Step exceptions and other invalid records propagate without retry. Log individual calls in the adapter if you need evidence after an exception. The runner cannot interrupt a hung call, prevent internal retries or control work launched in the background. Set timeouts, retry limits and hard spending limits in the underlying client too.

## Audit the adapter boundary

A function may report one lookup while its client silently retries five times. Likewise, a callback can return `verified=True` after reading only a prediction. A clean trace cannot establish that either field is true.

1. For a test run, disable automatic retries in the underlying client. Count outgoing requests at the client transport. Compare request IDs and charges with the provider's usage record under the same run ID.
2. Before allowing an acceptance, have a separate verifier read the underlying business record. For a refund, check the transaction reference and final state. A pending observation stays unverified. Keep sensitive records outside the shared report.
3. Exercise an intentionally misreporting adapter offline. The counter below records five simulated requests. The callback claims success without a receipt. In your own test, provide a confirmed receipt, a pending one and a missing one.

```python
from empty_index_eval.trace import run_bounded

calls = []
def lookup(attempt):
    for _ in range(5):  # five simulated requests inside one callback
        calls.append("pending")
    return dict(action="lookup", input_id="refund", observation_id="pending",
                decision="accept", verified=True, cost_units=1)

run = run_bounded(lookup, max_attempts=1, max_identical=1, max_cost_units=1, reserve_units=1)
assert run.ok and run.calls == 1
assert len(calls) == 5  # the separate counter reveals the discrepancy
```

This deliberately false claim passes the trace check. Reject the integration when the independent counter or receipt disagrees. A real request limit belongs at the point where work is dispatched.
