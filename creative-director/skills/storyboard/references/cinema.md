# Optional cinema v2 exchange

Use this reference only for a host that implements the cinema v2 photo workflow. Other boards retain the user's timing units, IDs and coverage requirements. A plugin update cannot change a deployed renderer.

## From inventory to plan

Select groups across the whole authorized inventory. Record global source indices starting at zero. In a second pass address groups by their shot number starting at one. Choose the change of scale or pose, the cue and the number of beats. Retain the rest of the plan when repairing an invalid group. If there is no convincing link, use a plain photo. Map each global index to its canonical ID when compiling. The first three are `P01`, `P02`, `P03`. Never send code, file paths or URLs as effects.

For example, in a five-image collection a selection like `{"groups":[[1],[2,3],[0]]}` shows source index 1 first, compares indices 2 and 3, then returns to index 0. Index 4 can appear only in the wall under highlights. For the detail pass on the arranged groups, `{"shots":[{"shot":2,"effect":"panels","beats":6,"text":"","cue":""}]}` proposes the comparison for three seconds at 120 BPM. Use 2–8 whole beats for a detail suggestion, and leave the text and evidence cue empty together when no words are needed. Leave the title, wall, final durations, sound and exact transition timing to the compiler. Check the compiled output because reorganization for coverage or explicit runtime can change these decisions.

A new creative request uses `style: "cinema"` and `cinema: {"version":2,"aspect":"auto","coverage":"highlights"}`. The default open duration is `requestedDurationMs: null`. The plan keeps the same cinema object and `profile: "director-v1"`. Legacy plans without the object stay on their original path.

- Choose 1920 × 1080 for landscape or 1080 × 1920 for portrait. Preserve `auto` on both sides when the planner chose the canvas. At 60 fps one shot is 48–720 frames. The total may reach 108000 frames. Derive the frame of each cumulative boundary once to avoid rounding drift. Respect explicit duration. Keep intervals adjacent and end exclusive.
- Keep all selected assets in source order, up to 512. One to three primary layers may share a shot. Partition the long axis into full-height columns in landscape or full-width strips in portrait. Allow a 0–32 px gutter and at least 180 px per layer. Use `contain` for fragile crops. A primary ID appears at most once.
- With `all`, every asset appears in a primary layer. In standard `highlights`, any omitted primary ID requires a closing `wall`. A wall starts on its own primary image, reveals the whole inventory, then recalls the opener. Its secondary appearances are implicit. Report them separately. A literal “show each exactly once” request excludes a repeating wall even under `all`.
- Assign a transition to every shot after the first. Use `cut` with zero overlap or `iris`, `dissolve`, `warm-flash`, `wipe-down` with a symmetric window of 1–30 frames per side. Account for neighboring transitions and protect caption reading windows. Keep music cues on shot starts from frame zero. Ambient settings are `quiet`, `park`, `sea`, `city`.

| Effect | Primary layers | A useful reason to select it |
| --- | --- | --- |
| `title` | 1 | An opening image provides space for the title |
| `photo` | 1 | A single image needs time to breathe |
| `match` | 1 | The preceding shot shares an observed subject or shape |
| `panels` | 2–3 | The viewer needs to see related views at the same time |
| `sequence` | 2–3 | Two or three aligned poses show a real change |
| `orbit` | 1–3 | A circular subject or arrangement supports rotation |
| `window` | 1 | An opening in one view leads the eye into the next |
| `wall` | 1 | A closing detail pulls back into a collective memory |

Use a brief `journal`, `poetic`, `playful` or `minimal` voice if appropriate. The subtitle switch takes precedence over all styles. `sfx` can be `none`, `wave`, `shutter`, `bell`, `bird`, `drop` or `sweep`. In standard mode, a sweep starts on entry. Other sounds target the shot midpoint. When ambience is off the stored cue stays editable and should be inaudible. Music can be smart, custom or absent. Preserve these choices when editing without new inference.

## Precision and exact selections

Use this extension only when the host supports it. To select four photos from the five above, preserve the full asset list and use the following cinema object.

```json
{"version":2,"aspect":"auto","coverage":"highlights","precision":true,"count":4}
```

Count distinct primary IDs across all groups. Here the three groups contain four photos. Omit `count` for automatic selection. Supply it only for precision highlights, as an integer from one through the inventory size. Precision also works with `all` when the brief requires every input. Precision excludes the wall in both cases. Never fill a transition, background or return with an unselected source. Omit `precision` for the standard profile.

Each precision shot may carry a `craft` object. For a visual return in shot 3, show the puddle and recall the sun in shot 1 through its reflection.

```json
{"focus":[0.48,0.5],"motif":"ring","move":"pull","color":"#a8CCff","link":1}
```

Use normalized coordinates from the upper left, both from zero through one. Choose a visible `ring`, `wave`, `line`, `arch` or `leaf` motif, or `none`. Choose `push`, `pull`, `left`, `right` or `hold`. Give a six-digit hex color with a leading #. Omit the optional `link` unless an earlier shot supplies a meaningful connection. Its value is that shot's one-based number. Recheck links after moving a shot. In precision mode a sweep targets the cut with a lead-in when possible. Shutter accents in a sequence target the internal image switches.

## Inspect the result

From the storyboard directory run `python3 scripts/check_cinema.py PLAN.json`. Pass the exported plan itself, outside any task receipt or draft. For a strict number of photos append `--select N` using the number from the original brief. This separately catches a dropped or altered request even if the plan is internally consistent. Output lists primary IDs in order, overview-only IDs, omissions, callback shot pairs with their start frames, effect and transition counts, planned intervals minus caption fades and enabled foley targets. A reveal or mask can further shorten the reading window. A sequence may contain more visible cuts than its single scheduled interval. Check it in playback. Invalid plans exit nonzero.

The `playbackPrompts` list suggests where to watch. Each entry gives the inclusive shot range and the time interval in milliseconds, excluding the end. These prompts leave the film and exit status unchanged.

- Review each uninterrupted run of four or more `panels` shots or four or more `orbit` shots. Try a single image between comparisons if the repetition distracts from the story.
- Intersect the interval between caption fades with the portion clear of both transitions. For the title effect, also intersect it with 37–75% of the shot, when the lettering is fully revealed. Allow 160 ms per character with a floor of 800 ms and a ceiling of 3000 ms. Replay shorter holds for legibility.
- For 20 or more photos, check whether the fully open wall, estimated at 13% of its shot, holds for at least 750 ms. If it falls short, try a longer pause before the return.

The plan alone lacks source dimensions. Leave crop risk unassessed when using `check_cinema.py`. The worker checks the actual JPEG for each single-image `photo`, `window` or `match` shot with `fit: "cover"`. Set `r = (JPEG width / JPEG height) / (output width / output height)`. If `min(r, 1/r) < 0.45`, the worker flags `crop_risk` for playback. Compare the subject with the source before recommending `contain` to retain the full image.

These are editorial checks over the plan. The application's parser remains responsible for complete schema and authorization checks. Confirm the saved revision, model receipts, actual export and playback separately. A source label alone cannot prove real inference.
