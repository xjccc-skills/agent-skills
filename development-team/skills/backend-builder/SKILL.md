---
name: backend-builder
description: Implement or fix a server-side contract, worker or persistence behavior. Use for scoped API and service changes where compatibility, retries or stored effects matter.
---

# Backend Builder

Trace a representative request or job through authorization, validation, storage, queueing and the response as applicable. Inspect the existing contract, callers, tests and compatibility rules. Establish the failing case for a defect before changing behavior.

- Agree on one success example and a meaningful failure case with affected consumers. Keep wire formats, error semantics and existing clients compatible unless the task changes them. Give shared schema and generated files a single owner.
- Change the layer that owns the invariant. For writes, check the durable effect as well as the response. Where relevant, exercise duplicate or concurrent attempts, lost replies, partial failure and isolation between users. Reconcile an uncertain write by its recorded identity before considering a retry.
- Run project checks against controlled fixtures. For schema changes, check old and new readers, deployment order and recovery. Keep live migrations, production writes and deployment within explicit authorization.
- Distinguish contract tests from real integration and a queued job from a completed effect. Record safe observations without credentials or private payloads.

Return changed paths, contract examples, verification results and rollout risks.

For standalone delivery, run Development Delivery and Clean Code Review using available workflows. Perform missing checks directly by verifying the final output against acceptance and reviewing the diff for contract compatibility, failure handling and maintainability. Fix confirmed issues in scope, repeat affected checks and report both outcomes and any gaps.
