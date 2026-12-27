# Verify coupled values

Trace one operation from input through storage and readback. Name each
field's unit, source, valid interval and conservation rule. Apply the
contract's precision and rounding at the specified step. Distinguish an
absolute value from a signed change, a remaining limit from the original
limit, and missing input from a valid zero.

Compute the proposed state for every affected field before committing.
Check both bounds and cross-field constraints after all adjustments.
Exercise the exact limits, one step either side, a reversal following a
partial operation and a case where only one field violates a rule. Include
a valid combination that would expose an overstrict guard. On rejection
check that no dependent record or side effect changed.
