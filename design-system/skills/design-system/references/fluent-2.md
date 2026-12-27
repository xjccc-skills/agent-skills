# Microsoft Fluent 2

Use for Fluent interfaces and command-heavy desktop workflows. Keep the
host's established controls, input conventions and shortcut behavior.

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

For a task window, keep Add visible. Move infrequent commands such as Export
to the existing overflow menu as space contracts. Keep the same command
handler and enabled state in both presentations. Distinguish persistent
selection from transient hover, press and keyboard focus.

Resize through the first overflow point using long localized labels. Check
that each command is reachable exactly once in the toolbar or its menu.
Open the menu by keyboard, dismiss it with Escape and verify focus returns
to the trigger. Check selection and focus together in high contrast.
