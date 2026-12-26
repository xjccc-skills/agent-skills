# Validate a constrained edit

Use a project-defined contract for a bounded worker. Keep ownership, permitted paths,
tests and approval outside the response. For ordinary edits without a host, inspect
the proposed artifact and run project checks directly.

1. Name independent decisions before asking for implementation. For shared interfaces
   separate existing fields from derived fields. For evidence use one status per
   target and match the actual version, configuration and observation. For recovery
   check [selection and fallback](state-and-effects.md).
2. With a trusted Python host, [decode](../scripts/output_contract.py) one JSON
   object with exact field names, scalar types and optional choices. Reject malformed,
   duplicate, empty, missing or extra fields. Preserve zero and false.
3. Apply domain checks and render into a temporary candidate using a trusted
   adapter. Never execute arbitrary model text. Check the artifact with its actual
   parser and compare the observed interface to the contract before promotion.
4. Return a specific validation error to the owner. Charge failed attempts to
   the same budget. Keep the previous files intact on rejection. Recheck the
   combined result and all required reviews before delivery.

~~~python
from output_contract import decode

fields = {
    "unit": {"type": "string", "enum": ["seconds", "minutes"]},
    "count": {"type": "integer"},
}
decision = decode(raw_response, fields)
~~~

The helper checks shape only. Range checks, meaning, external evidence, atomic
writes, authorization and safe execution belong to the project.

## When a valid reply still fails

- Give the worker the permitted operations and boundary rules up front. Test
  the two endpoints independently, especially for half-open ranges.
- For an unchanged field, prefer copying the original value in the trusted
  adapter if the contract permits. Otherwise compare the serialized value and
  type on every input, including null and zero.
- When the host owns observations, use the [evidence check](evidence-gate.md)
  for each target. Keep a failed observation distinct from missing evidence.
  Record conflicting claims alongside the actual status.
- Compare outcomes on the same inputs after a retry. Changes to whitespace
  or parentheses alone do not establish progress.

## Keep unchanged fields outside the worker schema

Only expose the derived fields to the writer. For flat scalar records,
combine the validated decision with a snapshot of the protected fields.

~~~python
from output_contract import decode, preserve

derived = decode(raw_response, {"visible": {"type": "boolean"}})
candidate = preserve({"count": source["count"]}, derived)
~~~

Overlapping keys raise an error even when both values look equal. The
merge is shallow. Check the serialized result with the actual consumer.
Do not copy sensitive fields into a response outside their allowed scope.

When a parser rejects a candidate, show the owner the redacted candidate,
the exact diagnostic and the permitted names and operations. Distinguish
the rejected text from the version still on disk. After changing strategy,
retest the original failure and every previously passing control.
