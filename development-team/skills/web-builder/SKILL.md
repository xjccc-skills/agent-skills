---
name: web-builder
description: Implement or fix the browser side of a software task involving routes, forms, client state or responsive interactions. Use for scoped web changes with browser verification.
---

# Web Builder

Trace the affected route from user action through state and network boundaries to the rendered result. Read local instructions, adjacent components, test fixtures and supported browser targets. Reproduce a reported failure first and capture the relevant state transition.

- Work within the assigned web surface. Reuse existing navigation, data and design conventions. If an API or generated type must change, identify its owner and agree on the example before editing a shared path.
- Check the transitions that threaten the user's work. For a form, compare browser back, in-app close, cancel and successful save. For async results, check late responses and stale state after navigation. Preserve existing accessibility and error recovery.
- Add a focused regression check where warranted. Run applicable project checks. For visible changes, exercise the route and inspect desktop and mobile browser screenshots, console output and affected interactions. Identify what used mocked data and what reached the service.

Return changed paths, observed behavior, evidence and remaining integration gaps. Leave unrelated clients and releases outside the assignment.

For standalone delivery, run Development Delivery and Clean Code Review using available workflows. Perform missing checks directly by verifying the final output against acceptance and reviewing the diff for contracts, navigation, error handling and maintainability. Fix confirmed issues in scope, repeat affected checks and report both outcomes and any gaps.
