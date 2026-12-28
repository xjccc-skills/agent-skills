# Handoffs

Hold candidate and config fixed. Derive fixtures from the contract. Isolate
writes. Record each check, failure and gap. Redact shared evidence.

1. Check sender output for presence, units, format and precision.
2. Verify reader effects on known-good input.
3. Send a fresh event through both. Inspect payload, persisted result
   and required artifacts directly, independent of receipts. Check content as
   well as existence.

Apply agreed tolerances. Check amount bounds and both orders of
overlapping updates. A round trip can mask faults. Give the owner the
first mismatch, expected example, actual payload and contrasting case.
If both ends pass, inspect the connection. Reopen others only for
independent defects. Keep verified edits. Split omissions into smaller
independent tasks.

For incidents share safe IDs, time and version. After rollback restage
only on a matching baseline. Before acceptance retest the repair, both
ends independently and the joined path.
