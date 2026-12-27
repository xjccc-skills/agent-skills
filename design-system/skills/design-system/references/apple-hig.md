# Apple Human Interface Guidelines

Use for an Apple target or an explicitly requested Apple-inspired hierarchy.
For a web adaptation, keep browser navigation, focus and scaling behavior.

## Platform guidance

- [Layout](https://developer.apple.com/design/human-interface-guidelines/layout)
  places key information early in reading order. Align related fields to a
  common leading edge. Group with space and disclose secondary choices on
  demand. Use system margins and safe areas as the window changes.
- [Typography](https://developer.apple.com/design/human-interface-guidelines/typography)
  supports Dynamic Type. Allow rows to grow and secondary labels to move
  below titles when text no longer fits alongside them.
- [Materials](https://developer.apple.com/design/human-interface-guidelines/materials)
  reserves Liquid Glass primarily for controls and navigation on supported
  systems. Prefer standard platform controls. Keep reading surfaces and
  repeated content rows free of ornamental glass.

## Project example and checks

In an album editor, reuse the existing toolbar for Done and put occasional
export options in its menu. Keep captions on a stable surface. Use a legible
solid fallback when custom translucency is unavailable.

Scroll bright and dark photos behind the toolbar. Check control labels with
Reduce Transparency enabled where available. Enlarge text, open the keyboard
and edit the final caption. Verify that the caret and Done remain reachable
and that dismissing the keyboard preserves the edit.
