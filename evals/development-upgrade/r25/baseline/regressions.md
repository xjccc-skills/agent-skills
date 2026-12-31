# Establish a regression

Hold input, initial state and dependencies fixed. Where rejection is
specified, check that rejected input leaves protected state intact.

1. Trace the original in order, including early exits and side effects.
2. Reset and apply only the suspected edit. Recompute key intermediate
   values and the result independently from the inputs each path uses.
3. Check both consumer outcomes against the contract. An unchanged
   failure predates the edit. A difference may be a fix.

Try a neighboring counterexample. Check types, exceptions, ties and
aliases where relevant. New containers may share mutable elements.
Discard differences invisible to observers.

Trace the full diff too. One edit may hide or enable another. Report the
smallest combination causing joint harm. Separate observations, traced
predictions and gaps. Never infer an unknown baseline from the spec.
