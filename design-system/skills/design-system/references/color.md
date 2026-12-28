# Color and state

## First pass

Use semantic surface and foreground pairs. Communicate selected, disabled
and warning states with readable text or shape as well as color. Check
contrast in the actual component, including focus.

## Details

Use semantic foreground and surface pairs from the active theme. Resolve
normal, selected, pressed, focus, error and disabled roles separately. Pair
status color with a word, icon or shape that still conveys meaning in
monochrome. Reserve emphasis for the primary action and relevant feedback.

For web work targeting WCAG 2.2 AA, check
[text contrast](https://www.w3.org/TR/WCAG22/#contrast-minimum) at 4.5∶1
for ordinary text and 3∶1 for qualifying large text, with the specified
exceptions. Check [non-text contrast](https://www.w3.org/TR/WCAG22/#non-text-contrast)
at 3∶1 against adjacent colors where required to identify a control, state
or graphical object. Use the applicable native standards on other targets.

Measure the final composited background in light and dark themes. For a
toolbar over photos, test both bright and dark images while scrolling.
If contrast varies too far, use the existing opaque surface or a stable
backing layer. Check high contrast and reduced transparency where supported.
Record measured pairs, state and method. A static swatch cannot establish
legibility over changing content.
