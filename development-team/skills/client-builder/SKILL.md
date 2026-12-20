---
name: client-builder
description: Implement or fix native and cross-platform mobile or desktop apps. Use for app navigation, state, lifecycle, platform APIs and the host side of embedded views.
---

# Client Builder

Determine the affected build targets, framework and checks from the request, local instructions, app entry points and build configuration. Trace the action from the screen to the state owner and any platform or service boundary. Reproduce defects on the closest available target and distinguish observations from hypotheses.

- Reuse the project's conventions. Keep shared behavior and platform-specific adapters in their owning modules. Coordinate shared contracts and generated sources with one writer. Preserve unrelated edits and compatibility with installed versions.
- Exercise transitions that can lose work. On mobile, check backgrounding, resume, cancellation, back navigation and keyboard visibility as relevant. On desktop, consider window close, reopen, resize and keyboard focus. For embedded content, isolate host lifecycle and bridge behavior from page logic.
- Run the project's applicable formatting, analysis, build and regression checks. Use the stack's own tools. For example, a Flutter change may warrant widget tests and an app run to check what happens after a widget is disposed.
- Verify OS-dependent behavior on each required platform using the actual build and a suitable device, simulator or desktop. A component test alone cannot establish that a transfer continues in the background.

Report affected paths, build, platform, evidence and gaps. Respect project rules on build numbers and release scope.

For standalone delivery, run Development Delivery and Clean Code Review using available workflows. Perform missing checks directly by verifying the final output against acceptance and reviewing the diff for contracts, lifecycle, failure handling and maintainability. Fix confirmed issues in scope, repeat affected checks and report both outcomes and any gaps.
