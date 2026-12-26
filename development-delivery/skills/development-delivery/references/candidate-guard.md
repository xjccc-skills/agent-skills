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
