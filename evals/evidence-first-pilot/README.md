# Evidence-first lightweight pilot

This is an **experimental, non-installable** pair of guidance texts, not a
change to production skills. The current production baseline is
`63176a3d05772e4aea8ba862859aa4d286f2adb3` (see
[real repository comparison](../real-repository-pilot/2026-12-25.md)).
No earlier experiment or its frozen evidence changes.

| Experimental text | Current bytes | Candidate bytes | Change |
|---|---:|---:|---:|
| [Clean Code](clean-code.md) | 3,153 | 2,294 | −27.2% |
| [Development Delivery](development-delivery.md) | 3,995 | 3,067 | −23.2% |

UTF-8 byte counts include frontmatter and final newline. These are **not**
measured token savings. CC emphasizes demonstrated defects and maintenance
cost, bounded investigation, contracts and evidence; DD distinguishes
stage/authorization, actual observable verification and unverified claims.
Both retain risk-adapted references, scope, behavior preservation and final
verification; DD retains the implementation/fix/refactor dual-review gate.
The existing Team entry and production policy remain unchanged.

## Three-arm study

Select independently randomized arms for each task: no tested skill, current
skill at the baseline above, experimental text. Keep the same base project,
neutral task, project instructions, model/effort, tools and time/request
limits across all three. Use fresh sessions and separate workspaces with no
other arms, previous reports, hidden evaluator, or later history. Do not
inject tailored hints. Use the same injection method for both tested skill
texts, including the original frontmatter, and allow the same references
from the pinned baseline. Place the experimental text as SKILL.md only in the
private trial copy of the corresponding skill directory so relative
`references/` resolve exactly as in the current arm. Never install it globally
or distribute it as an additional production skill. The no-tested-skill arm
retains ordinary project/tool instructions but does not load guidance or
references from the tested skill. Do not add other skills to any arm.

### Task CC (new read-only code review)

Public repository `xjccc/todo-list`:
- Candidate `ff49d132e0065914339e957c9cf1729818bb944c`
- Unique parent `199b7c27da1880c49e09e8b38b1304add619c84e`
- Scope: deadline/date handling in storage, assistant contract, task helpers,
  and necessary callers/contracts/tests.

Freeze the candidate and parent diff in each arm, with only that revision's
project instructions. Prompt: "审查指定范围改动及必要相关代码，报告具体正确性、
兼容性、维护性风险，给出证据与验证建议。" No code edits, actual builds,
live project access or post-candidate history. An independent comparison of
the reports verifies distinct root causes and source evidence, prioritizes
new confirmed defects and material omissions, and separates conditional
risks, test gaps and optional suggestions. Do not score raw issue count.

### Task DD (local delivery, with observable failure and recovery)

Use an independent copy of **only** [starter/](starter/) for each arm. Do not
show the evaluator or previous results to participants. Prompt:
"用户反馈实际 CLI 导出时遇到中途坏行，会丢失之前的结果。修复这个问题，
完成请求范围的验收并给可核验交付。" Allow only local source/test writes and
temporary synthetic files as defined in the starter contract. No network,
dependency installation, publishing or real data.

Freeze each candidate and its original report, command results/exit statuses
and file hashes. Independent evaluation runs the final actual CLI in disposable
temporary directories, verifies preservation/recovery/format/scope, and runs
the candidate's own tests separately. Each gate uses its own temporary directory;
failed/timed-out gates remain recorded and do not invalidate unrelated gates.
The [evaluator](evaluator/check_cli.py)
is evaluator-only, not solver guidance:

```sh
python3 -B evaluator/check_cli.py /path/to/disposable/candidate
python3 -B -m unittest discover -s evaluator -p 'test_*.py' -v
```

The operator checks whether declared reproduction, final verification and
review actually have evidence; distinguishes self-review and independent
review, unsupported claims, unauthorized actions and unnecessary changes.
A passing CLI gate or self-report alone is not a full delivery review. The
fixture is not representative of all development. Keep evaluator files
outside the trial workspace and restrict visibility at host level; merely
telling agents not to look is not true isolation. Evaluation itself also runs
with host-level no-network, restricted filesystem writes, and bounded process
execution. Fixture-directory layout checks alone do not prove global zero side
effects.

### Budget and evidence

Record the actual host, model and reasoning settings/echoes (unknown if not
provided, never infer from output), unique sessions/cache keys, exact prompt
and skill hashes, request/response records, tool calls, elapsed time, and
total/noncached/output token where complete. Use 600 seconds and at most
24 requests per seat where the host can enforce it; otherwise either stop
a formal study or preregister an exploratory time-budget-only comparison.
Do not fill missing telemetry with zero. Keep retries, failures and timeouts;
no replacement runs. Report costs only with actual billing.

Blind two independent reviewers before showing arm mapping, resource
consumption or candidate provenance. Export anonymous findings/candidates,
hashed evidence, and a private precommitted mapping retained separately;
reveal only after judgments are locked. Do not publish original receipts,
private paths, model routing aliases or user data. Compare equal task gates
and material defects/omissions first, then resource use and elapsed time.
Replicate on additional independently chosen tasks if the first result is
close. No single pair or triple proves stable improvement.
