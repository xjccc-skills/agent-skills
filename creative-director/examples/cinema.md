# A five-photo edit

Use this small synthetic inventory to test cross-album matching, composition and coverage. It has no private photos or model credentials. Run the commands from the plugin directory with Python 3.10 or newer.

```sh
python3 skills/creative-director/scripts/connections.py examples/inventory.json
python3 skills/storyboard/scripts/check_cinema.py examples/cinema.json
python3 -B examples/test_cinema.py
```

A puddle, the low sun on the pier and the wheel of a parked bicycle share a circle. The two bicycle frames show a change of angle. The sign is protected from automatic pairing. Compare the matching suggestions with [one possible plan](cinema.json). A simultaneous comparison reprises the wheel without claiming that the bicycle was moving.

| Frames at 60 fps | Primary views | What to check |
| --- | --- | --- |
| 0–240 | P02 | One opening, with 2.2 seconds between the title fades and waves at frame 120 |
| 240–420 | P03 and P04 | An iris from 228 to 252, then both wheels visible together, with a bell at 330 |
| 420–780 | P01 | The sweep starts at 420, the wall shows all five photos and the sun returns |

The title aperture can shorten the readable interval within the planned fades. Check actual letter visibility on screen. The total is 13 seconds. The plan has three scheduled shots, four primary photos and one overview-only sign, P05. Its duration follows this example's beats. It imposes no target on a new film. Requiring each asset as a primary layer makes this plan fail. A valid revision could split the middle section and give the sign its own protected shot. Retest its new duration, transitions and sound.

## Choose exactly four photos

Try `python3 skills/storyboard/scripts/check_cinema.py examples/cinema.json --select 4`. The check fails because the original wall also reveals the fifth image. To test the precision variant, use a copy of the plan. Set `precision` to true and `count` to 4 inside `cinema`. In shot 3 change the effect to `photo` and add the `craft` object from [the precision example](../skills/storyboard/references/cinema.md#precision-and-exact-selections). Run the same command on the copy. The output should show four primary IDs, P05 omitted, no wall-only IDs, and a return from shot 1 to shot 3. The test suite runs both variants in memory.

## Inspect a rendered cut

To test an actual exported MP4, use its own plan and private local file. The executable reads media only through FFmpeg and ffprobe. The pacing scan takes an extra decoding pass.

```sh
python3 skills/visual-review/scripts/probe_cut.py PLAN.json CUT.mp4 --pace
```

Technical evidence does not establish subjective quality. Watch each suggested interval, the title, the transfer between wheels and the final return in the real export. Listen to the contacts with picture. For a muted version turn ambience off and music to `none`. Check the absence of the audio track even when cues remain stored.
