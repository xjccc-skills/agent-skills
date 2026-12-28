# Adapt to the space the content has

## First pass

When editing, keep draft, saved value and validation distinct across resizes.
A rejected change must leave the draft editable. Check the displayed value
and focus after saving or undoing. For other layouts keep related content
and controls reachable as a unit.

## Screen decisions

Group each label, input and error. Keep the correction and save action in
reach with the keyboard open. Track draft, validation and saved values by
record ID across layout changes. Keep invalid input editable. Cancel a
draft without changing the saved value. After undo, verify the editor and
summary agree.

## Check available space

Start from the host's available content area after insets, navigation,
keyboard and persistent tools. Inspect the existing grid, column minima,
gaps and outer gutters. Test actual window sizes, including split view.
Use a project breakpoint if it meets the content constraint.

For a two-pane editor, suppose the list needs 240 units, the editor 360
and their gap 16. The panes need 616 usable units before outer gutters.
Check 615, 616 and 617 in the target's own units, then repeat with long
labels and scaling. Derive the project's values from content and controls.
Avoid double-counting insets already removed by the host.

In a web app with its own text-size control, change the root font size at
the first two-pane width. [Media query units](https://www.w3.org/TR/mediaqueries-4/#units)
use initial values. An author change to the root font can enlarge both
panes while the same `rem` media query still matches. Confirm each pane's
usable width and the editor's wrapping. Keep layout and navigation on
the same compact or expanded state when the content outgrows that width.

- Keep the primary task reachable. Collapse the supporting pane, wrap
  actions or move secondary commands to an accessible menu before cutting
  text or shrinking hit areas.
- Preserve the selected record, unsaved input, focus and return path across
  layout changes. Verify the reverse transition with a keyboard open or a
  short window.
- Compare the intended reading order with keyboard order. Check for page
  overflow, clipped actions and nested scroll traps. Keep an essential
  wide comparison inside its own labeled region with associated headers.
