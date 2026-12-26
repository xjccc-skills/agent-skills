# Specialized guidance

Load only what the task needs. Keep authorization and final reviews with
the coordinator. Give each worker the relevant contract, scope and checks.

- Match [constrained outputs](output-contract.md) to the requested
  format. For a [focused edit](focused-repair.md), return only a
  function body when explicitly requested. See [source repair](source-repair.md)
  for rejected or stalled patches.
- For [multi-file changes](multi-file-repair.md), keep coupled
  edits together. Shrink [independent batches](batch-retry.md)
  after incomplete results. For automated verification see
  [candidate checks](candidate-guard.md) and [receipt checks](evidence-gate.md).
- Use a [delivery record](delivery-record.md) for handoffs,
  and [中文流程](workflow.zh-CN.md) or
  [中文记录](delivery-record.zh-CN.md) on request.
