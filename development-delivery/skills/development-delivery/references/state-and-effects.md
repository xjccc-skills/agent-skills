# State transitions and external effects

## Verify a transition

Trace events in arrival order from actual prior state. Check eligibility
directly, even when accepting and rejecting produce identical state.
For each guard hold other conditions valid and try equality and neighboring
values. Include duplicates, late replies and competing attempts. Check
resulting state and effect count after each step, including ignored events.

## Dispatch and recovery

- Identify the owner, invariant and authority. Record intent and a stable
  operation ID before dispatch. Claim once atomically at the owner.
- Distinguish unsent, running, confirmed success or failure, and unknown.
  Reconcile lost receipts under the same ID. Retry only when the contract
  permits it, e.g. verified receiver deduplication. Keep uncertainty explicit.
- Disarm dispatch before replacing data. Invalidate obsolete bindings on
  restore, import, account switch or revocation even if IDs recur. Keep
  restored actions inactive until authorization and schedule are rechecked.
  Never promise detection of arbitrary manual rollback.
- Separate user state from execution results unless explicitly linked.
  Preserve confirmed results across later failures. Follow explicit sleep,
  restart and overdue policies. A missed window cannot justify replay.

In isolation simulate a reply lost after acceptance, revoked access, restart
and restore. Verify durable records, receiver effect counts and isolation
without touching live services, secrets or user data.

## Restoring a previous value

For a single replacement, verify that it is complete, applicable, current
and present under the contract. Flip one condition at a time. Include
distinct prior and incoming values, zero, false and empty data where valid.

If a reversed branch recurs, identify eligibility, the incoming field,
the retained field and the default separately. Check accepted and rejected
updates through the reader. Default only if the selected value is absent.
Use the specific contract for explicit clears, partial merges, conflicting
writers or uncertain effects. For trusted test plans see the
[comparison helper](evidence-gate.md).
