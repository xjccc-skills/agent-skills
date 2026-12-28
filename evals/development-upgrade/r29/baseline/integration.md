# Handoffs

Hold candidate and config fixed. Derive fixtures from the contract. Isolate
writes. Record each check, failure and gap. Redact shared evidence.

1. Capture the unmodified sender output, including units and precision.
2. Give the consumer an independent known input and verify its effects.
3. Connect both sides. Inspect actual payloads, stored values and
   artifacts after success, rejection and recovery. Check receipts against
   the same revision and inputs.

If both ends pass, inspect the connection. Reopen others only for
independent defects. Keep verified edits. Split omissions into smaller
independent tasks.

For incidents share safe IDs, time and version. After rollback restage
only on a matching baseline. Before acceptance retest the repair, both
ends independently and the joined path.
