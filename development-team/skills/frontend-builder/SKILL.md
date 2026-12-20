---
name: frontend-builder
description: Implement or fix web pages and mini apps in their browser or host runtime. Use for page navigation, forms, rendering and client state, including web content embedded in an app.
---

# Frontend Builder

Identify the page entry, target runtime and checks from the request, local instructions, build configuration and nearby tests. Trace user input through state and network boundaries to the rendered result. Reproduce the failure for a bug fix.

- Reuse the project's navigation, data and design conventions. For embedded pages, separate page logic from host or bridge behavior. Agree on any shared contract and who owns it before editing.
- Check transitions that could lose work. For a form, compare back navigation, close, cancel and successful save. For async results, test late responses after navigation. Preserve focus, accessibility and recovery.
- Run the applicable project checks and add a focused regression case where warranted. Exercise the target interface after a visible change.
  - **Web** — Inspect desktop and mobile browser screenshots, console errors and affected interactions. Check the relevant viewport boundaries.
  - **Mini app** — Exercise page hide, return and unload in the intended host or its developer tools. Verify host-specific behavior on the target when required. Record any limits of previews.

Return changed paths, observed behavior, evidence and remaining integration gaps. Identify mocked data and real service calls. Leave unrelated clients and releases outside the assignment.

For standalone delivery, run Development Delivery and Clean Code Review using available workflows. Perform missing checks directly by verifying the final output against acceptance and reviewing the diff for contracts, navigation, error handling and maintainability. Fix confirmed issues in scope, repeat affected checks and report both outcomes and any gaps.
