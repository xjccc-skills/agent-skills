# Material Design 3

## First pass

Decide which panes are visible on first open independently of the selected
item. Preserve the active ID, return target and scroll position when panes
collapse or expand. Keep a single source of truth across layouts.

## Screen decisions

Separate selection by stable ID from pane visibility. Back can close a
detail pane while the row stays selected. Give titles priority over
metadata and keep the current state visible in both views. Let both panes
read the same state when they fit. Check return focus and scroll position
after resizing in both directions.

## Platform guidance

- Choose a [canonical layout](https://developer.android.com/develop/ui/compose/layouts/adaptive/canonical-layouts)
  by task. Use list-detail for selecting and inspecting an item, a feed
  for scanning peers, or a supporting pane for tools alongside primary work.
- Use [window size classes](https://developer.android.com/develop/ui/compose/layouts/adaptive/use-window-size-classes)
  for large layout changes. Respond to available width and height during
  resizing. A short landscape window can still limit usable space.
- Reuse the project's [theme](https://developer.android.com/develop/ui/compose/designsystems/material3)
  for color roles, type and shapes. Keep surface and foreground roles
  paired in each theme. On other platforms derive thresholds from the
  space the content needs in local units.

## Project example and checks

Open a message partway down a filtered list. Narrow the window, use Back and
verify the filter and scroll position. Reopen the message and widen the window.
Check that the selected row matches the detail, including after retrying a
failed load. Check long subjects on both sides of the actual pane threshold.
