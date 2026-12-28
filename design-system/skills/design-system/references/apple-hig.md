# Apple Human Interface Guidelines

## First pass

Keep the subject and its caption together. Separate navigation from selection.
Reserve actual space for persistent controls, including safe insets. Scroll
the last item clear of them and check its entire touch target.

## Screen decisions

Let imagery lead. Group captions and controls on a stable reading surface.
Reserve emphasis for the current choice and primary action. Keep persistent
controls clear of content by reserving their actual height plus any safe
inset. Check the last item with long labels and enlarged text.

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
