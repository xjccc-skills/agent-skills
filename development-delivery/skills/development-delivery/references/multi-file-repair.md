# Repair independent files without losing a verified edit

Start with an immutable project baseline, one owner per file, the declared
input domain and stable check IDs. Include edge cases that are valid by
contract. If the worker adds an exception, cap or fallback, verify its
basis before retaining it. Never delete a guard automatically.

Use [file_repair.py](../scripts/file_repair.py) for a pair of deterministic
local edits. Parse and check each source independently. Keep an improving
proposal in isolated staging even when a sibling cannot be parsed. Bind
staging to the current baseline, runtime, dependencies and checks. Recheck
on any change. Preserve all original successes. Use `integrate` with a
callback that applies only the supplied edits to a fresh baseline, runs
the full public suite and restores the workspace. Return a complete check
map or None for a rejected proposal. Stop on infrastructure errors. Rerun
the final selection independently. A staged file alone is never acceptance.

After a failed method, change how the owner expresses the patch. For a
pure function with a single return value, ask for an expression in the
same language if the host can validate the whole reconstructed function.
On a further failure ask for explicit branches and the closest control.
Do not restrict answers to preselected business formulas. For stateful
work stay with source edits and direct observations. Keep the budget,
record all requests and stop when no new evidence or approach remains.
