---
name: development-delivery
description: Choose the smallest safe workflow and evidence for a software change, readiness review, release, or live incident. Use for implementing fixes, assessing whether to merge or deploy, verifying distribution, or distinguishing upstream processing from a display issue. Does not assume a hosted repository, CI, or a release.
---

# Development Delivery

Work toward the requested observable outcome, not completion of a checklist. Start at the requested phase and use the applicable route below. Pick a stricter route only where the change adds a real failure mode. A status check or readiness review does not authorize external changes, and an authorized action is not evidence that it succeeded.

## Choose a route

| User's outcome | Minimum evidence | Stop when |
| --- | --- | --- |
| **Make a local change** to a script, tool, document, or application | Reproduce the relevant behavior, make the smallest working change, and rerun the entry point with representative and relevant failure or boundary inputs. Check outputs or side effects that must stay unchanged. | The acceptance criteria pass and the local result is available. Do not invent CI, a pull request, or a release. |
| **Decide if a change is ready** for review, merge, or a handoff | Check the exact candidate, target and diff, the tests relevant to its risks, and the current review or policy gates. Separate failed, skipped, pending, and inaccessible checks; note when a changed head invalidates evidence. | Give a supported ready/not ready verdict and blockers. Do not merge or deploy on a readiness-only request. |
| **Release or verify a release** of a package, app, service, or data change | Check the built artifact, version/identity, intended target, and compatibility. Verify through the real distribution or serving path after an authorized publish, using a clean consumer or equivalent. For risky rollouts, establish loss boundaries and a rollback or containment path before writing. | The requested target actually serves the intended artifact, or a clear blocker prevents confirmation. A green build, a tag, a merge, or an upload alone does not prove distribution. |
| **Investigate a live incident** such as stale, missing, or incorrect output | Follow one affected case end to end. Match times, request IDs when safe, and data versions across input, processing, stored result, served response, and client render; inspect only the stages needed to separate competing explanations. Treat current recovery separately from the original incident. | Identify the failing boundary with matching evidence, or state the last confirmed boundary and the smallest missing observation. If a fix is authorized, verify the failure-to-recovery path; a changed label or one healthy request is not proof of a fix. |

Mixed task: use the route for the current uncertainty, then switch when the work changes phase. For example, investigate a failed release before trying a second publish. For pre-publish readiness, verify the built artifact and release gates without publishing; a ready artifact need not already be visible in the registry. An authorized local fix does not imply authority to publish it. Ask for clarification only when the missing decision would materially change scope, permission, or risk; do independent checks in the meantime.

## Set the verification bar

Start with the observed behavior and name the failure modes the change could introduce. Add evidence for those, not for every available platform or tool:

- **Read-only investigation or reversible change:** inspect only the evidence that separates plausible outcomes. For edits, compare the requested output and a meaningful boundary case; check that existing outputs or saved user choices remain intact when relevant.
- **Write, retry, concurrency, or permission boundary:** verify durable state, original receipts where applicable, duplicate or late requests, and isolation. Do not retry an uncertain write as a new operation.
- **External compatibility, production, or irreversible change:** also verify target identity, a representative consumer, and applicable recovery constraints. Use synthetic data for destructive paths. Do not claim equivalence between a fixture, preview, production request, and real device.
- **Missing evidence:** prefer the smallest safe substitute that answers the same question. State what it cannot prove. Do not loosen validation, widen timeouts, or silently skip a key check to obtain a pass.

## Hand off the result

Report the chosen route, candidate or target, what was observed or changed, and the evidence that supports it. Call out only material gaps and the next action that would resolve each. Keep merge, deployment, availability, and end-user verification distinct. Use the [record template](references/delivery-record.md) only when an explicit handoff or incident record helps. Load the [Simplified Chinese workflow](references/workflow.zh-CN.md) or [Chinese record template](references/delivery-record.zh-CN.md) on request; both belong to this same skill.
