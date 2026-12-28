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

Keep the requested first view, data and actions, even when a familiar pattern
suggests a different default. Give the next action and its result space before
adding decoration. Use existing components. Test the tightest layout with real
content and one full keyboard path.

## Screen decisions

Lead with the content people act on. Reuse controls, spacing and semantic
colors. Pair color with a readable state. Let long labels wrap before they
crowd actions. Keep identity and state stable across layouts. Check each
size on first open and after resizing. Follow one change through feedback
and recovery by keyboard and pointer. Preserve supplied data, names and
the interaction contract.

## Choose only what is unresolved

Use the first pass alone for a settled pattern. For an unresolved decision,
read the first pass of the closest guide below. Use its detailed section
only if the decision still needs work. Add another guide only for an
independent unresolved issue. Skip unrelated guides and examples. A guide
never changes the requested sequence or adds product requirements.

- [Apple HIG](references/apple-hig.md) for image browsing and persistent controls.
- [Material 3](references/material-3.md) for switching between lists and details.
- [Fluent 2](references/fluent-2.md) for compact tools and keyboard focus.
- [Carbon](references/carbon.md) for tables, comparison and filtering.
- [Responsive layout](references/responsive-layout.md) for forms and editing
  across breakpoints.

Consult [design tokens](references/design-tokens.md) for shared roles,
[typography](references/typography.md) for text scale, [color](references/color.md)
for state contrast or [accessibility](references/accessibility.md) for input and access.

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
