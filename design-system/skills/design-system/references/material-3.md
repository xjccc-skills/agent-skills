# Material Design 3

Use when the project follows Material or a task needs adaptive panes.
Adopt the relevant layout pattern independently of the rendering framework.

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

For an inbox, keep one selection by message ID. Show list and detail together
when both fit. On collapse, keep an open message visible. With no selection,
show the list and use a placeholder for the additional pane when expanded.

Open a message partway down a filtered list. Narrow the window, use Back and
verify the filter and scroll position. Reopen the message and widen the window.
Check that the selected row matches the detail, including after retrying a
failed load. Check long subjects on both sides of the actual pane threshold.
