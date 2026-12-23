# Creative Director 2.1

Use one skill for a specific job or ask the director to coordinate the work.
Each skill works on its own, in the user's language, with the media and tools
available in the current session.

| Entry | Try asking | What you get |
| --- | --- | --- |
| [creative-director](skills/creative-director/SKILL.md) | Plan a quiet family film from these photos. Give me the brief and shots only. | A creative brief, a timed plan and checks for a future cut. |
| [storyboard](skills/storyboard/SKILL.md) | Fit these ten photos into eight shots. Use each once and hold captions for two seconds. | A shot table with source IDs, framing, movement, text and sound, plus a coverage check. |
| [cinetic-native](skills/cinetic-native/SKILL.md) | Use original Cinetic Studio; render, watch and refine this film. | Explicit native workflow, pinned upstream source and offline runtime preflight. |
| [visual-review](skills/visual-review/SKILL.md) | Review these two frames from shot 4. What changed and what still needs playback? | Findings tied to observed evidence, proposed fixes, rechecks and gaps. |

Both the director and the standalone storyboard honor a requested duration,
range or limit. Leave the length open and they choose a runtime based on the
material and story, accounting for action, narration and caption reading time.
The plan includes the total and a brief explanation of the pacing.

## Native Cinetic (opt-in)

Use `creative-director:cinetic-native` in Codex or `/creative-director:cinetic-native` in Claude Code. Choose Studio v3 by default within this path, or explicitly choose original Remotion Cinetic v2. Studio includes the full pinned upstream skill (install the plugin, not just the wrapper folder); Remotion is a separate verified local source path. No automatic downloads or generic fallback. See [native runtime and source pin](skills/cinetic-native/references/native.md). The existing Creative Director workflow remains independent.

## Photo stories

A film can move from a bicycle wheel on one street to the reflection of a
sunset in another town. Find that connection before splitting the list into
production batches. For a strict selection, show only the requested number
of distinct photos. A return can echo a shape, gesture or musical phrase.
When the brief permits an overview of the entire trip, a photo wall can
show the remaining images. Report these separately.

For a new cut, try “Make a short film from these photos. Find a visual
connection across the albums, use it in the opening and reprise it at the
end. Let the story determine the running time. Deliver the film and the
coverage report.” For a strict selection, add “Choose exactly four photos.
Review the rendered transitions, fix any framing errors and recheck the
export.” For a plan, end the request with “Storyboard only.”

Optional local tools are included in each skill directory. Use Python 3.10+
for matching and timeline checks. Export checks also use FFmpeg and ffprobe.
See [the five-photo exercise](examples/cinema.md) for runnable examples,
the optional cinema v2 profile and expected limitations. A host without
these tools can still perform the editorial workflow.

## Install and invoke

Add the marketplace once. If it is already configured, install just the plugin.

**Codex**

```sh
codex plugin marketplace add xjccc-skills/agent-skills
codex plugin add creative-director@xjccc-skills
```

Select `creative-director:creative-director`, `creative-director:storyboard` or
`creative-director:visual-review`.

**Claude Code**

```text
/plugin marketplace add xjccc-skills/agent-skills
/plugin install creative-director@xjccc-skills
```

Use `/creative-director:creative-director`, `/creative-director:storyboard` or
`/creative-director:visual-review`.

**One skill** — Copy a single folder from [skills/](skills/) into a skill
search location for your host. Keep its name and contents. For example,
invoke the standalone storyboard as `$storyboard` in Codex or `/storyboard`
in Claude Code.

## What happens to the media

Planning ends with the requested plan. Review leaves the source unchanged.
When you request production, the host needs suitable tools and access to
the assets. The optional scripts read local observations, plans and movies.
The host supplies rendering, models, access control and delivery. Updating
this plugin has no effect on a deployed worker until its implementation
supports the same capabilities.

A reviewer can check a caption in one frame. Judging a transition requires
the surrounding sequence. Checking sound against picture also requires audio.
See the [sample storyboard and paired frames](examples/guangdong.md) for a
reproducible exercise with synthetic inputs.
