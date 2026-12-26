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
