---
name: development-delivery
description: Run the requested software development, verification, or release phase. Use for implementing fixes, verifying changes, assessing merge readiness, or confirming release evidence. Works across repositories, languages, and toolchains. Inspection alone does not authorize changes.
---

# Development, Verification, and Release

Start at the phase the user requested. Follow current project conventions and the user's authority, not a presumed language, platform, branch name, CI budget, or delivery tool. Use a local patch, hosted review, automated pipeline, or manual handoff as appropriate.

## Develop

1. Identify the workspace, baseline, scope, and observable acceptance criteria. Check for existing work and continue the requested review rather than opening a duplicate. Preserve unrelated changes. Without a hosted repository, deliver a patch and evidence instead of inventing a pull request.
2. Reproduce the defect through the user's entry point when possible. Record the version, time, and safe request identifier; distinguish observations from hypotheses. For timeouts, separate gateway, application reads, synchronization, processing, and writes. Do not treat a transient recovery or a longer timeout as a root-cause fix.
3. Make the smallest change that meets the criteria. Where several clients share a workflow, align business rules, permissions, and states while allowing device-specific layouts. Compare actual rendered output with approved designs; a mockup is not implementation evidence.
4. For uncertain writes, check the original receipt. Reuse the original request identifier for a safe retry when supported. Do not overwrite existing choices or present retained data as current after a failed read.

## Verify

1. Select checks for the changed surface: contracts, permissions, recovery and transactions for services; actual entry points and accessibility for interfaces; inputs, outputs, and compatibility for libraries or CLIs. Verify platform-specific behavior in the relevant target environment. Do not invent unsupported tools or checks.
2. Cover relevant failure modes: empty or partial data, retries, back navigation, duplicate submissions, late responses, and persisted state. Keep assertions meaningful. Do not hide a failing check with a wider timeout or report simulated behavior as production evidence.
3. Record the final commit, version, or artifact identifier, the environment, and the checks that passed, failed, were skipped, or were not run. Report residual risks and readiness separately. When there is no CI, document reproducible manual checks rather than calling them CI.

## Release

1. Where applicable, follow local verification, draft review, final-head CI and review, merge, and target-environment verification in that order. If the project lacks a stage, use its actual handoff and approval process. Check what a push or status change triggers before acting.
2. Verify the target, final revision, build identity, compatibility, migrations and rollback as applicable. Mark ready, merge, deploy, change production, or spend only within the user's authority. Approval to merge if checks pass does not waive open findings or unverified acceptance criteria; an absence of comments is not approval.
3. Verify the actual delivery surface after release. Report local checks, CI, merge, deployment or distribution, installability, and real-environment validation as distinct states. Claim only what the evidence supports.

Use the [delivery record template](references/delivery-record.md) when a handoff, release, or incident needs a record. Load the [Simplified Chinese workflow](references/workflow.zh-CN.md) or [Chinese record template](references/delivery-record.zh-CN.md) on request; they are references for this same skill, not separate skills.
