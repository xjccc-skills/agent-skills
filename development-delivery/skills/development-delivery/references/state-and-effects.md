# State transitions and external effects

Use when the change touches durable writes, retries, overlapping work, permissions,
restored data or effects beyond its own transaction.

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
