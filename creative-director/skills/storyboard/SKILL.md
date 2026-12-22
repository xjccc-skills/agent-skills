---
name: storyboard
description: Turn a brief and numbered sources into a timed storyboard. Use for global selection, shot choreography, captions and sound, coverage checks or cinema v2 plan diagnostics.
---

# Storyboard

Plan only. Leave the source files unchanged and do not render. Use the brief and asset list directly. Obtain consent for any external media transfer or charge, including the recipient, material and cost.

Keep the user's IDs, including leading zeros. If IDs are missing, assign stable labels and show the mapping. Flag ambiguous or missing sources. When only descriptions are available, identify proposed crops and text positions that still need visual confirmation.

## Build the shot list

1. Identify any requested runtime, range or limit, aspect ratio, shot count, asset usage rules and creative constraints. Label assumptions for open choices. If requirements conflict, explain the conflict and offer a feasible adjustment without silently dropping a constraint.
2. Choose an opening, turning points and closing image. Time each shot to the available material, story emphasis, action, narration and reading needs. When duration is open, derive the runtime from these shots and briefly explain it. Do not ask for a target or impose a preset length.
3. Return a table in the user's language. For each numbered shot include the start and end, all asset IDs, composition and protected areas, camera movement or hold, transition, caption text and display interval, and sound cue or silence. For simultaneous assets, specify layout and individual timing. Distinguish source clip offsets from positions in the final cut.

## Connect shots across the inventory

Select focal images from the full list first, even when detailed planning is split into smaller requests. Map local labels back to stable IDs. Match distant images by a visible detail and write the handoff as two adjacent views. Combine different poses into a sequence only if the composition is stable. Use simultaneous panels for comparison. Record how many distinct views the viewer experiences as well as the number of renderer intervals when a sequence contains internal cuts.

Track primary appearances, decorative repeats, overview-only items, omissions and protected assets separately. Preserve explicit instructions such as “each exactly once” even in a closing collage. When the requested profile cannot honor them, surface the conflict. For the optional cinema v2 exchange, see [the plan reference](references/cinema.md) and run [the local diagnostics](scripts/check_cinema.py) on a supplied plan. Generic boards need no application schema.

For an exact selection, compare the distinct visible IDs with the number requested in the brief. Restrict every background, mask fill and closing view to the chosen IDs. For a visual return, cite the earlier shot, the visible shape or gesture, where it lands in the new frame, and how the soundtrack changes. A callback can use a different image.

## Verify the plan

- Use one time unit and start-inclusive, end-exclusive ranges. Check that the first shot starts at zero, durations are positive and adjacent boundaries match. Count transition overlaps only once. Verify the final end against the calculated total and any user-specified duration constraints.
- Count each cut to a new view as a new shot. A continuous split screen can hold multiple IDs in one shot. Compare the count to the brief. Map every input ID to its shot numbers, including grouped assets. Report omissions, repeats and unknown IDs against the requested usage rules.
- Calculate each caption's planned display time and compare it with any minimum. Check placement against protected areas, movement across cuts, the opening and ending, and sound entrances and exits. Keep proposed cues distinct from verified sync.

For a check-only request, report discrepancies without rewriting the plan. Otherwise correct plan errors within scope and rerun affected checks. Return the checked duration, coverage and any unresolved constraints. Leave render-dependent checks explicitly pending.
