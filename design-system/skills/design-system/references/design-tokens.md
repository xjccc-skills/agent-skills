# Map design decisions to tokens

## First pass

Map each repeated role to the existing component or theme token. Keep
labels, units and validation feedback legible in each state. Check the
rendered result when a value changes or reaches a boundary.

## Details

Trace a real component in each affected theme. Follow its use of public
props, theme roles, aliases and primitive values back to the owner. Check
generated bindings against their source. Prefer a supported variant over
overriding internals.

1. List the changed decisions and their units. Include type, foreground and
   background, spacing, grid, radius, elevation, visible size, hit area and
   thresholds where relevant. Reuse an existing semantic role when the
   meaning and states match. Two equal numbers can have different owners.
2. Map roles to actual project identifiers. For example, a selected row
   might consume a selection surface and its matching text role on each
   client. Preserve the native appearance and scaling of both controls.
   A CSS pixel, point and density-independent pixel belong to separate
   coordinate systems.
3. When a shared role is missing, propose the smallest addition with an
   owner, consumers, fallback and supported modes. Keep a one-screen layout
   exception local. For a rename, map current users and keep old bindings
   until their consumers migrate. Run existing generation and build checks.
4. Resolve each affected alias to a typed value per mode. Check missing
   targets, cycles, unit mismatches and accidental changes to unrelated
   consumers. Compare the resolved values and actual rendered states of
   one changed component and a neighboring control.

Use the project's current representation. For an explicit exchange-format
task, check the target tool's support for the
[Design Tokens Community Group format](https://www.designtokens.org/tr/2025.10/format/).
A design record can refer directly to the theme without adding a second
token file.
