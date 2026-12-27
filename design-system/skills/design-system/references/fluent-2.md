# Microsoft Fluent 2

## Screen decisions

Use a single activation path for native keyboard and pointer input. A native
button already activates on its supported keys. Avoid toggling twice. When
a focused item disappears, move focus to a useful visible control. Make
recovery restore the affected record by ID and position without resetting
the current view. Keep commands reachable at narrow widths.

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
