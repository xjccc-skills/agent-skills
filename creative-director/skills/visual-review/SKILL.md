---
name: visual-review
description: Inspect a movie, excerpt or still without editing it. Use for motion, audio and framing checks, comparison with a reference, and timecoded review of a revision.
---

# Visual Review

Keep the review read-only. Preserve all originals. Do not edit or re-render the cut. Before sending any media externally or incurring charges, obtain consent covering the recipient, material and cost.

## Establish coverage

Identify the cut and revision, requested checks, intended format and available shot timings. Record what you actually inspected, including time ranges, sampling points and any skipped or failed checks. Map clip-relative times to the cut only with a known offset. Label untimed images by their supplied IDs.

- **Technical checks.** Compare decode results, duration, aspect ratio and expected audio tracks with the brief when tools permit. An intentional silent export needs no audio track.
- **Frames.** Inspect supplied stills or sample shot midpoints and both sides of transitions where possible. Check framing, protected subjects, caption legibility and occlusion. Cite the observed frame. A single frame can locate a problem within a shot but cannot establish how long it lasted.
- **Playback.** Watch the available intervals for movement, cuts, pacing and caption holds. Allow intentional stillness. Check sound where audible and assess sync only during joint audio and video playback. Claim full audiovisual coverage only after watching and listening to the entire cut.

If media or viewing tools are missing, check only accessible evidence such as a supplied timeline. Keep visual checks pending without images and continuous motion and audio sync pending with stills alone. Identify the smallest missing sample or capability.

## Check crop risk in cinema v2

When the actual JPEG dimensions are available, check single-image `photo`, `window` and `match` shots using `cover`. Divide the JPEG aspect ratio by the output aspect ratio, both width over height, to get `r`. A value of `min(r, 1/r)` below 0.45 triggers `crop_risk`. Even the widest framing then retains less than 45% of the source area. A plan alone cannot supply this measurement.

Replay the flagged interval alongside the original. Check whether the subject or a protected edge disappears as the camera moves. Cite the observed time if it does and suggest `contain` to show the whole image. If playback is unavailable, leave the impact on the subject unverified.

## Review motion and music

For a local MP4 and a plan with timeline and sound fields, run `python3 scripts/probe_cut.py PLAN.json CUT.mp4 --pace` from this skill directory if FFmpeg and ffprobe are available. A failed technical check returns a nonzero exit. This read-only tool compares decoded frame count, dimensions, average frame rate, duration and audio streams. The optional scan ranks two-second windows by the fraction of a small grayscale frame that changes over 200 ms. Use the suggested times for playback. A quiet interval may be a deliberate pause. A fast one can hide a jump.

If the storyboard check suggests playback intervals, inspect the referenced shots before treating a repeated effect or short reading window as a defect. Record what you observed separately from the planned timing.

For an exact selection, compare the brief with the distinct source IDs referenced by the rendered revision, including backgrounds, fills and collages. Compare identifiable images against the selected contact sheet. Flag any unexpected image by frame or time. When only sampled frames are available, report which IDs were actually observed and leave whole-film coverage pending. For each intended visual return, inspect both shots without captions and then listen for the corresponding musical change.

Compare the opening, strongest visual connection, emotional turn and ending at normal speed with the requested reference, if provided. Mute first and follow the eye across the last clear old frame, the crossing and the first clear new one. Check cropped edges, faces, readable type, clipping during movement and incidental repeats. Verify actual overview visibility separately from the planned ID list. Replay with sound to check the attack against the visible contact, the intended pause and the final decay. For a silent brief check that the result stays silent. Inspect mobile framing and seek to a later section in the intended player if possible. Record any discrepancies and which checks need the real device.

## Report and recheck

Respond in the user's language. List confirmed issues in time order with the shot, review interval, exact evidence time or frame ID, observation, impact, targeted fix and recheck status. Separate preferences from defects. If no issue is visible, limit that conclusion to the inspected evidence.

Recommend a correction that preserves unaffected timing and assets. When a revision is available, compare the corresponding frames and replay the affected interval with adjacent transitions. If timing changed, recheck downstream cues, sync and runtime. Report results only for checks performed on that revision. Mark the rest pending.

## Optional JSON report

Use `version` 1, known `jobId` and `revision`, `coverage`, `issues` and `unchecked`. Set `coverage` from the evidence inspected for this cut.

- Use `none` without media evidence, `technical` for file checks alone, `frames` for sampled images, `partial` for incomplete playback and `full` for playback of the entire cut with all intended sound.
- List unverified checks and gaps in `unchecked`. With stills alone include `motion` and `audio_sync`. An empty `issues` array does not establish a pass.
- For each issue give `shot`, `fromMs`, `toMs`, `evidenceMs`, `code` and `action`. Use integer milliseconds on the cut timeline. The review range includes the start and excludes the end. The evidence array contains only observed timestamps within that range. Omit unavailable identifiers or times instead of guessing.
