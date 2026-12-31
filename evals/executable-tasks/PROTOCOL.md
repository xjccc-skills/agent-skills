# Controlled three-arm efficacy evaluation

## Question

Does loading the repository's full or shortened procedural skills improve **observably correct work per measured unit of usage**, rather than producing an impressive plan or more verbose answer?

The supplied preparation tool scopes the full and lean arms to the two coding-relevant guides (development-delivery and clean-code), including their bundled references at exact revisions. It does **not** measure installation of all twelve repository skills, automatic routing outside these coding tasks, or the Cinetic/creative workflow.

Treat the current 31/39 two-arm text study and 27/29 two-arm coding study as exploratory observations. The earlier three fixtures represent only three recovery/save mechanisms, and multiple hidden assertions in one task are correlated. Their aggregate scores are not 29 independent experiments. A repeat after clarifying a contract is a new task revision, not a replacement for the original run.

## Fix and register the study before solving

| Arm | Intended treatment |
| --- | --- |
| A | No repository skills enabled/discoverable for the participant |
| B | Full baseline at exact commit, previously `f96f8ffa` |
| C | Shortened candidate at exact commit, previously `c7cfc59e` |

Resolve and record full commit hashes and actual loaded content hashes. Common mandatory platform instructions remain identical in all arms. A text-prompt fallback is a separate experiment: call its three arms "no extra guide", "full guide text", "short guide text", not an installed-skill experiment.

Freeze the case and patch request bytes, starter files and both test suites before the first run. Record SHA-256 of the contract, starter files, hidden suite, reference and treatment instructions separately. Never expose the reviewer directory, rubrics, reference implementation, old answers, or expected failure identities to participants. The preparation tool records a combined starter bundle hash and an oracle bundle hash that includes the public tests and reviewer reference/hidden tests. It also records the five individual SHA-256 digests (contract, starter code, public test, hidden test and reference implementation) per case in reviewer-only `preparation.json`; the version change below therefore intentionally changes the oracle digest. The required `reviewer-hard-gates.json` file has its own digest (`reviewer_hard_gates_sha256`) in that manifest, because a change to serious-error grading changes the measurement. Never put the manifest or the gate list into a solver workspace. Before scoring, the reviewer must independently compare the current frozen source files' SHA-256 against each expected value (using a local checksum tool or the command below), reject a changed oracle, and run only authorized, reviewed solutions against the frozen tests.

For an actual installation study, check host version, model and reasoning settings, plugin inventory, effective skill discovery and evidence of invocation/loading independently. Document whether full skill bodies or only metadata are present, and exactly what content the host loaded. Do not assume availability implies activation. Do not remove/alter common mandatory instructions or access restrictions. Use a sanctioned host, clean isolated participant workspace, fresh conversation, same tools/sandbox, no private or production data, no real external actions. If a host cannot isolate reviewers or credentials, record that limit and downgrade the experiment's claim instead of bypassing it. Merely instructing a model not to open reviewer files does not establish filesystem isolation.

Keep each case/contract, model/revision, reasoning budget, wall/time/tool limits, task prompt, sandbox, environment, external access and grading procedure constant across the three arms. Treat each independent case × repeat × three-arm block as the paired unit of analysis. Do not evaluate one arm with a more capable model, more time or better fixture access.

## Preparation and collection

Use Python 3.9+ and a Git version supporting `git rev-parse --end-of-options`. See the local [telemetry walkthrough](TELEMETRY.md). The preparation script prepares only fresh, non-existing output directories outside the Git repository; reads the two selected skill directories from exact Git commits rather than an edited working tree; writes a separate plan with deterministic trial IDs and hashes; and copies only public starter inputs and assigned guide bundle into working directories. Default text mode copies `guides/`; optional project-skills mode writes `.agents/skills/` only inside each trial, not the user's global skill directory. The latter is a setup mechanism, not proof of discovery or loading. The plan and receipt templates are outside the individual working directories; keep that boundary physically confined when running each trial. The script starts no model, pays no fees, and runs no submitted code. A trial ID is only a deterministic receipt identifier; it is not cryptographic anonymity, reviewer blinding, or an access-control boundary. Provide graders only the reviewed artifacts and test evidence, not the arm mapping, paths that reveal the treatment, or this preparation manifest. Non-Codex hosts can use the preparation layout with independent original host receipts, but must not pass their traces to the Codex-specific parser or call its counts comparable native telemetry.

To verify reviewer-only frozen files from the repository root, with the study
directory set to the previously prepared output directory:

```sh
python3 -B - /path/to/study/preparation.json evals/executable-tasks <<'PY'
import hashlib, json, pathlib, sys
manifest = json.loads(pathlib.Path(sys.argv[1]).read_text())
fixtures = pathlib.Path(sys.argv[2])
for case, files in manifest["case_file_sha256"].items():
    for name, expected in files.items():
        observed = hashlib.sha256((fixtures / case / name).read_bytes()).hexdigest()
        if observed != expected:
            raise SystemExit(f"Frozen file mismatch: {case}/{name}")
observed = hashlib.sha256((fixtures / "reviewer-hard-gates.json").read_bytes()).hexdigest()
if observed != manifest["reviewer_hard_gates_sha256"]:
    raise SystemExit("Frozen hard-gate definitions mismatch")
print("Frozen case files and gate definitions verified")
PY
```

The preparation manifest must itself be retained unchanged in the reviewer-only
record. It is a checksum record, not a trusted signature.

## Scale and order

- Feasibility smoke: 1 complete block (3 solver calls). It verifies the procedure, not superiority.
- Exploratory coding replication: all 5 executable cases once per arm (15 calls). Report each case and mark any missing arm. Case-specific effects matter more than a pooled assertion percentage.
- Confirmatory starting design: all 5 cases × 6 independently initialized repeats × 3 arms = 90 solver calls. Assign the six permutations ABC, ACB, BAC, BCA, CAB, CBA once per case (shuffle blocks with a stored seed). This balances first/second/third ordering and separates order effects from treatment. Larger or fewer cases need a different predeclared design; don't represent a smaller pilot as this sample.
- Specify a practically meaningful quality/cost difference before seeing results (e.g. 10 percentage points in hard-gate success and 15% token reduction). Use pilot block-to-block variability for a later sample-size/power calculation; 90 calls are not a guarantee of statistical power. Treat case-level heterogeneity explicitly; with only 5 distinct cases, generalization is limited.
- Predeclare total quota/cost and stop conditions. Keep failed runs, refusals, timeouts, partial work, usage omissions and host outages visible; do not silently replace them. If a protocol flaw invalidates a block, preserve its record and run the corrected revision separately.

## Metrics and receipts

The primary unit is an independently solved case, not an individual assertion. Grade exact frozen artifacts in a separate permitted disposable reviewer environment after checking the proposed code, using trusted tests and synthetic inputs. Do not run untrusted generated code automatically or use the existing curated-fixture self-check as a sandbox. Public/hidden test files are reviewer-controlled, not accepted from solver edits.

For every attempt, preserve anonymous ID, case, repeat, order, arm and treatment revision, hashes, host/model/reasoning/budget evidence, raw result, patch or output hashes, exact public/hidden test names and outcome, named regressions, errors/skips/timeouts, blind reviews and disagreement resolution. An unverified hard gate is not a pass.

Primary quality scores, reported separately: fraction of case-attempts meeting every case-specific hard gate, and fraction passing all public and hidden assertions. Secondary scores: per-case passed/total public and hidden assertions, critical error count, fail/unverified rates, and independent review outcomes. No credit for saying a test succeeded without a receipt. Separate feasibility, quality and cost outcomes.

Retain the original machine-readable host response/usage record for the **whole attempt**, including all turns and reviewer/subagent usage attributable to the treatment if observable. If only solver usage is exposed, label it "single-solver usage"; never contrast it with a different arm's solver+reviewer totals.

At minimum record:
- host-reported input, cached-input, output and reasoning tokens (one or more fields may be `null`);
- token metric provider/schema, whether caching/overlap is included and whether counts are billed, reported, or estimates;
- measured start/end elapsed seconds for the same attempt scope, actual tool call count and separate per-tool totals if visible;
- actual billed USD if available, otherwise `null`; subscription allowance consumed is not a monetary charge; never guess using public list prices;
- exit state (completed/refusal/error/timeout/aborted), telemetry completeness, and isolation/load evidence.

Never convert a missing metric to zero, characters or bytes to token counts, or a model price estimate to billed cost. Input and cached-input fields can overlap; don't sum cached tokens twice. Record a host's exact accounting rather than deriving "reasoning" by subtracting. Store extra fields in a versioned telemetry sidecar keyed by trial ID; v1 catalog summary only accepts its fixed fields. Do not add unrecognized fields directly to v1 records.

## Analysis and decision

Blind reviewers to labels, order, cost, and prior answers. Lock results before revealing allocation. Report, per arm, hard-gate and all-tests-pass rates, raw public/hidden totals and named failures, medians and ranges of observed usage/latency, and metric coverage (complete/total trials). Compare paired within-case deltas rather than only pooled averages; preserve cases where one wins and another loses. Report a confidence interval only with an explicit estimator and appropriate paired/cluster unit. Label reports too sparse or confounded for inference as descriptive.

Do not infer equal quality from identical point estimates or full marks. If every arm reaches the ceiling, expand the task difficulty. If shortened skills keep quality and critical regressions within the predeclared non-inferiority margin while reducing *measured* usage, that supports reducing routine skill instructions. If not, retain effective risk-specific guidance and investigate which gates improve. If actual token telemetry is missing, no token-saving claim is established.

## Added tests

Both fixtures below fit the current curated fixture harness directory convention. They are new task contracts rather than additional copies of earlier cases.

- release-proof: stage/identity, arrival ordering, latest observation, unknown and stale evidence, revalidation.
- draft-sync: local window/account scope, operation identities/receipts, partial saves, optimistic revision conflicts, invalid/stale sessions and mutation immunity.

The three earlier fixtures have 7 public and 22 hidden tests (29 total). These additions bring the frozen five-case catalog to 13 public and 47 hidden tests (60 total). The reviewer holds all hard-gate assignments. Do not copy reviewer files into the participant workspace. Run reference self-check offline before starting the experiment; a self-check measures benchmark validity, not agent performance.

### Version note

The draft-sync pilot v1 used the original curated reference. Independent review
found that its numeric session identifiers permitted equal-valued values of a different
type; reference v2 rejects such values. The public contract leaves the session identifier's
representation opaque, so the numeric-specific independent reference check is deliberately
not a scorer test. Neither the starter, public tests nor thirteen hidden assertions was
changed. Retain the original pilot's raw results and v1 oracle hash. The new curated
reference has a different digest; every subsequent study records its actual oracle hash.
The corrected v2 reference passes all existing tests and a separate reference-only check. The expanded local v2 catalog freezes 34 serious-error gate definitions across the five cases. This is a different grading catalog from the pilot's separate frozen 18-item gate definition; never pool gate rates or relabel pilot performance under the v2 rubric. Preserve and hash the appropriate catalog for each study before solving.
