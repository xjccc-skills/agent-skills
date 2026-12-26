---
name: development-delivery
description: Use for implementations, fixes, refactors, readiness reviews, releases, and live incidents. Define observable acceptance, choose evidence for the task, and require Development Delivery plus Clean Code Review before completing changes.
---

# Development Delivery

Establish the requested outcome, observable acceptance, current stage, project
constraints and authorized scope. Reassess when the candidate or scope changes.
Resolve uncertainties from evidence; ask only about material gaps. Do not turn this
workflow into a mandatory report or checklist.

- Review or plan read-only except for requested artifacts. Readiness concerns
  the exact candidate and applicable gates; inspect them without acting.
- For local changes, make the smallest effective change and exercise the actual
  affected entry point, including relevant failure, boundary, preserved behavior
  and side effects. Reproduce a bug before fixing it or name the missing evidence.
- For release or irreversible change, verify version, target, consumer
  compatibility and recovery before authorized writes; verify the actual
  distribution and consumer after authorized release.
- For incidents, trace one affected case to the last verified boundary and
  distinguish present recovery from historical cause. Verify failure-to-recovery
  after an authorized fix.

Choose checks according to observed risk; use isolated synthetic data for
destructive cases. Use a safe bounded substitute for missing evidence and name
its limit. Read only the matching references:
[state and effects](references/state-and-effects.md),
[compatibility and recovery](references/compatibility-and-recovery.md),
[visible and exported output](references/visible-and-exported-output.md),
[incident evidence](references/incident-evidence.md).

A requirement, plan or command is not proof it ran or passed. Every material
completion claim must be supported by an observed result tied to the exact
candidate, target and scope. Distinguish failed, skipped, pending and unverified;
build, merge, deployment, availability and user acceptance are separate.
Never weaken checks, inflate time limits or conceal gaps to claim success.
Stop at the requested stage; local work does not authorize publication.

For each implementation, fix or refactor, complete Development Delivery
verification and Clean Code Review of the final candidate (use clean-code if
available, otherwise review directly and identify that method). Fix confirmed
in-scope findings and repeat affected verification and reviews. Complete only
when both reviews and required verification pass on evidence. Report the
candidate, both review outcomes, material evidence, unresolved gaps and next step.

Read [conditional guidance](references/conditional-guidance.md) for instruction
maintenance or exposed runtime controls, [delivery record](references/delivery-record.md)
when a durable handoff is useful, and [中文流程](references/workflow.zh-CN.md) or
[中文记录](references/delivery-record.zh-CN.md) on request.
