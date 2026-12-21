---
name: storyboard
description: Turn a creative brief and numbered media list into a timed shot plan. Use for sequencing assets, planning framing, movement, captions and sound, or checking an existing storyboard.
---

# Storyboard

Plan only. Leave the source files unchanged and do not render. Use the brief and asset list directly. Obtain consent for any external media transfer or charge, including the recipient, material and cost.

Keep the user's IDs, including leading zeros. If IDs are missing, assign stable labels and show the mapping. Flag ambiguous or missing sources. When only descriptions are available, identify proposed crops and text positions that still need visual confirmation.

## Build the shot list

1. Establish the target duration, aspect ratio, required shot count, asset usage rules and creative constraints. Label assumptions for open choices. If requirements conflict, explain the conflict and offer a feasible adjustment without silently dropping a constraint.
2. Choose an opening, turning points and closing image. Allocate time by story emphasis, allowing enough time for actions and reading. Give each cut or hold a purpose.
3. Return a table in the user's language. For each numbered shot include the start and end, all asset IDs, composition and protected areas, camera movement or hold, transition, caption text and display interval, and sound cue or silence. For simultaneous assets, specify layout and individual timing. Distinguish source clip offsets from positions in the final cut.

## Verify the plan

- Use one time unit and start-inclusive, end-exclusive ranges. Check that the first shot starts at zero, durations are positive, adjacent boundaries match and the final end equals the requested runtime. Count transition overlaps only once on the output timeline.
- Count each cut to a new view as a new shot. A continuous split screen can hold multiple IDs in one shot. Compare the count to the brief. Map every input ID to its shot numbers, including grouped assets. Report omissions, repeats and unknown IDs against the requested usage rules.
- Calculate each caption's planned display time and compare it with any minimum. Check placement against protected areas, movement across cuts, the opening and ending, and sound entrances and exits. Keep proposed cues distinct from verified sync.

For a check-only request, report discrepancies without rewriting the plan. Otherwise correct plan errors within scope and rerun affected checks. Return the checked duration, coverage and any unresolved constraints. Leave render-dependent checks explicitly pending.
