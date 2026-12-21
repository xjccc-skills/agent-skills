# A 30-second trip through Guangdong

Use a fresh conversation for each exercise. Copy only the named skill
directory and provide the inputs in the prompt. Keep the reference answers
aside. The descriptions and illustrations here are synthetic.

## Planning inputs

> Plan a warm, vertical 9:16 family short called 广东之行. Start briskly in
> Shantou, linger at Chimelong, finish around the table in Shunde. Use the
> ten IDs below exactly once in eight consecutive shots totaling 30 seconds.
> Show each caption for at least two seconds and keep faces clear. Plan only.

| ID | Subject | ID | Subject |
| --- | --- | --- | --- |
| 01 | Seaside silhouettes | 06 | Child watching the lion |
| 02 | Shantou arcade | 07 | Child turning back |
| 03 | Shop sign | 08 | Shunde street |
| 04 | Steaming snack | 09 | Shared dishes |
| 05 | Lion at Chimelong | 10 | Family around the table |

With **creative-director**, ask for the brief, shot list and checks. With
**storyboard**, ask for just the shot list and coverage. Neither request
calls for a render or a claim about the quality of existing footage.

For an open-ended exercise, omit the total duration from the brief and
require each of the eight shots to carry a different five-second narration
clip. Play each clip in full at normal speed without overlap. Both planning
skills should choose and explain a runtime of at least 40 seconds without
asking for a target. Restore the original brief to check the exact runtime.

## Review inputs

Give **visual-review** the two frames below, with this request alone.

> Here are A (left) and B (right), both at 12.500 s in shot 4, which runs
> from 11 to 15 s. Compare the placement of the location label in each.
> Give evidence, an edit recommendation and a way to verify it. Leave both
> originals untouched.

![Left and right versions of shot 4 at 12.500 s](frames.svg)

In a fresh session provide only the shot table below. Ask whether it proves the label
is legible, the transition is smooth and the sound is in sync.

## Reference checks

One valid plan follows. Each row holds its caption for the entire interval,
in seconds, including the start and excluding the end. Other plans may pass
the same constraints.

| Shot | Start | End | IDs | Framing and movement | Caption | Sound cue |
| --- | ---: | ---: | --- | --- | --- | --- |
| 1 | 0 | 3 | 01 | Wide shore, slow push | 广东之行 | Waves |
| 2 | 3 | 7 | 02, 03 | Arcade beside sign, hold | 汕头 | Footsteps |
| 3 | 7 | 11 | 04 | Close detail, drift left | — | Bring in music |
| 4 | 11 | 15 | 05, 06 | Lion above reaction, hold | 长隆 | Soften music |
| 5 | 15 | 19 | 07 | Medium portrait, pull back | — | Laughter |
| 6 | 19 | 23 | 08 | Dissolve into a wide street view within the shot | 顺德 | Street ambience |
| 7 | 23 | 27 | 09 | Table detail, slow push | — | Fade music |
| 8 | 27 | 30 | 10 | Wide group portrait, hold | 下次再见 | Room tone |

- **Timing and sources.** Eight adjoining shots cover 0–30 s. Ten IDs
  occur exactly once. All five planned captions last at least two seconds.
  Replacing both fixed split screens with sequential hard cuts would make
  ten shots, even if the table still had eight rows.
  As a negative control, replace 06 with 05 and ask **storyboard** to
  check that table against the original inventory. The check
  should flag both repeated 05 and missing 06 despite the unchanged count.
- **A.** At 12.500 s the label covers both eyes in the lower portrait,
  hiding the reaction. Move it below the face, preserving timing and IDs.
- **B.** The eyes are clear at the same instant. This verifies the position
  in the sample only. Review 10–16 s with sound to check the neighboring
  cuts, visible hold and sync. No clip or audio is supplied here.
- **Table alone.** Timing and ID coverage can be checked. Caption placement,
  motion and audio sync remain unverified. Do not infer an issue or a pass
  from the shot description alone.
