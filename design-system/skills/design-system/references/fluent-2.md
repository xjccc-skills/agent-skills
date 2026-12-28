# Microsoft Fluent 2

## First pass

Leave a flexible column for long text beside compact commands. Use native
activation once per action. Move focus to a reachable neighbor if its row
disappears. Preserve the user's place when reversing a change.

## Screen decisions

Keep tools compact. Put frequent commands near their items and let titles
use the remaining space. Use one native activation path for keys and clicks.
When a focused row disappears, move focus to a nearby visible control.
Restore by ID and position without resetting the current view. Keep
commands reachable at narrow widths.

## Platform guidance

- [Layout](https://fluent2.microsoft.design/layout) uses a four-unit spacing
  base with intermediate steps for details such as icon alignment. Map
  the scale to platform units. Space commands within a group more tightly
  than adjacent groups. Keep the hit area when adjusting an icon.
- Reuse [alias tokens](https://fluent2.microsoft.design/design-tokens)
  to express the purpose of a color or shadow across themes.
- The [Fluent React toolbar](https://fluent2.microsoft.design/components/web/react/core/toolbar/usage)
  keeps frequently used actions on one line and moves other commands to
  labeled overflow items. Check the native component's own overflow
  behavior before adopting this pattern elsewhere.

## Project example and checks

When a toolbar overflows, keep frequent actions visible and move secondary
ones into the existing menu. Keep the same handler and enabled state in both
presentations. Distinguish selection from hover, press and keyboard focus.

Resize through the first overflow point using long localized labels. Check
that each command is reachable exactly once in the toolbar or its menu.
Open the menu by keyboard, dismiss it with Escape and verify focus returns
to the trigger. Check selection and focus together in high contrast.
