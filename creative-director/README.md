# Creative Director 2.0

[中文使用指南](README.zh-CN.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

The plugin has one entry, [cinetic-native](skills/cinetic-native/SKILL.md).
Choose it once and say which stage you want. Studio v3 is the default.
Remotion v2 requires an explicit request and a separately supplied local kit.

## Install and invoke

Install the complete `creative-director` plugin. Copying the skill directory
alone omits the pinned Studio tools and their license.

From the **agent-skills repository root**, choose the commands for your host.
If the marketplace already exists, check its source and skip adding it again.

**Codex**

```sh
codex plugin marketplace add .
codex plugin add creative-director@xjccc-skills
```

**Claude Code**

```text
/plugin marketplace add ./
/plugin install creative-director@xjccc-skills
```

For a published release, replace the local path in the first command with
`xjccc-skills/agent-skills` after confirming that the catalog carries the
desired version. Start a new session and check the installed source and version.

| Host | Entry |
| --- | --- |
| Codex | Select `creative-director:cinetic-native` |
| Claude Code | Run `/creative-director:cinetic-native` |

## Example requests

| Goal | Brief |
| --- | --- |
| Direction | Explore an original approach for this collection. Explain how to test the most uncertain passage. Stop at the concept. |
| Storyboard | Plan a 20-second silent cut. Show the timing, source IDs and framing. Do not render. |
| Production | Make an original film from this authorized folder. Choose the length. Deliver the MP4, editable project and coverage report. |
| Review | Inspect this export without changing it. Give timecodes, impact, proposed fixes and playback limits. |
| Revision | Rework only the middle section, preserve the approved opening and recheck the joins. |

Say whether the collection is a selection pool or every eligible image must
appear. Specify exclusions for the entire edit, including the ending. If
overview-only appearances count, ask for a separate tally. For a reference
film, identify admired qualities, things to avoid and permissions for reuse.
The [editorial guide](skills/cinetic-native/references/creative-review.md)
keeps the treatment open to the current brief.

## Rendering

From the repository root, use the project's Python interpreter to check Studio.

```sh
python3 -B creative-director/skills/cinetic-native/scripts/preflight.py studio
```

A passing diagnostic verifies the source and probes. Production still needs an
isolated renderer test and review of the export. See [runtime checks](skills/cinetic-native/references/runtime.md)
for dependencies, troubleshooting and Remotion setup. Downloads, transfers
and charges require authorization. The plugin does not install dependencies
or switch workflows automatically.

## Migration

The plugin name remains `creative-director`. When upgrading from 1.0.0 to
2.0.0, replace the separate `creative-director`, `storyboard` and
`visual-review` skills in prompts and automation with the entry above.
Specify the stage you want. The old commands have no aliases.

If you tested an earlier draft of this change, verify the source and
entry even if the version matches. The draft-only cinema v2 JSON tools
are no longer included. Migrate any scripts that depended on them.

After updating, check for standalone copies managed by your host if older
entries still appear. The bundled Studio tree lives under `vendor/` and is
read by the adapter. It is outside the plugin's public skill directory.

## Credits

[Cinetic](https://github.com/Leonxlnx/cinetic) is by **Leonxlnx**.
xjccc-skills maintains the independent adapter, checks and review guidance.
Studio v3 ships unchanged with its [MIT license](vendor/cinetic-studio/LICENSE.txt).
See the [pinned revision and redistribution notice](THIRD_PARTY_NOTICES.md).
