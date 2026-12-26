# Establish a regression

Start with the supported input domain and the promised observation. Compare
the original with one change at a time on identical data, then check their
interaction in the full diff. Record the first observable divergence and
why the new outcome violates the contract. A different intermediate value
may disappear before the caller can observe it.

Trace value types, aliasing, mutation and side effects to their consumers.
A fresh container can still share elements. Check whether any observer sees
a write to the container or to an element. Consider order, ties, exceptions,
missing values and boundary inputs only where the contract permits them.

Try to disprove a suspected defect with the strongest counterexample.
Check adjacent inputs that should behave differently. When equivalence
holds throughout the supported domain, discard the suspicion. If evidence
is incomplete, name the uncertainty separately. Check each remaining change
even if one defect already explains a failing example.
