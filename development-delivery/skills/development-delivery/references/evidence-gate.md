# Optional local evidence check

Use this when a trusted host can capture observations, particularly across revisions or writers. The [checker](../scripts/evidence_gate.py) uses Python 3.11+ and the standard library. It reads files only. No automatic hook, telemetry, arbitrary command execution or dependency on another plugin. For a one-off review without a host, check the same facts directly and disclose gaps.

## Define the checks before implementation

The project owner supplies a nonempty JSON object. Each key is a required check. For example, save as plan.json at the project root, with existing send.py and read.py.

~~~json
{
  "packet": {"target":"service","config":"v3","input":2,"expected":{"size":2},"files":["send.py"]},
  "display": {"target":"client","config":"v3","input":2,"expected":"2 items","files":["send.py","read.py"]}
}
~~~

Include every relevant source, test, fixture and generated dependency in files. Use regular files inside the project. For external observations, an empty list requires the host to encode the artifact identity in config. Include required runtime, version, flags and input identity. Give each device or target its own check. Add separate checks for boundaries, observed incidents and required reviews. For a team, agree on the expected message first. Capture the real sender output and the consumer result through the connected entry point. Do not substitute a mock or a proposed example for either.

## Capture, then decide

Set GATE to the installed script path. Run in a stable project snapshot. Store evidence outside the candidate, with redacted references, controlled by the reviewer or host.

~~~sh
python3 "$GATE" plan.json --snapshot > ../snapshot.json
~~~

The host now runs the actual checks on that snapshot. Copy each scope from the snapshot taken **before execution**. Each receipt needs the actual state, observed JSON and a nonempty trace reference. A process exiting successfully with no assertion or a skipped target cannot support pass. This example shows the format only.

~~~json
{
  "packet": {"scope":"<packet scope>","status":"pass","observed":{"size":2},"ref":"job-71/packet"},
  "display": {"scope":"<display scope>","status":"blocked","observed":null,"ref":"job-71/display"}
}
~~~

~~~sh
python3 "$GATE" plan.json --receipts ../receipts.json > ../report.json
~~~

The host must check the process exit status. Exit 0 means the listed checks have matching observations, 1 means hold, 2 means invalid input. Any nonzero status must prevent acceptance. Only pass with a matching scope and exact JSON result counts. Object key order is ignored, types and array order matter. Other states are fail, blocked, skipped and unrun. Missing receipts become unrun. An optional separate --claims file maps check names to the states reported by the submitter. Disagreement holds the decision. Claims never create a pass.

Read plan and receipt numbers directly from the source JSON. The checker compares decimal and exponent forms exactly, ignoring trailing zeros (`1.20` matches `12e-1`). Integers, decimals, strings and booleans stay distinct. Signed decimal zero retains its sign. Values beyond the supported decimal range are invalid. Python hosts should use `read(path)` or `Decimal` from the original text. A binary float in a plan is rejected and a float observation cannot match a decimal.

Recapture old scopes and receipts for checks with decimal inputs or expectations. Keep the prior failures and review the original values before starting the new plan. Do not relabel old evidence with a fresh scope.

## Rework

Keep the failed report immutable. Add the original failing input and expected result as checks if not already present. Pass the same prior report to both commands below. Do not replace old scopes on old observations.

~~~sh
python3 "$GATE" plan.json --previous ../report.json --snapshot > ../snapshot2.json
# Collect new evidence on the revised project before verifying it.
python3 "$GATE" plan.json --previous ../report.json --receipts ../receipts2.json > ../report2.json
~~~

A pending check needs fresh evidence even when files are unchanged. Dropping a check or changing the pending target, input or expected behavior rejects the retry. A changed configuration or dependency invalidates that specific receipt. A matching prior pass may be carried forward only if allowed. For a genuinely revised requirement start a separate reviewed plan and retain the previous failure.

The program compares trusted artifacts. It cannot authenticate receipts, discover missing requirements, detect hidden file dependencies, or make a host pass the prior report. Keep policy, history, tests and evidence out of the model's writable scope. A matching report grants no merge or release authority and cannot replace project verification or required reviews.

## Enforce retests in a trusted Python host

For a repeatable local check, put this skill's scripts directory on the trusted import path. The [repair loop](../scripts/repair_loop.py) takes project callbacks. Define the relevant axes from the changed branch or incident, including values that must stay distinct. Supply independent expectations from the contract. This example covers a fallback where a valid replacement can be zero.

~~~python
from repair_loop import examples, run

def check(root, observe, repair):
    cases = examples({"old": [None, 0, 8], "new": [None, 0, 4]},
                     incidents=[{"old": 9, "new": 0}])
    plan = {}
    for i, sample in enumerate(cases):
        value = sample["old"] if sample["new"] is None else sample["new"]
        plan[f"replace/{i}"] = dict(target="local", config="v1", files=["replace.py"],
                                     input=sample, expected=value)
    result = run(root, plan, observe, repair, retries=1)
    return result
~~~

- Keep case IDs stable on resume. The Cartesian product and the union with incidents each default to at most 64 cases. Excess raises an error. Split large domains into separately required plans. The helper cannot infer valid values or business rules from a diff.
- Each round, `observe(key, sample)` must run a fresh, safe test and return `(status, observed_json, log_ref)`, or None for no receipt. The host supplies the true status. Provide `claims` as a zero-argument function returning the current declarations if available. Keep any external evidence separate and current. Never automate production writes here.
- For actual failures or mismatches, `repair(defects)` gets a copy of the failing inputs, expectations, observations and states. Route only safe details to the authorized writer. Ignore any proposed approval. The loop reruns the entire fixed plan, including earlier passes. Missing or stale evidence alone ends the loop on hold. Do not call an untrusted program as a callback.
- Store history outside the writable project. On restart use the same trusted plan and pass the last report as `previous`. Refuse acceptance on exceptions, absent results or `result["ready"] != True`. A successful check applies only to the stable revision tested. Review again after later edits. Recheck required external targets separately.

### Select cases and stop repeated failures

Use the full product for interacting state, replacement, permissions or uncertain dependencies. Only choose `independent=True` when the inputs drive separate decisions. It varies one input at a time around the first value of each domain. Keep required joint probes and incident inputs even when reducing optional coverage. For instance, independently calculated weekday and evening flags still need a joint check to catch an accidental dependency in a new implementation.

~~~python
from repair_loop import examples, focus, run

samples = examples({"day": [2, 5, 6, 7], "hour": [12, 19, 20, 23]},
                   independent=True, incidents=[{"day": 5, "hour": 20}])

def retest(root, plan, observe, send_for_repair):
    def repair(defects):
        send_for_repair(focus(plan, defects))
    return run(root, plan, observe, repair, retries=2, stop_unchanged=True)
~~~

`focus` selects the first failure per target. Where possible it adds a second failing example with one different field and a different expectation. Use separate targets for the producer, the reader of a known-good payload and their integration. Give the responsible writer only their redacted evidence. Preserve working peers and their tests. The smaller feedback never alters the plan.

With `stop_unchanged=True` the host still retests a no-op. If all declared file contents and failure details repeat, it holds the result with `stopped="unchanged"` instead of spending another available attempt. This compares consecutive rounds within one invocation. A changed file or failure allows another attempt within budget. At the budget limit, use the last report even if no stop reason was added. Default behavior keeps the original retry budget.

### Explain why a branch should change

For state recovery separate three decisions. First check every replacement
condition, then select the incoming or previous value, then apply the
fallback only when the selected value is absent. Include a legal zero,
a missing value and distinct old and new values in the plan. An accepted
zero must survive both retention and replacement.

Use `contrasts(plan, defects, fields=[...])` inside a trusted repair callback.
Order field names by the decisions to isolate. The helper returns at most
one pair of plan keys per target. One key must be a current failure. The
other is a **contract reference**. It can be a passing, failing or untested
case. Do not describe its expectation as an observation. The target,
configuration, dependency set and all other input fields must match.
Only the selected input and the expected result differ. Preserve the first
observed failure even if the contrast involves another failure.

~~~python
from repair_loop import contrasts

def explain_recovery(plan, defects):
    pairs = contrasts(plan, defects, fields=["committed", "revision", "value"])
    for target, pair in pairs.items():
        failed = pair["failed"]
        reference = pair["reference"]
        yield {
            "target": target, "changed_field": pair["field"],
            "failed_input": plan[failed]["input"],
            "observed": defects[failed]["actual"],
            "expected": plan[failed]["expected"],
            "reference_input": plan[reference]["input"],
            "reference_expected": plan[reference]["expected"],
        }
~~~

Use the same immutable project plan throughout the run. With no matching
pair keep the original failure and identify the missing control. Do not
invent a result or relax the full retest. Use only public, redacted cases
for feedback. Keep independent scoring probes outside this plan.

## Reconcile worker claims with receipts

When workers use a three-state vocabulary, keep their original claims and
the host's decision separately. Call the Python helper with receipts from
the actual observed snapshot. Never rebuild an old scope from today's files.

~~~python
from evidence_gate import reconcile

review = reconcile(plan, receipts, root, claims={"packet": "ok", "display": "unknown"})
for key, decision in review["decisions"].items():
    record(key, decision, review["report"]["checks"][key], review["conflicts"].get(key))
if not review["ready"]:
    hold_for_review()
~~~

A matching pass yields `ok`. A matching failure or a pass contradicted by
the observed value yields `bad`. Stale, missing, blocked and skipped checks
yield `unknown`; keep the exact reason in the report. A conflict blocks
the combined decision even if all observations pass. Use the outer
`ready` for this decision. A correctly classified report can still describe
a failed product. Check any required worker responses separately. An absent
claim supplies no evidence.

## Stop a retry with identical observations

Use `run(..., stop_equivalent=True)` for deterministic checks on a fixed
plan. After retesting, the host compares the status and typed observation
of every check, including earlier successes. Trace IDs, file contents and
self-reports are excluded. When a further retry is available but nothing
observable changed, the loop returns `stopped="equivalent"` and keeps the
failure open. Both stop policies default to off. If both are enabled,
observable equivalence takes precedence.

A changed result can be a regression. Check which failures cleared and
which new cases failed. A partial improvement never counts as acceptance.
For volatile targets, missing observations or a new test plan, investigate
the evidence before deciding to stop or switch approaches. Identical sampled
outputs do not establish equivalence on untested inputs.

For a host that stages multiple writers, compare rollbacks as well. After
a complete retest use `repeated_attempt(before, after,
previous_rejections=old_errors, rejections=new_errors)`. Pass typed outcomes
keyed by stable check IDs. Exclude trace IDs and file hashes from those
values. Rejections are maps of writer names to stable nonempty reasons, or
empty maps when no candidate was rejected. If both maps and all outcomes
repeat, stop that approach even if another writer edited the file. A new
rejection reason warrants fresh diagnosis. Keep the failure open in either
case. This helper does not skip the retest or switch writers automatically.
