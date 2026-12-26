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

## Rework

Keep the failed report immutable. Add the original failing input and expected result as checks if not already present. Pass the same prior report to both commands below. Do not replace old scopes on old observations.

~~~sh
python3 "$GATE" plan.json --previous ../report.json --snapshot > ../snapshot2.json
# Collect new evidence on the revised project before verifying it.
python3 "$GATE" plan.json --previous ../report.json --receipts ../receipts2.json > ../report2.json
~~~

A pending check needs fresh evidence even when files are unchanged. Dropping a check or changing the pending target, input or expected behavior rejects the retry. A changed configuration or dependency invalidates that specific receipt. A matching prior pass may be carried forward only if allowed. For a genuinely revised requirement start a separate reviewed plan and retain the previous failure.

The program compares trusted artifacts. It cannot authenticate receipts, discover missing requirements, detect hidden file dependencies, or make a host pass the prior report. Keep policy, history, tests and evidence out of the model's writable scope. A matching report grants no merge or release authority and cannot replace project verification or required reviews.
