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

For three to five files with deterministic checks, use
[bounded_repair.py](../scripts/bounded_repair.py). Try the full combination
first, then omit each file in turn and check singletons within the budget.
This bounded search can miss intermediate subsets. Hold a blocked chain
without discarding a verified peer. Share actual wire samples only as
observations, never as replacements for the declared contract.

Default to the requested source format. The optional expression-first
planner in `bounded_repair.plan` is for pure scalar results with supporting
paired evidence. Keep the ordinary file repair strategy otherwise. For a rejected expression,
request a plain body. For wrong behavior require explicit branches with a
contrasting observation. Count consecutive attempts with unchanged evidence
per owner. Stop after two stalls on the same failure class unless the scope
or evidence changes. Do not use a format failure to infer faulty behavior.

Before a behavior retry, check whether the first failing pair hides a
different error in that same function. For scalar checks use
`retry_examples` on public observations only. Preserve the original
control and add at most one distinct failure, such as an underestimate
after an overestimate. Keep observed values separate from expected values.
For null versus zero, name the changed input and its expected effect.
Do not send hidden acceptance tests, host instructions or coordination
notes as worker code. Measure both net checks gained and completed tasks.
Splitting one edit into two successful rounds can inflate the round rate.
