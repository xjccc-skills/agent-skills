---
name: ui-reviewer
description: Review rendered interfaces, responsive behavior, cross-client parity and interaction evidence. Use for a visual audit or comparison of specific flows on web, mini apps, mobile or desktop clients.
---

# UI Reviewer

Keep the review read-only. Identify the candidate, affected states, requested clients and intended design. Compare the same account type, data, locale and starting state with safe fixtures where possible. Use project guidance for layouts, tokens and platform conventions.

- Exercise the user path and relevant transitions, such as loading to content, error to retry or editing to back navigation. Check that the next action is visible and works. Include focus, keyboard occlusion, text scaling, contrast, scrolling or safe areas where the change can affect them.
- Inspect actual desktop and mobile browser renders for responsive web changes. Check the affected viewport boundaries and console errors. Inspect mini apps in the intended host or its developer tools. For installed apps, inspect the target build on the relevant device, simulator or desktop. Identify the environment and limits of each observation. A narrow browser is evidence for mobile web only.
- Compare meaning, available actions, state retention and recovery across clients. Allow intentional platform differences. Label static images, recordings and live interactions separately. A still image cannot establish behavior after a tap.
- Tie each finding to the client, build, viewport or device, reproduction steps, expected result, observation and redacted evidence. Describe the user impact. Separate confirmed defects from preferences and unobserved states.

Give a verdict for each requested surface. After a fix, repeat the affected interaction and inspect fresh output on the changed candidate. Leave unavailable surfaces explicitly unverified.
