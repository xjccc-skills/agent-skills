# Regressions

Hold inputs and dependencies fixed. Reset state for the original, each edit
alone, interacting edits and the full diff. Never infer missing baseline
behavior from the spec. Independently recompute each path from its
actual inputs. Trace intermediate values, early exits and effects in order.
Check that rejection preserves protected state.

Compare observable outcomes to the contract. For each variant, count only
new failures as regressions. Track fixes and prior defects separately.
Compare required and reported findings both ways per variant. Count
missing and extra cases separately, including joint changes.

Try adjacent inputs. Check types, exceptions, ties and shared mutable
elements. Find the smallest harmful combination and edits masking it.
Separate observations, predictions and gaps.
