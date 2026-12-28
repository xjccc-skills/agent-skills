# Verify access to the task

## First pass

Use native keyboard activation and a visible focus indicator. Keep names
and expanded or selected states meaningful. Associate feedback with the
control it describes. Avoid duplicate or conflicting announcements.

## Details

Start with the same action and recovery path for touch, keyboard and
assistive technology where supported. Follow the host standard and the
project's accessibility target. On the web, relevant
[WCAG 2.2](https://www.w3.org/TR/WCAG22/) checks include the following.

- Use native controls where possible. Check the accessible name, role,
  state and order. Operate without a pointer, verify visible focus is
  unobscured, dismiss a dialog and confirm focus returns to a useful control.
- Test text resizing to 200% where applicable. For vertically scrolling
  pages check [reflow](https://www.w3.org/TR/WCAG22/#reflow) at 320 CSS px
  equivalent. Preserve information and operation. Isolate content requiring
  two-dimensional layout, such as an essential comparison grid.
- Measure the interactive area separately from the glyph. For web AA,
  [target size](https://www.w3.org/TR/WCAG22/#target-size-minimum) is at
  least 24 by 24 CSS px subject to the listed exceptions. Document any
  exception relied on. Keep larger project or platform touch targets.
- Check a failed save, error announcement and retry without losing input.
  Preserve state changes when motion is reduced. Provide an alternative
  to drag-only controls. Verify contrast for text, focus and relevant states.

Record what was measured and what still needs a device, screen reader or
user check. A subset of checks cannot certify conformance.
