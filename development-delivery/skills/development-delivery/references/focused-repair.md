# Focus on the unresolved contract

The coordinator inspects the source and tests before delegation. For a
pure function whose full contract is explicit, pass the unchanged signature,
units and compact public input-to-output examples. Omit a broken body only
when no side effects, preconditions or unstated behavior depend on it.
Otherwise show the actual edit and its necessary callers.

Use [focused_repair.py](../scripts/focused_repair.py) with observations from
one owner at a time. Keep at least one failure, a different failure when
present and a nearby passing control when available. On retry also show
the actual outcome, the current implementation and the rejected operation.
Never supply a formula inferred from a finite table or use private grading
examples. Keep format repair separate from a change in meaning.

If only one owner still fails locally, freeze other edits against their
verified baseline, send only that owner's evidence and any required wire
message, then rerun every owner and integration on the new snapshot.
Do not guess an owner from an integration-only failure. Measure first-pass
and final completion separately, including stalled and rejected attempts.

When a trial edit fails, keep the current working snapshot separate from
the candidate. Use `retry_witness` to show one new regression or remaining
failure with its exact input, active result, proposed result and target.
Discard the witness on a source, test or upstream change. A compile rejection
has no observed value. Report its diagnostic instead. Before requesting a
rewrite check that the host accepts valid local operations in the target
language. Never turn a host limitation into a product requirement.
