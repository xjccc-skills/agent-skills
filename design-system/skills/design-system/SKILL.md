---
name: design-system
description: Plan new screens, redesigns or shared UI changes. Reuse components and design tokens, update DESIGN.md and verify responsive behavior on web, mobile or desktop.
---

# Design System

Keep audits read-only. Start with the nearest project rules, design record,
theme, comparable screen and approved mockup. Reuse a settled pattern for
small fixes and check just the affected states. Flag conflicts that change
the requested outcome.

## First pass

Preserve the requested first view, labels, data and actions. Reuse existing
components. Keep controls and key text clear of decoration at both widths.
Check one keyboard path and its result.

## Screen decisions

Lead with the content people act on. Reuse controls, spacing and semantic
colors. Pair color with a readable state. Let long labels wrap before they
crowd actions. Keep identity and state stable across layouts. Check each
size on first open and after resizing. Follow one change through feedback
and recovery by keyboard and pointer. Preserve supplied data, names and
the interaction contract.

## Choose only what is unresolved

Stop after the first pass when the project already settles the decision.
For an open question, read the first pass of one relevant guide below.
Choose by the interaction at risk. For example, start with Carbon when
filters change the figures, even on a phone. A settled static layout can
skip the guides. Expand details only if the question remains open.

For a change to state or recovery, use the state check below. For a new
view, redesign or layout change, use the first-view check. Reuse earlier
observations in the same session. The task takes precedence.

- [Apple HIG](references/apple-hig.md) for image browsing and persistent controls.
- [Material 3](references/material-3.md) for switching between lists and details.
- [Fluent 2](references/fluent-2.md) for compact tools and keyboard focus.
- [Carbon](references/carbon.md) for tables, comparison and filtering.
- [Responsive layout](references/responsive-layout.md) for forms and editing
  across breakpoints.

Consult [design tokens](references/design-tokens.md) for shared roles,
[typography](references/typography.md) for text scale, [color](references/color.md)
for state contrast or [accessibility](references/accessibility.md) for input and access.

## Check a state change

Trace one action through success, failure and recovery. Verify the active
record, draft, totals, focus and available actions agree after a change.

## Check the first view

At both widths, compare the main action and reading order. Check that
labels, counts and empty states agree. Look for clipped units and content
under fixed controls.

## Deliver and check

For concept exploration use the host's image tool or an in-scope prototype.
Carry the approved direction into implementation. For a requested project
record adapt the [DESIGN.md template](assets/DESIGN.md) or update its existing
equivalent. Keep proposals separate from accepted decisions.

Share component names, theme keys and one concrete acceptance example with
the builder and reviewer. Assign one writer per shared change. For implementation
render the actual entry. Compare safe screenshots to the reference at matching
scale, theme and locale. Exercise both sides of affected breakpoints and repeat
failed checks after repair. Run Development Delivery and Clean Code Review or
equivalent checks. Report evidence and remaining gaps per target when the
requested format permits. A mockup cannot establish working behavior.
