---
name: development-delivery
description: Use for implementations, fixes, refactors, readiness reviews, releases, and live incidents. Define observable acceptance, choose evidence for the task, and require Development Delivery plus Clean Code Review before completing changes.
---

# Development Delivery

## Define done

Establish **goal, context, deliverable, boundaries that must not change, and verification method** from the request and project evidence. Make acceptance observable; retain the project's architecture, permission, and compatibility requirements. Ask only about gaps affecting correctness, scope, or authorization, while continuing independent work. Incorporate feedback without discarding work that still satisfies it.

Reproduce defects before fixing them. When reproduction or root cause is uncertain, separate observations from hypotheses and name the missing evidence; do not implement guesses as requirements.

## Choose the current route

Use only evidence that resolves the current uncertainty.

| Outcome | Minimum evidence | Stop when |
| --- | --- | --- |
| **Local change** | Make the smallest working change. Rerun its entry point with representative inputs and relevant failure or boundary cases; check outputs and side effects that must remain unchanged. | Acceptance passes and the local result is available. Do not invent CI, PR, or release requirements. |
| **Readiness review** | Inspect the exact candidate, target, diff, risk-relevant tests, and review/policy gates. Distinguish failed, skipped, pending, and inaccessible checks; reassess evidence when the candidate changes. | Give a supported ready/not-ready verdict and blockers. A readiness request does not authorize merging or deploying. |
| **Release or release verification** | Check artifact, version, target, and compatibility. After an authorized publish, verify the real distribution/serving path with a clean consumer or equivalent. Establish rollback/containment before risky writes. | The target serves the intended artifact, or identify missing evidence. Build, tag, merge, or upload alone cannot prove availability. |
| **Live incident** | Trace one affected case through the necessary input, processing, storage, serving, and rendering stages. Align times, safe request IDs, and data versions to distinguish explanations. Separate current recovery from the original incident. | Confirm the failing boundary, or the last verified boundary and missing observation. If authorized to fix, verify failure-to-recovery; one healthy request or relabeling does not prove repair. |

Switch routes when the task changes phase. Pre-publish readiness checks the artifact and gates without publishing or requiring registry availability. Local-fix authorization does not include publishing; a status check does not authorize external changes.

## Add checks for actual risks

- **Writes, retries, concurrency, permissions:** verify durable state, original receipts where applicable, duplicate/late requests, and isolation. Never retry an uncertain write as a new operation.
- **Production, external compatibility, irreversible changes:** verify target identity, a representative consumer, and recovery constraints. Use synthetic data for destructive paths; distinguish fixtures, previews, production, and real devices.
- **Visible output:** for web UI changes, inspect actual desktop/mobile screenshots and affected states; for video changes, watch the final render for motion and audio/video synchronization. Choose sizes, devices, and scenarios from project requirements.
- **Missing evidence:** use the smallest safe substitute answering the same question and state its limits. Do not weaken validation, widen timeouts, or hide skipped checks to obtain a pass.

## Required delivery gate

For every implementation, fix, or refactor, review the final candidate:

1. **Development Delivery:** check the deliverable, boundaries, and acceptance; run applicable project checks and inspect the actual output.
2. **Clean Code Review:** check the final diff's correctness, contracts, error handling, maintainability, and unintended scope. Use the `clean-code` skill when available; otherwise review directly and state that method. Distinguish defects from style preferences.

Fix confirmed findings within authorization, then rerun affected checks and relevant reviews on the final candidate. Mark complete only when both reviews and required verification pass; report blockers and missing evidence honestly.

## Hand off

Report the result, candidate/target, review outcomes for changes, fixes, evidence, and material gaps with next steps. Keep merge, deployment, availability, and end-user verification distinct. Use the optional [record](references/delivery-record.md) only when a handoff or incident record helps.

Read [instruction maintenance and runtime guidance](references/conditional-guidance.md) when maintaining instructions or when reasoning/Persistent controls are available. Load the [Chinese workflow](references/workflow.zh-CN.md) or [Chinese record](references/delivery-record.zh-CN.md) on request.
