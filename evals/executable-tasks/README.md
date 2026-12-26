# Executable task evaluations

These five compact Python tasks extend the written [complex-task evaluations](../complex-tasks/). Each models a concrete regression without a real service, production data, installed host, device, or network request.

| Fixture | Contract exercised |
| --- | --- |
| `receipts` | Unknown receipt, restart, restore, re-authorization and duplicate suppression |
| `migration` | Synthetic SQLite upgrade, verified old-format backup, safe rollback |
| `pagination` | Multi-page save, retry/resume, cancellation, file identity and sharing fallback |
| `release-proof` | Exact candidate evidence, approval scope, publication and consumer proof |
| `draft-sync` | Account-safe cross-client drafts, per-operation results, stale response and concurrent edits |

Each case contains:

- `starter/README.md`: the synthetic contract and task.
- `starter/domain.py`: a starter implementation with intentional defects.
- `starter/test_public.py`: public tests that the starter already passes.
- `reviewer/reference.py`: a curated reference implementation.
- `reviewer/test_hidden.py`: reviewer-side regressions withheld from the solver.

“Hidden” means **not provided to the solver during the experiment**, not secret or encrypted. The source is public in this repository. These fixtures are not production components.

## Verify the benchmark itself

From the repository root, using Python 3.9+ and only the standard library:

```sh
python3 -B evals/executable-tasks/verify_fixtures.py
python3 -B -m unittest discover -s evals/executable-tasks -p 'test_*.py'
```

The first command copies each **fixed repository-authored** starter or reference into a fresh temporary directory and runs the suites against that named implementation. It requires public tests to pass on the starter; its hidden suite must have at least two distinct named assertion failures; the reference must pass both suites. The test IDs must be consistent across implementations, and zero tests, import/syntax/runtime errors, skipped tests, expected-failure markers, and timeouts are rejected. Its output records test counts and named intentional baseline failures. The second command verifies these harness rules with small synthetic examples.

The harness checks fixture validity only. It has no arbitrary solver-input or command option, never invokes a model, installs a skill, performs an external action, evaluates a real host/device, or executes code from an issue. It is not a security sandbox for untrusted Python.

## Run a local three-arm experiment

Start with the [Chinese local measurement guide](TELEMETRY.md) for copyable
commands that prepare one trial per arm, capture raw usage, and summarize
results. See the [registered protocol](PROTOCOL.md) for scope, balance,
isolation, frozen oracles and interpretation. A full once-per-case run is
15 trials; the 6-repeat balanced design uses 90 trials. Preparation and
collection do not run any model or generated code.

## General controlled experiment procedure

Follow the [existing evaluation protocol](../complex-tasks/README.md), keeping this executable experiment separate from the earlier planning-only benchmark:

1. Give each solver **only one case's `starter/` directory** in a fresh disposable workspace, with a fixed request to repair the given contract and equivalent permissions and budget. Keep this repository, both implementation references, the hidden tests and grading rubrics outside the participant workspace/context.
2. Fix model, revision, task and budget; change only the intended treatment (for example, no repository guide vs risk-routed guide). If comparing actual installed skills rather than text guidance, verify the selected host and invocation path independently. Record actual settings, not an assumed model. Repeat paired trials with shuffled order and preserve errors, refusals, and timeouts.
3. Only with explicit authorization, review each solution and arrange independent execution of its public and held-back tests in a separate disposable, confined environment with synthetic inputs, no credentials or network, and resource limits. Do not feed arbitrary generated code into this CI self-check; do not automatically execute untrusted outputs. Review the code before any permitted execution.
4. Preserve measured public/hidden test counts, named failures and evidence of what was actually run, plus blind review results, permission violations, actual costs, token counts and latency when available. Unknown values stay unknown. Distinguish fixture validity from solver performance and device/runtime acceptance.

The checked-in reference is an oracle for benchmark self-checks, not an observed solver result. A pass on these toy fixtures is evidence about the specified synthetic contracts, **not** actual application, OS, visual rendering, signing, or host compatibility. No new model comparison or quality improvement is claimed by adding these cases.
