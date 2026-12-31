# Coupled values

Trace units and bounds through storage and readback. Separate totals
from signed changes, remaining from original limits, missing from zero.
Preserve large values, IDs and exact decimals. Round only as required.
Before writes, check bounds and conserved totals. Test both sides,
equality, zero changes, reversals, unlimited values and rejection without effects.

For coupled bounds, construct an input that reaches each boundary
while the other guards pass. Check the value after the change. For
example, shrinking from 5 to a floor of 3 must exercise equality at 3
with room for existing commitments. A zero floor alone can hide errors.

Check each final expression for allowed syntax, length and AST size.
If allowed, use project checks or
[measure ASCII Python](../scripts/constraint_check.py)
with `--characters` and `--nodes`. Without tools, count the root,
operators, loads and all repeated subtrees by hand. Leave headroom.
Simplify duplicate terms, recount and retest signs, rounding and bounds.
Withhold readiness for unverified or exceeded limits.
