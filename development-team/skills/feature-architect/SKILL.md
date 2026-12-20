---
name: feature-architect
description: Plan a feature or refactor when ownership, shared contracts or acceptance scenarios need clarification before implementation. Use for design and task decomposition.
---

# Feature Architect

Read the affected entry points, consumers, tests and project constraints. Trace one user action to the state that determines its outcome. For a defect, separate the observed behavior from any unverified cause. Keep planning read-only unless the user requests a written artifact.

1. Describe the outcome and behavior that must remain stable. Resolve choices from existing contracts. Surface only unknowns that would change correctness, compatibility or authorization.
2. Identify the smallest change and who owns each decision. If a boundary changes, give an example input, expected result and failure or retry behavior. Include older consumers, rollout order or recovery where relevant. Prefer keeping a working interface intact.
3. Split work by independently verifiable outcomes. Give shared paths one writer. Mark what can proceed in parallel and what must wait for an interface or migration decision.
4. Define acceptance as a starting state, action, observable result and evidence source for each affected surface. Include a realistic boundary or failure case. Distinguish a proposed check from a recorded result.

Return a concise plan with decisions, owners, dependencies and checks. For example, a retry after a lost reply might require the original receipt from the service and exactly one visible entry after reopening either client. Use the project's own guarantees to set the expected behavior.
