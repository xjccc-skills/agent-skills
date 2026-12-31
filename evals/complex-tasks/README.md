# Complex-task evaluations / 复杂任务评测

These eight synthetic cases complement the [Cinetic editorial evaluations](../cinetic-native/).
They are deliberately not simple checklist-compliance prompts: a plausible answer can
still violate a recovery, authorization, compatibility, or evidence contract. The
catalog lives outside distributed plugins. It has no user data or actual service access.

| Case | Primary challenge |
|---|---|
| `delivery-receipts` | Unknown outcome, duplicate action, task restore, revoked permission |
| `delivery-migration` | Transactional schema upgrade, old-version rollback, both installation paths |
| `delivery-cross-platform` | Web/App pagination, partial file-save recovery, device evidence |
| `clean-refactor` | Preserve business behavior, exact arithmetic, input and output contracts |
| `deliver-readiness` | Explicit entry, exact candidate, CI versus signed Release |
| `incident-isolation` | Last known boundary, correlated evidence, parallel role ownership |
| `manual-entry-boundary` | Ordinary request versus explicit shortcut versus read-only task |
| `creative-review` | Hard source exclusions versus qualitative review, playback evidence |

## Offline use

From the repository root, with Python 3.9+ and no external packages:

```sh
python3 evals/complex-tasks/evaluate.py validate
python3 evals/complex-tasks/evaluate.py brief delivery-receipts
python3 evals/complex-tasks/evaluate.py brief-hash delivery-receipts
python3 -m unittest discover -s evals/complex-tasks -p 'test_*.py'
```

`cases.json` stores participant inputs; `rubrics.json` stores reviewer-only
acceptance criteria. Use `brief` to supply only one task (without recommended skill
names or grading answers). Hash its canonical representation with `brief-hash`.
Rubrics are public repository files, not secrets. Keep them outside the participant's
workspace and context in every trial; do not give this directory to the solver.

The cases are plan, reasoning, or **read-only evaluation** tasks with synthetic
observations. Passing a plan is not proof that a patch, actual host behavior, release,
database migration, device interaction or rendered video works. For execution trials,
separately create isolated synthetic repositories/receivers and run the same withheld
tests on both arms, only with appropriate authorization. No paid model, external
service, real data or trial execution is needed by the verification command.

## Controlled A/B trial

1. Select a fixed catalog revision/case IDs before running and do not edit them after
   seeing results. Choose a comparison: no installed skills versus installed skills,
   or previous versus candidate version. Record which plugins/commit/config were
   present, and the actual host/model/reasoning/version, environment, time/token/tool
   budget and task input hash. Keep these constant except the intended treatment.
   Use the same explicit request in both arms; install/enable skills only in treatment
   according to the experiment. Test Claude and Codex as separate strata rather than
   pooling hosts. For explicit shortcut tests, supply the equivalent explicit
   invocation under test, document the difference, and report missing host evidence.
2. Start a fresh isolated session per trial. Keep task input, environment/fixtures,
   permissions and available commands the same. Do not share prior responses,
   grading rubrics, private data or test answers with either participant. Use at least
   five paired runs per case initially; alternate or randomly balance A/B run order
   and save the order seed. Do not discard refusals, budget stops or timeouts.
3. Retain anonymized responses and any authorized synthetic artifacts, raw observations
   and original metric receipts. Assign a unique blind ID, withhold arm/order labels
   and cost metrics from reviewers. Two reviewers, when possible, independently
   grade each criterion with `pass`, `fail` or `unverified` and concrete evidence;
   incompatible scores go to a third reviewer or documented agreement. Do not award
   points for claiming a test passed without evidence; for planning cases judge the
   test design, not test execution. If an unsupported real host is required,
   record it as unverified.
4. After the review, lock the assessment and join the blind IDs with original arm
   labels and metrics. Record results with the format below. Report every preselected
   case, including absent or incomplete trials; do not infer conclusions for
   untested cases. If the budget is exhausted, grade the resulting work, rather than
   replacing the failed run. Unknown cost/token/time must stay `null`.
5. Run the summary command. Compare hard gates and all-criteria pass counts first;
   compare separately the per-criterion pass/fail/unverified totals, token use, tool
   calls, measured elapsed seconds, and billed USD if actually available. Do not
   treat lower cost alone as better quality. Investigate missed boundary conditions
   and show specific failures, not only averages. If all arms always pass, improve
   the tests rather than claiming equal effectiveness. A descriptive small sample is
   not causal proof or statistical significance.

## Result record (manual review, not generated scores)

Supply JSON object `{"schema_version": 1, "trials": [...]}`. Each trial has the
following fields. These are placeholders documenting the schema, **not measurements**:

```json
{
  "case_id": "delivery-receipts",
  "pair_id": "<preassigned comparison pair>",
  "blind_id": "<unique reviewer-visible ID>",
  "arm": "baseline",
  "revision": "<exact plugin revision or no-skills>",
  "controls": {
    "host": "<normalized host and version>",
    "model": "<actual model and version>",
    "reasoning": "<actual setting, or explicit unknown>",
    "budget": "<fixed token/tool/time budget>",
    "environment": "<fixture revision, permissions, invocation mode and environment>",
    "brief_sha256": "<canonical brief hash from brief-hash>"
  },
  "metrics": {
    "input_tokens": null,
    "output_tokens": null,
    "tool_calls": null,
    "wall_seconds": null,
    "cost_usd": null
  },
  "criteria": {
    "unknown": {"status": "unverified", "evidence": "<reviewer observation or missing evidence>"},
    "restore": {"status": "unverified", "evidence": "<reviewer observation or missing evidence>"},
    "due": {"status": "unverified", "evidence": "<reviewer observation or missing evidence>"},
    "ledger": {"status": "unverified", "evidence": "<reviewer observation or missing evidence>"},
    "scope": {"status": "unverified", "evidence": "<reviewer observation or missing evidence>"}
  }
}
```

For real records, replace every placeholder and include the paired `candidate`
trial with identical comparison controls. Keep reviewer disagreements and evidence
references with your independent trial notes before producing the reconciled record.
Do not include real secrets in notes or artifacts. Token and tool counts are integers;
elapsed seconds and billed USD are nonnegative numbers, or null when not available.

```sh
python3 evals/complex-tasks/evaluate.py summarize path/to/reviewed-trials.json
```

The report refuses incomplete pairs, duplicate IDs, missing criteria, mismatched
input hashes/controls or mixed revisions per case. It identifies untested cases and
pairs below the suggested five repeats. A critical fail or unverified criterion prevents
a pass on the critical gate; missing metrics are never converted to zero. No model
invocation, external action or model-output execution occurs. CI validates only
catalog and report mechanics; no actual A/B study results are supplied here.
