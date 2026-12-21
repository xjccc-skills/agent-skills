# Creative Director

Use one skill for a specific job or ask the director to coordinate the work.
Each skill works on its own, in the user's language, with the media and tools
available in the current session.

| Entry | Try asking | What you get |
| --- | --- | --- |
| [creative-director](skills/creative-director/SKILL.md) | Plan a quiet family film from these photos. Give me the brief and shots only. | A creative brief, a timed plan and checks for a future cut. |
| [storyboard](skills/storyboard/SKILL.md) | Fit these ten photos into eight shots. Use each once and hold captions for two seconds. | A shot table with source IDs, framing, movement, text and sound, plus a coverage check. |
| [visual-review](skills/visual-review/SKILL.md) | Review these two frames from shot 4. What changed and what still needs playback? | Findings tied to observed evidence, proposed fixes, rechecks and gaps. |

Both the director and the standalone storyboard honor a requested duration,
range or limit. Leave the length open and they choose a runtime based on the
material and story, accounting for action, narration and caption reading time.
The plan includes the total and a brief explanation of the pacing.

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
the assets. The plugin supplies instructions and examples. It installs no
renderer, model, background service or upload integration.

A reviewer can check a caption in one frame. Judging a transition requires
the surrounding sequence. Checking sound against picture also requires audio.
See the [sample storyboard and paired frames](examples/guangdong.md) for a
reproducible exercise with synthetic inputs.
