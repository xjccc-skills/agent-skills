# Keep the last verified candidate

Use this for deterministic repairs with a trusted host. Keep the original
candidate, fixed project checks and independent acceptance probes separate.

1. Start with the smallest complete worker contract. On failure give the
   responsible owner the failed input, actual and required output, current
   file, rejected proposal, allowed operations and the relevant full rules.
   For missing evidence obtain an observation before proposing another edit.
2. If the same approach failed, switch representation. For bounded choices
   ask for typed decisions, validate them and have the host render the file.
   Without a suitable adapter use a focused code change and direct retests.
3. Stage each attempt in a disposable copy. Run the same checks with stable
   IDs including downstream consumers. Reject execution errors. The
   [helper](../scripts/candidate_guard.py) compares boolean outcomes. Keep a
   candidate only if it preserves every pass and gains at least one. Retain
   rejected observations separately. Do not roll back unrelated user work.
4. A host may try a predeclared small set of alternatives on cheap local
   checks. Charge every trial, including rollbacks. Never explore live writes,
   approvals, evidence labels, uncertain effects or external services this way.
   Stop at budget, when all checks pass or when the plan changes.
5. Recheck the integrated candidate and any independent probes. A retained
   partial improvement is still incomplete. Require both final reviews.

Use only a host-owned domain and a validated flat decision. For example,
`alternatives(decision, domains, limit=8)` yields the original and then
one-field changes in domain order. Evaluate each against the best retained
candidate with `compare(previous, current)`. A changed scope needs a new
baseline. Do not infer readiness from a total score or a tool's keep flag.

## Continue from a verified partial improvement

When several fields interact, repeatedly exploring the original choices
can miss the combination of two fixes. For deterministic local projects
with a trusted adapter, use `refine` with the same total budget.

~~~python
from candidate_guard import refine

result = refine(decision, domains, baseline, evaluate_copy, limit=8)
if result["choice"] is not None:
    stage_for_integration(result["choice"])
~~~

`baseline` maps stable project check IDs to actual booleans. The callback
must render the proposed decision into a disposable copy, run all checks
on the same plan and return the same keys. Return `None` on a rejected
candidate. Propagate infrastructure failures. Keep real files outside
this callback. Neither the callback nor the search may read hidden probes.

Each pass tries unseen single-field changes from the last improvement,
using a shared limit across all passes. File formatting, a larger total
with a previously working case lost, and repeated candidates cannot advance
the search. Record the starting decision, each test result and the selected
candidate. This helper does not persist files or infer release readiness.

## Recheck an isolated file after a joint rollback

A trusted host can store a receipt with three entries. Use a scope digest
covering the owner, path, contract, dependency versions, runtime and test
plan, an artifact digest of the proposed source, and a nonempty map of
independent check IDs to boolean results. Recompute the scope from the
current project. Keep receipts separate from worker responses.

~~~python
from candidate_guard import restage
from evidence_gate import digest

receipt = dict(scope=original_scope, artifact=digest(proposal), checks=observed)
if restage(receipt, current_scope, proposal, rerun_in_clean_copy):
    stage_for_integration(proposal)
~~~

The callback must run fresh checks against the supplied file and return the
same IDs. A mismatch or failed observation prevents reuse. Treat malformed
receipts and changed check IDs as errors. Verify the assembled project again.
