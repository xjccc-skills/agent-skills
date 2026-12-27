# Check the handoff

Freeze one contract example and derive expected values independently
of the implementation under test. Capture the original failure before
comparing a repair. Use one revision and configuration for these checks.

- Inspect the actual sender output against the agreed wire representation.
- Feed a known-good message to the reader and verify its observable effect.
- Send a fresh event through both and verify what crosses the boundary
  and what the consumer retains. Offsetting errors can hide in a round trip.

Check units, presence, precision and allowed tolerance. For overlapping
updates exercise both orders. Record which observation each receipt proves.
An untested endpoint stays unverified even if the joined example passes.

Send the first mismatch to the responsible owner with the agreed example,
actual message and a contrasting case. If both ends pass separately, inspect
the connection. Reopen another owner only for an independent defect. Split
omitted work into smaller independent batches and preserve verified edits.

For incidents share safe identifiers, time and version. After rollback,
restage only on a matching baseline. Rerun the repaired side in isolation,
both contract checks and the joined path before accepting.
