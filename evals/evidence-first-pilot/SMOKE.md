# Exploratory in-host quality smoke (2026-12-25)

This is a small engineering smoke, separate from the measured local studies.
Six actual independent assistant sessions completed: three read-only CC
reviews and three DD implementations. Model identity, actual reasoning
effort, request budget enforcement, tokens, cache and cost were **not
independently measured**. Current guidance was retrieved by the participant;
experimental guidance was supplied in the task (same intended wording but
not byte-identical injection conditions). Shared host isolation was by
instruction, not a proven host-level security boundary. These are not
controlled matched provider runs and cannot establish token savings.

## CC (one real review)

Public candidate [66129535](https://github.com/xjccc/todo-list/commit/66129535d757c9600b8eb77bd2ece5d3a5396224),
parent `3ca786849a510d34fd2d850c76365ef0dc4c9f6b`. Three reports used the same
read-only task and fixed source. Two reviewers independently inspected the
anonymized final reports against that exact candidate, without executing code.
All found the same material new focus-before-render issue. Current also found
a concrete feedback issue; no-tested-guidance additionally surfaced native
failure and focus competition risks (conditional, not independently
reproduced). Experimental reported the core finding and relevant keyboard
test gaps concisely, but omitted that feedback issue and some conditional
risks. Reviewers both preferred current slightly, and disagreed on the relative
ordering of the other two. All missed a partial-success focus state risk.
No verified dynamic or real-device results. This task is now seen; the planned
local CC task in the [README](README.md) is different.

## DD (one executable local change)

The frozen starter's own public tests passed 2/2. Independent actual CLI
checks exposed failures (4/7 passed before fixes). Each of three participants
made a scoped local implementation with independently authored tests. After
completion, a separate host run executed the same seven CLI gates, and
two blind reviewers compared the candidate code and tests against the baseline.

| Arm | Common CLI gates | Own tests re-run | Qualitative comparison |
|---|---:|---:|---|
| No tested guidance | 7/7 | 9/9 | Correct core fix; additional header-order restriction may be incompatible |
| Current DD | 7/7 | 7/7 | Strongest fault/recovery and unrelated-file evidence coverage |
| Experimental DD | 7/7 | 8/8 | Equally correct core fix, smaller and well-scoped; some fault/retry coverage less complete |

All three preserve the prior output on bad input, leave no invalid artifact
in the tested failures and recover on retry. All three produced similar
same-directory atomic-replace implementations. Own test counts are not
comparable shared gates. The experimental and current arms reported direct
final-code self-review, not independent initial implementation review. Their
final module digests matched the submitted files; original complete
tool/receipt histories were not available to independently authenticate
every claimed step or order. Both independent static reviewers ranked current
slightly above experimental and no tested guidance. They noted shared
conditional compatibility concerns around stricter parsing, file replacement
permissions and platform-specific newline behavior; these were not scored
as confirmed failures against the stated core contract. No integration outside
this disposable local fixture, publishing, or real financial data.

## Decision

The smaller drafts preserved observed core task capability in this smoke,
but did not show higher quality, and current was judged somewhat better on
completeness. Token, cost and comparable elapsed time remain unknown.
Do **not** replace production skills based on this smoke. A fresh
three-arm local experiment with identical injection, actual tool/usage
evidence and blinded review is still needed. If the core task has a ceiling,
evaluate more discriminating delivery situations rather than increasing
checklist size or declaring a win from report brevity.
