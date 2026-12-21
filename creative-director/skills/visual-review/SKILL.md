---
name: visual-review
description: Review a rendered video, excerpt or still frame against a brief. Use for read-only inspection, timecoded findings and verification of a revised cut.
---

# Visual Review

Keep the review read-only. Preserve all originals. Do not edit or re-render the cut. Before sending any media externally or incurring charges, obtain consent covering the recipient, material and cost.

## Establish coverage

Identify the cut and revision, requested checks, intended format and available shot timings. Record what you actually inspected, including time ranges, sampling points and any skipped or failed checks. Map clip-relative times to the cut only with a known offset. Label untimed images by their supplied IDs.

- **Technical checks.** Compare decode results, duration, aspect ratio and expected audio tracks with the brief when tools permit. An intentional silent export needs no audio track.
- **Frames.** Inspect supplied stills or sample shot midpoints and both sides of transitions where possible. Check framing, protected subjects, caption legibility and occlusion. Cite the observed frame. A single frame can locate a problem within a shot but cannot establish how long it lasted.
- **Playback.** Watch the available intervals for movement, cuts, pacing and caption holds. Allow intentional stillness. Check sound where audible and assess sync only during joint audio and video playback. Claim full audiovisual coverage only after watching and listening to the entire cut.

If media or viewing tools are missing, check only accessible evidence such as a supplied timeline. Keep visual checks pending without images and continuous motion and audio sync pending with stills alone. Identify the smallest missing sample or capability.

## Report and recheck

Respond in the user's language. List confirmed issues in time order with the shot, review interval, exact evidence time or frame ID, observation, impact, targeted fix and recheck status. Separate preferences from defects. If no issue is visible, limit that conclusion to the inspected evidence.

Recommend a correction that preserves unaffected timing and assets. When a revision is available, compare the corresponding frames and replay the affected interval with adjacent transitions. If timing changed, recheck downstream cues, sync and runtime. Report results only for checks performed on that revision. Mark the rest pending.

## Optional JSON report

Use `version` 1, known `jobId` and `revision`, `coverage`, `issues` and `unchecked`. Set `coverage` from the evidence inspected for this cut.

- Use `none` without media evidence, `technical` for file checks alone, `frames` for sampled images, `partial` for incomplete playback and `full` for playback of the entire cut with all intended sound.
- List unverified checks and gaps in `unchecked`. With stills alone include `motion` and `audio_sync`. An empty `issues` array does not establish a pass.
- For each issue give `shot`, `fromMs`, `toMs`, `evidenceMs`, `code` and `action`. Use integer milliseconds on the cut timeline. The review range includes the start and excludes the end. The evidence array contains only observed timestamps within that range. Omit unavailable identifiers or times instead of guessing.
