# Compatibility, migration and recovery

Use for schema/version changes, public contract changes, rollout or other
difficult-to-undo operations. A readiness review remains read-only.

- Identify the precise candidate, target/version and affected consumers. Preserve
  the old wire format, semantics, identity and storage until an authorized
  transition; distinguish a supported old-client rollback from a new-client export.
- Confirm recovery before an irreversible write. For a database upgrade, preserve
  a verified pre-migration copy, including settings and all required state.
  Test that the prior consumer can actually read a separate copy before replacing
  live data. If required backup/readback fails, stop rather than migrate. Isolate
  or clean the incomplete artifact created by that attempt; never overwrite a
  previously verified copy or leave invalid output available for recovery. Apply
  the gate to all supported paths, including manual install and automatic update.
- Trace each statement against the object and transaction that exist at
  that step. Verify the final schema, constraints, indexes and reader output
  after reopening. A successful write to a replaced object proves little.
- Verify transaction/commit boundaries, restart/resume, re-entry, interrupted/failed
  writes and recovery using isolated synthetic fixtures. A failed operation must
  not publish a new schema/version or lose an old durable result.
- Check the artifact contract and exact source revision. Build/CI, signature,
  published distribution, clean install, update and target-device acceptance are
  distinct receipts. Run the representative consumer against candidate output.
  Exercise the rollback or containment route before claiming release readiness.

Choose only affected targets; don't weaken the recovery gate to make one path pass.
Pre-publish checks require the appropriate candidate and gates, not an already
published release. Actual external rollout requires separate authorization.
