# Coupled values

Trace inputs through storage and readback. Track each field's source,
unit, bounds and conserved totals. Distinguish totals from signed changes,
remaining from original limits and missing from zero. Unlimited has no
finite cap. Preserve large values and IDs without truncation. Parse
decimals exactly from source text. Honor precision and rounding rules at
the specified step.

Guard each calculation before use. Compute all proposed fields before
commit. Check both bounds and cross-field rules after adjustments.
On rejection verify unchanged records and no side effects.

Where applicable, test each limit and one step either side, an empty
allocation, zero, unlimited and very large inputs, a reversal after
partial use and a single invalid field. Include a valid case that catches
overstrict guards.
