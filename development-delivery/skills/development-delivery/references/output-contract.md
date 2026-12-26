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
