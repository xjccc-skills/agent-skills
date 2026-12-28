# Recover from a failed check

Follow the diagnostic. Keep working parts intact.

- On rejection check signature, language and allowed operations. Parse
  or compile before evaluating behavior.
- If the diagnosis is disputed, retrace the original in execution order.
  Check intermediate values independently of the repair.
- For wrong behavior find the first divergence and vary one condition.
  Verify the repaired path and callers. Keep held-out cases out of feedback.

Compare typed results by stable check ID on the same inputs and dependencies.
Any regression blocks acceptance even if totals rise. Preserve verified gains
separately. If failure persists, change the hypothesis, isolate a dependency
or seek independent review. Stop when no distinct plan or budget remains.
Record unresolved work.

For bounded ASCII Python expressions, optionally pipe one line to
[constraint_check.py](../scripts/constraint_check.py). Set `--characters`
and `--nodes` from the contract. It checks syntax and size without running
the expression. Verify allowed operations and behavior separately.
