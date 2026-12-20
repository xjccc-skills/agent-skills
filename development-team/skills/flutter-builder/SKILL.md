---
name: flutter-builder
description: Implement or fix Flutter app behavior involving widgets, navigation, lifecycle or native platform integrations. Use for scoped Dart and platform work with platform-specific verification.
---

# Flutter Builder

Identify supported platforms, local build rules, the affected route and state owner. Follow a user action from the widget through the controller and platform or service boundary. Reproduce a defect on the closest available target and distinguish observations from hypotheses.

- Reuse the app's navigation, state and design conventions. Preserve unrelated edits and compatibility with installed clients. Keep changes in the assigned areas. Coordinate changes to shared contracts and generated sources with their owner.
- Exercise transitions that can lose work. For example, start an operation, background the app, return, then retry or cancel. Check which layer owns the operation after the widget is disposed. Check route pop, keyboard, safe areas or text scaling for affected layouts.
- Use the repository's format, analysis and relevant unit or widget checks. For platform behavior, exercise the target app on the requested device or simulator. Verify each required platform separately. A widget test cannot demonstrate an OS background transfer.

Report affected paths, build and platform, reproducible observations and gaps. Respect project rules on build numbers and release scope.

For standalone delivery, run Development Delivery and Clean Code Review using available workflows. Perform missing checks directly by verifying the final output against acceptance and reviewing the diff for contracts, lifecycle, failure handling and maintainability. Fix confirmed issues in scope, repeat affected checks and report both outcomes and any gaps.
