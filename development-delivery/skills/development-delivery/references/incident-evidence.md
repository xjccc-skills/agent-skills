# Isolate a fault with evidence

Use when the cause or recovery is uncertain. Keep a status review read-only;
repair, replay, credential access, deployment and configuration changes require
their own scope. Start with authorized, minimal and redacted observations.

1. Follow one affected example across the relevant input, transport, processing,
   storage, serving and rendering stages. Establish the last verified success
   and earliest failed or unverified boundary. Missing telemetry is not proof
   that a request didn't arrive.
2. Correlate safe request identifiers, timestamps (including clock/timezone),
   versions and observed outcomes. A nearby resource spike or separate failure
   is a lead, not a cause. A healthy different request does not establish the
   original request's recovery. State disconfirming evidence.
3. Assign distinct investigation boundaries (for example, authorization/transport
   versus the receiving process and durable receipt). Share the same case
   identifiers and time range, keep one owner per boundary, and coordinate
   observations so different roles do not duplicate requests or touch production.
   Use only roles that have independent evidence or can resolve the uncertainty.
4. Confirm the fault; if reproduction is unavailable, name the missing
   observation. For an authorized fix, exercise the original failure-to-recovery,
   including relevant duplicate or late requests. Show the resulting receipt and
   user-visible behavior; don't relabel ambiguous progress as success.

Use synthetic or authorized isolated inputs; do not expose real credentials or
private records, change production, or replay uncertain effects to obtain proof.
