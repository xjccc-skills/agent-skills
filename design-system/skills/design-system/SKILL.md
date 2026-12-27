---
name: design-system
description: Plan new screens, redesigns and shared UI changes before implementation. Choose a design language, map project components and semantic tokens, maintain DESIGN.md, and turn a mockup into responsive acceptance checks for web, mobile or desktop.
---

# Design System

Start with the user's main action, the affected screens and the intended
deliverable. Keep an audit or proposal read-only unless a file was requested.
For a small fix with an established pattern, reuse it and verify the affected
state. Skip unrelated guidance and avoid changing global styles.

## Resolve the design

1. Read the nearest project rules, existing design record, theme definitions,
   shared components and a comparable screen. Check the approved reference
   and current render if available. Distinguish requirements, observed
   behavior and proposals. Resolve conflicts in favor of the user's goal
   within project constraints. Flag consequential conflicts before rollout.
2. Name the first thing people should notice, the action they can take and
   the secondary information that can move. Keep the product's language.
   For an open choice, pick one primary system per surface and explain why.
   Borrow a specific layout pattern only where it solves an identified need.
3. Read only the applicable guides below. Translate the choice into concrete
   component names, theme keys, layout changes and failure states. For a new
   direction or major redesign, use an approved mockup when available.
   If concept exploration is requested, use the host's image tool or an
   in-scope prototype. Preserve exact text and data in the implementation.
   Reuse the selected direction on follow-up edits. Keep concept images
   separate from implementation evidence.

| Decision to make | Consult as needed |
| --- | --- |
| Apple hierarchy, materials and platform controls | [Apple HIG](references/apple-hig.md) |
| Adaptive panes, lists and supporting content | [Material 3](references/material-3.md) |
| Desktop commands, input and overflow | [Fluent 2](references/fluent-2.md) |
| Comparison, density and batch actions | [Carbon](references/carbon.md) |
| Shared roles, mappings, aliases or theme migration | [Design tokens](references/design-tokens.md) |
| Reading order, scale and multilingual text | [Typography](references/typography.md) |
| Theme pairs, translucency and state contrast | [Color](references/color.md) |
| Grid, usable width and pane transitions | [Responsive layout](references/responsive-layout.md) |
| Input, focus, motion and assistive access | [Accessibility](references/accessibility.md) |

## Carry decisions into the change

For a project design record, adapt the [DESIGN.md template](assets/DESIGN.md)
to the owning product. Update an existing equivalent in place. Preserve
unrelated sections and approved exceptions. Record durable decisions only
when documentation is in scope. Keep proposals labeled and implementation
values in their existing source of truth. For a one-off change, give the
decision directly to the builder.

Agree on a concrete example before implementation. Specify the initial data,
action, visible result and affected targets. Share the same decision with
the web or client builder and the read-only reviewer. Name one writer for
each shared theme, component and record. Standalone, follow the same steps
within the requested scope.

For implementation, render the actual entry with representative data.
Capture screenshots of the affected states with safe fixtures. Compare
against the agreed reference at matching viewport, scale, theme,
locale and state. Inspect narrow, intermediate and wide layouts where
applicable, including both sides of a changed breakpoint. Exercise the
interaction and recovery on the affected targets. Use the relevant product
checks. For a confirmed defect, have the authorized owner repair it and
repeat the check on the changed build.

Report the decision, reused components, evidence per target and remaining
gaps. Distinguish proposed checks, mockups, browser renders, simulators and
device runs. For implementation run Development Delivery and Clean Code
Review or disclose equivalent checks if unavailable.
