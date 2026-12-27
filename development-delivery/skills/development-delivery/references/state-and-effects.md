# State transitions and external effects

Use when the change touches durable writes, retries, overlapping work, permissions,
restored data or effects beyond its own transaction.

- Trace events in arrival order from the actual prior state. Separate
  event type, permission to apply it and resulting state. Check the full
  state and effect count after each step, including ignored events.
- Name the durable state owner, operation identity, invariant and authorization.
  Record the intent and stable execution identity before dispatch; claim once at
  the owner with the supported atomic transition. Check duplicates, late replies,
  concurrent attempts and isolation.
- Distinguish known-unsent, running, confirmed success/failure and uncertain
  outcome. Reconcile a lost receipt using the original identity; never issue a new
  operation merely because a response was absent. Retry a side effect only within
  an explicit contract (for example, verified receiver-side deduplication for
  that same event). Preserve an unknown outcome when proof is absent.
- On restore, import, account switch or permission revocation, invalidate obsolete
  execution bindings even if business IDs recur. Restored actions start inactive
  until their authorization and intended schedule are checked again. A supported
  recovery disarms dispatch before replacing data; do not promise detection of
  arbitrary manual rollback of the same store.
- Separate user state from execution result unless their contract explicitly links
  them. Preserve an earlier confirmed result if a later step fails. Treat sleep,
  restart and overdue work according to explicit policy, rather than assuming
  missed work was unsent or may be replayed.

Inject a lost reply after a local test receiver accepts an action, duplicate/late
requests, restored old data and revoked authorization. Verify durable records and
receiver effect counts, not only UI labels. Exercise restart and recovery without
touching real services, secrets or user data.

## Restoring a previous value

Check whether the proposed replacement is complete, applicable, current
and present under the actual contract. Hold other inputs fixed and flip one
condition at a time. Verify both the accepted replacement and the retained
previous value. Apply a default only when the selected value is unavailable.
Test zero, false and empty data wherever valid. Include a distinct nonzero
replacement to reveal reversed conditions. For trusted test plans see the
[comparison helper](evidence-gate.md).

If a repair repeats a reversed branch, ask the owner for the four decisions
separately before drafting the patch. For a single value where only null
means absent, the following worksheet is sufficient.

| Decision | Evidence required |
|---|---|
| When may the replacement take effect? | A pair where one condition flips eligibility |
| Which field carries the incoming value? | A qualifying replacement, including zero |
| Which field is the prior value? | A rejected update with a different prior value |
| What is the default? | No usable selected value |

Resolve the first conflict with the contract. Verify the actual selected
value through the reader after the change. Never substitute this policy for
explicit clears, partial merges, conflicting writers or uncertain effects.
