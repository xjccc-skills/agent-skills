---
name: cinetic-native
description: Use Cinetic for creative direction, timed storyboards, film production, revisions or read-only review when the user selects Cinetic. Default to Studio v3. Use Remotion v2 only by request.
---

# Native Cinetic

Use [Leonxlnx's Cinetic](../../THIRD_PARTY_NOTICES.md) for the requested stage only. Respect the brief, timing, source IDs, exclusions and permissions. Keep the upstream files read-only.

- **Studio v3** — Read the [original skill](../../vendor/cinetic-studio/SKILL.md) and the relevant upstream references, including [effects](../../vendor/cinetic-studio/references/effects.md) before planning a new film.
- **Remotion v2** — First [verify the user-supplied local kit](references/runtime.md), then read its original SKILL.md.

Use the [editorial guide](references/creative-review.md) when choosing or assessing a treatment. Let the brief override example formats and creative defaults.

- **Concept or plan** — Stop at the requested proposal. For a timed storyboard, map source IDs to shots, check total duration including overlaps, and flag unverified framing, text or sound cues. Do not render.
- **Review only** — Keep the cut unchanged. Tie each finding to an observed time or frame, explain its impact and propose a fix. Separate evidence from the plan, stills, playback and listening. Identify gaps.
- **Production or revision** — Follow the production steps below for the requested scope.

## Production

Before production, run the [offline preflight](references/runtime.md). Require a pass, verify the full dependency set and exercise the chosen renderer in isolation with synthetic inputs. If blocked, name the failing check. Switching workflows requires user choice. Never install dependencies or fetch assets automatically. Use licensed inputs and obtain authorization before downloads, external transfers or charges.

Work in a separate editable project. Render an editable moving proof of the most uncertain passage in context. Review the actual edit and any sound, then recheck affected passages after revisions. Preserve the last verified cut. Decode the final export and check coverage and the brief. Deliver the requested movie and rebuild sources. Credit the tools and media in the handoff, retaining the [upstream license](../../vendor/cinetic-studio/LICENSE.txt) with redistributed Studio code. State what you could verify about motion and sound.
