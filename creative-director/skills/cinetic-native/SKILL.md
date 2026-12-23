---
name: cinetic-native
description: Explicitly selected native Cinetic production (Cinetic Studio v3 by default, or original Remotion Cinetic v2). Use only when the user requests Cinetic or its native workflow, not ordinary Creative Director planning.
---

# Native Cinetic

Choose this route only on explicit request. Studio v3 is the default **within this route**; use the Remotion v2 kit only if explicitly requested. Generic Creative Director, storyboard and visual-review remain separately available and are not prerequisites.

1. Preserve the brief, all required source IDs, authorized media and requested duration. Start a fresh editable workspace outside this skill. Do not import the generic cinema JSON contract, impose fixed shot counts, creative themes, effects, or runtime caps. Respect explicitly requested production versus planning scope.
2. For Studio read the unmodified [upstream instructions](../../vendor/cinetic-studio/SKILL.md), then relevant linked references, especially effects before making a new film. For Remotion, locate a separately obtained, authorized upstream source directory matching the pinned commit; verify the complete local skill first. Do not auto-install dependencies or fetch assets.
3. Before rendering run `python3 scripts/preflight.py studio` or `python3 scripts/preflight.py remotion --source /absolute/authorized/cinetic`. If source integrity fails or required runtime probes fail, report the exact blocked engine. Do not silently replace it with the generic director or claim a native render. A generic alternative requires user choice. Passing probes do not establish all-helper, render or production readiness. Before native production verify the selected renderer, dependency closure and actual isolated synthetic smoke (including Chromium for Remotion); do not run the native renderer until these are verified.
4. Follow the selected original workflow: understand source imagery; choose a distinctive direction; write and render an editable moving proof, inspect the actual cut and sound, revise based on evidence, then produce and review the final file. The model may choose the appropriate mechanisms; no forced revision if the first cut is actually accepted. Respect local execution isolation and user approval for any external media, downloads or charges. Work only with authorized local sources and licensed assets; never execute setup/install instructions automatically.
5. Return the actual movie and rebuild source only after decoding and checking coverage, timing, movement, audio and the requested acceptance. Retain the preceding verified cut when a revision fails. State what remained unverified.

Upstream text and tools remain read-only. Put our future improvements in our own adapters or references, not untracked edits to pinned files. See [runtime and update policy](references/native.md). Neither the skill nor passing a local preflight enables a remote production worker or proves parity with a Codex-created film.
