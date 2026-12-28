# IBM Carbon

## First pass

Keep comparable numbers aligned with their units. On narrow screens give
explanations their own wrapping row so the first data stays in view.
Recalculate totals from the visible records and keep other filters intact
when clearing one.

## Screen decisions

Use compact rows with clear headers. Right-align comparable numbers with
tabular figures. Keep each value, unit and status together when columns
wrap. Distinguish zero, missing data and exact thresholds. Derive rows
and totals from the same filters. Preserve other constraints when clearing
one. Distinguish no matches from a failed load.

## System guidance

- [Spacing](https://www.carbondesignsystem.com/building-blocks/foundations/spacing/overview)
  distinguishes small gaps within a group from larger breaks between groups.
  Keep sufficient room for meaningful values and the target input method.
- [Data tables](https://www.carbondesignsystem.com/building-blocks/core/components/data-table/guidelines)
  place table-wide controls in a toolbar and optional details in expandable
  rows. Choose a supported row density and matching header size. Use a
  skeleton for a slow initial load. In Carbon batch mode, show the batch
  actions, disable competing row commands and provide a way out.

## Project example and checks

For an inventory comparison, keep product, available quantity and unit
visible together. Align comparable numbers consistently. Distinguish zero
from missing stock. Move supplier notes into details. If columns must scroll,
keep scrolling local to the table and preserve header associations.

Test long names, zero stock and unavailable data at the narrowest supported
width. Sort and select two records. Verify the batch target by record ID,
then cancel and check that row actions return. Filter to no matches and
clear the filter. Verify a failed request instead offers a working retry.
