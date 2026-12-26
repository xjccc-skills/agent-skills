# Repair a bounded source change

Use the [host helpers](../scripts/patch_feedback.py) for a deterministic,
single-function edit inside an already isolated project. The host owns the
path, signature and language. Ask for a body. If the worker returns a full
declaration, accept only a matching wrapper via `function_body`. Record the
wrapper separately. Rebuild the original declaration, validate the entire
module and compile before running it. The helper alone cannot authorize
execution or verify arbitrary code.

Use `contrast` on public observations for one target. Include the actual
failure and one nearby control with a different expected result. If no such
control exists, keep the failure and request missing evidence if necessary.
When a repair stalls, localize the remaining condition and try a different
branch structure. Limit feedback to the changed scope. Do not transmit held-out
checks. A change to a test, dependency or peer requires a new scope.

Key `edit_id` by the current baseline, test plan, runtime and dependencies.
Only suppress repeated local proposals on that same scope. Retain previously
passing results and require an additional pass before replacing a candidate.
Run fresh project checks and independent acceptance on the integrated result.
Count a repeated model reply in token and attempt totals even if execution
was skipped. Report stalled changes and missing checks separately.

## Feedback after rejection

- A bare label or a single sample value in a source field cannot implement
  a function. Ask for executable statements returning the result for every
  input. State the available parameters. Keep example outputs separate from
  the name of the source field.
- For a rejected local declaration, identify the permitted syntax before
  requesting new logic. If project rules permit an additional declaration
  form, test it in isolation, keep assignment and call checks intact, then
  repeat full acceptance. Record a changed tool policy separately.
- If an edit gains checks but breaks a control, give the owner both actual
  observations from that rejected edit. Keep the previous file. On boundary
  failures, include the exact limit and the adjacent input that must behave
  differently. Preserve the unit before reasoning about rounding.

## Decide before another request

Use [retry_policy.py](../scripts/retry_policy.py) with observations from
trusted tools. Separate malformed responses, syntax or type errors, broken
wire contracts and incorrect behavior. For format errors request statements
that implement the function, never a sample label. For compilation failures
give the diagnostic and supported operations. For a contract failure supply
the expected field, unit and observed payload. For logic errors contrast the
failing input with a nearby passing input. Keep held-out probes private.

Use a stable scope for the target file, plan, runtime and actual dependencies.
Record the key from `next_request` when a request is made. Do not include
timestamps or unrelated edits. When the same plan and observations recur,
stop before generating another reply. Keep failed checks unresolved.
For connected writers, `route` receives independent checks in dependency
order. On retry revisit only the first failing writer. If all independent
checks pass but integration fails, investigate the boundary before any new
edit. Always recheck the integrated result.

If two faults cancel out, a correct endpoint alone can break a previously
passing integration check. After rollback, retain the independently verified
file separately. [Restage the endpoint](candidate-guard.md) only after the
baseline and peer scope match and independent checks pass again. Select the
next writer using the staged observations. On failed integration restore the
previous combination. Do not accept the isolated proposal as final evidence.
