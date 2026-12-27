---
name: design-system
description: Plan new screens, redesigns or shared UI changes. Reuse components and design tokens, update DESIGN.md and verify responsive behavior on web, mobile or desktop.
---

# Design System

Keep audits read-only. Start with the nearest project rules, design record,
theme, comparable screen and approved mockup. Reuse a settled pattern for
small fixes and check just the affected states. Flag conflicts that change
the requested outcome.

## Screen decisions

Make the user's next action clear. Reuse the product's controls, semantic
colors and spacing. Give long content room before hiding a label or action.
Keep control identity and state stable across layouts. Walk through a change,
its visible result and recovery using both keyboard and pointer where supported.
Track what remains selected and where focus lands. Check the requested output
is complete and preserves the supplied data, names and interaction contract.

## Choose only what is unresolved

Use one primary design language per surface. Start with the relevant guide's
first section. Read further only for unresolved choices. Examples illustrate
patterns and add no requirements to the task.

- [Apple HIG](references/apple-hig.md) for hierarchy and materials.
- [Material 3](references/material-3.md) for adaptive panes.
- [Fluent 2](references/fluent-2.md) for desktop commands and focus.
- [Carbon](references/carbon.md) for dense data and filtering.

Consult [design tokens](references/design-tokens.md) for shared roles,
[typography](references/typography.md) for text scale, [color](references/color.md)
for state contrast, [responsive layout](references/responsive-layout.md) for
breakpoints or [accessibility](references/accessibility.md) for input and access.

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
