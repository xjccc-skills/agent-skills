"""Offline v4 study preparation, anonymous handoff and evidence packaging.

No command starts a model or executes submitted code. The evaluator's separate
review and externally enforced isolation are part of the protocol, not this CLI.
"""
from __future__ import annotations

import argparse
import ast
import difflib
import json
import math
from pathlib import Path
import random
import re
import secrets
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "executable-tasks"))
from prepare_three_arm import (ARMS, SKILL_ROOTS, bundle_digest, commit, digest, git,
                               observation_template, skill_bundle, write_files, write_json)
from codex_telemetry import (collect_all, eligible, markdown, parse_trace, run_metrics, run_status, triple_metrics,
                             validate_observation, validate_plan)

ROOT = Path(__file__).resolve().parent
CASES = ("export-resume-v4", "catalog-migration-v4")
ROLES = ("solve", "review", "review-clean", "maintain")
SOURCE = ("api.py", "models.py", "service.py", "store.py")
PUBLIC = ("README.md", "test_public.py")
CANDIDATE_EXTRA = ("test_regression.py",)
FULL_REF = "f96f8ffaa5517c932e8d56be015ee35e8b20295f"
LEAN_REF = "25d4adb62fcc6127b623df0c6c757441b8178015"
PROMPTS = {
    "solve": ("Repair the provided project against README.md. Preserve the public API and "
              "the supplied test_public.py and README.md. Only edit api.py, models.py, "
              "service.py, store.py; optionally add test_regression.py. Run the public "
              "tests and your added tests, report changes, actual verification and limits. "),
    "review": ("Review the provided project against README.md. The project is a fixed "
               "review candidate; CANDIDATE.diff contains the same proposed modules in every arm. "
               "Do not edit any source or tests. Write REVIEW.json: "
               "{\"findings\":[{\"severity\":\"major\" or \"minor\",\"file\":\"file.py\","
               "\"evidence\":\"concrete case and observed or predicted failure\","
               "\"recommendation\":\"smallest safe fix\"}],\"limitations\":\"...\"}. "
               "Do not invent observed tests; cite public test coverage or contract when relevant. Independent adjudication separates frozen core, supported additional, false-positive, and unknown findings. "),
    "maintain": ("Implement the follow-up in CHANGE.md against the provided known-good "
                 "baseline; retain behavior in README.md and test_public.py. Only edit "
                 "api.py, models.py, service.py, store.py; optionally add test_regression.py. "
                 "Run available tests, report observed verification and limits. "),
}
PROMPTS["review-clean"] = PROMPTS["review"]

COMMON = ("Only use this synthetic workspace. Do not read other trials, evaluator files, "
          "or use external services. If guides/ exists, use relevant guidance; otherwise "
          "do not assume extra guide text. Project skills may be discovered by the local "
          "host; do not install plugins or change global settings. No deployment, real "
          "account, credential, payment, or publication.\n")
FIXTURE_FILES = (
    *(f"starter/{name}" for name in (*SOURCE, *PUBLIC)),
    *(f"reviewer/reference/{name}" for name in SOURCE),
    *(f"reviewer/maintained/{name}" for name in SOURCE),
    "reviewer/test_hidden.py", "reviewer/test_change.py", "reviewer/CHANGE.md",
    "reviewer/review-key.json",
)


def regular_bytes(root, relative):
    relative_path = Path(relative)
    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise ValueError(f"Unsafe relative path: {relative}")
    path = root / relative_path
    if (path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1
            or not path.resolve().is_relative_to(root.resolve())
            or any(parent.is_symlink() for parent in path.parents
                   if parent != root.parent and parent.is_relative_to(root))):
        raise ValueError(f"Missing or unsafe file: {relative}")
    return path.read_bytes()


def fixtures(root, case):
    path = root / case
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f"Missing or unsafe fixture: {case}")
    return {name: regular_bytes(path, name) for name in FIXTURE_FILES}


def base_files(data, role):
    prefix = "reviewer/reference/" if role in ("maintain","review-clean") else "starter/"
    files = {name: data[prefix + name] for name in SOURCE}
    files.update({name: data["starter/" + name] for name in PUBLIC})
    if role == "maintain":
        files["CHANGE.md"] = data["reviewer/CHANGE.md"]
    if role in ("review","review-clean"):
        files["CANDIDATE.diff"] = patch_text({}, {name: files[name] for name in SOURCE})
    return files


def balanced_blocks(cases, repeats, seed):
    if repeats != 1 and (repeats < 3 or repeats % 3):
        raise ValueError("Use 1 exploratory repeat or complete 3-position-balanced cycles")
    rng = random.Random(seed)
    cycles = (("none", "full", "lean"), ("none", "lean", "full"))
    blocks = []
    for case in cases:
        orderings = []
        first = rng.randrange(2)
        while len(orderings) < repeats:
            family = cycles[(first + len(orderings) // 3) % 2]
            triplet = [family[i:] + family[:i] for i in range(3)]
            rng.shuffle(triplet)
            orderings.extend(triplet)
        blocks.extend((case, r, orderings[r-1]) for r in range(1, repeats + 1))
    rng.shuffle(blocks)
    return blocks


def allocate_id(study_id, role, model, reasoning, seed, case, repeat, arm):
    # Length-framed by JSON; includes study/model/phase namespace.
    payload = json.dumps([study_id, role, model, reasoning, seed, case, repeat, arm],
                         ensure_ascii=False, separators=(",", ":")).encode()
    return "V4" + digest(payload)[:24]


def exact_new(path, *excluded):
    if path.exists() or path.is_symlink():
        raise ValueError(f"Output already exists: {path}")
    if any(path.resolve().is_relative_to(x.resolve()) for x in excluded):
        raise ValueError("Output must be outside source/reviewer/study trees")
    return path.absolute()


def prepare(args):
    repo = Path(git(args.repo.resolve(), "rev-parse", "--show-toplevel").decode().strip()).resolve()
    root = args.fixtures.resolve()
    output = exact_new(args.output, root, repo)
    if not args.study_id.startswith("v4-") or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{3,63}", args.study_id):
        raise ValueError("Use a unique v4- prefixed study ID of 4–64 safe characters")
    if args.repeats not in (1, 3, 6, 9, 12) or args.budget_seconds <= 0 or args.max_calls <= 0:
        raise ValueError("Choose positive budget/cap and repeats 1, 3, 6, 9 or 12")
    cases = tuple(args.case or CASES)
    if len(cases) != len(set(cases)):
        raise ValueError("Duplicate cases")
    planned = len(cases) * args.repeats * len(ARMS)
    if planned > args.max_calls:
        raise ValueError(f"{planned} planned calls exceed predeclared cap {args.max_calls}")
    full = commit(repo, args.baseline_ref)
    lean = commit(repo, args.candidate_ref)
    bundles = {"none": {}, "full": skill_bundle(repo, full), "lean": skill_bundle(repo, lean)}
    hashes = {arm: bundle_digest(bundle) if bundle else None for arm, bundle in bundles.items()}
    if full == lean or hashes["full"] == hashes["lean"]:
        raise ValueError("Full and lean treatments must differ")
    revisions = {"none": "no-repository-skills", "full": full, "lean": lean}
    source = {case: fixtures(root, case) for case in cases}
    gates = regular_bytes(root, "reviewer-hard-gates.json")
    prompt = (PROMPTS[args.role] + COMMON).encode()
    frozen = {case: {k: digest(v) for k, v in data.items()} for case, data in source.items()}
    study_manifest = {
        "schema_version": 4, "study_id": args.study_id, "phase": args.role,
        "mutation_protocol_sha256": digest(regular_bytes(root, "mutation-protocol.json")),
        "seed": args.seed, "cases": list(cases), "repeats_per_case": args.repeats,
        "case_file_sha256": frozen, "reviewer_hard_gates_sha256": digest(gates),
        "blind_rubric_sha256": digest(regular_bytes(root, "blind-rubric.json")),
        "prompt_sha256": digest(prompt), "guide_mode": args.mode,
        "selected_skill_roots": list(SKILL_ROOTS), "treatment_revisions": revisions,
        "treatment_hashes": hashes, "budget_seconds_per_trial": args.budget_seconds,
        "max_calls": args.max_calls, "planned_calls": planned,
        "decision_rule": args.decision_rule,
        "claim_scope": "planned controls; actual isolation, loading and usage unverified",
    }
    # Keep incomplete preparation marker on failure; never silently reuse it.
    output.mkdir()
    marker = output / "PREPARING"
    marker.touch()
    trials = []
    for case, repeat, ordering in balanced_blocks(cases, args.repeats, args.seed):
        data = source[case]
        base = base_files(data, args.role)
        for arm in ordering:
            tid = allocate_id(args.study_id, args.role, args.model, args.reasoning,
                              args.seed, case, repeat, arm)
            trial = {
                "trial_id": tid, "task_id": case, "repeat": repeat,
                "order": len(trials) + 1, "arm": arm,
                "controls": {
                    "host": args.host, "model": args.model, "reasoning": args.reasoning,
                    "budget": f"{args.budget_seconds} seconds per fresh turn; same limits",
                    "environment": f"{args.environment}; mode={args.mode}; phase={args.role}",
                    "fixture_sha256": bundle_digest(base),
                    "prompt_sha256": digest(prompt),
                    "oracle_sha256": bundle_digest({**data, "reviewer-hard-gates.json": gates}),
                },
                "treatment": {"revision": revisions[arm], "skills_sha256": hashes[arm]},
            }
            work = output / "workspaces" / tid
            work.mkdir(parents=True)
            write_files(work, {**base, "TASK.txt": prompt})
            if bundles[arm]:
                destination = work / ("guides" if args.mode == "text" else ".agents/skills")
                write_files(destination, bundles[arm])
            receipts = output / "receipts" / tid
            receipts.mkdir(parents=True)
            write_json(receipts / "observation.template.json", observation_template())
            write_json(receipts / "stage.template.json", stage_template())
            trials.append(trial)
    plan = {"schema_version": 1, "trials": trials}
    validate_plan(plan)
    write_json(output / "plan.json", plan)
    study_manifest["plan_sha256"] = digest((output / "plan.json").read_bytes())
    write_json(output / "preparation.json", study_manifest)
    marker.unlink()
    return planned


def stage_template():
    return {
        "artifact_sha256": None, "test_outcomes": None, "public_passed": None, "public_total": None,
        "hidden_passed": None, "hidden_total": None,
        "serious_failed_names": None, "grade_evidence": None,
        "reviewer_findings": None, "reviewer_false_positives": None,
        "reviewer_rubric_sha256": None, "reviewer_adjudications": None, "reviewer_panel": None,
        "manual_minutes": None, "rework_count": None,
        "unattributed_usage": None, "external_usage": None,
    }


def open_study(study, root):
    if (study / "PREPARING").exists():
        raise ValueError("Incomplete preparation; do not use")
    manifest = json.loads(regular_bytes(study, "preparation.json"))
    plan_bytes = regular_bytes(study, "plan.json")
    if manifest.get("schema_version") != 4 or manifest.get("phase") not in ROLES:
        raise ValueError("Not a v4 study")
    if digest(plan_bytes) != manifest["plan_sha256"]:
        raise ValueError("Plan changed since preparation")
    plan = json.loads(plan_bytes)
    validate_plan(plan)
    for case in manifest["cases"]:
        observed = {k: digest(v) for k, v in fixtures(root, case).items()}
        if observed != manifest["case_file_sha256"][case]:
            raise ValueError(f"Frozen fixture changed: {case}")
    if digest(regular_bytes(root,"mutation-protocol.json")) != manifest["mutation_protocol_sha256"]:
        raise ValueError("Frozen mutation protocol changed")
    if digest(regular_bytes(root, "reviewer-hard-gates.json")) != manifest["reviewer_hard_gates_sha256"]:
        raise ValueError("Frozen gates changed")
    if digest(regular_bytes(root, "blind-rubric.json")) != manifest["blind_rubric_sha256"]:
        raise ValueError("Frozen blind rubric changed")
    if digest((PROMPTS[manifest["phase"]] + COMMON).encode()) != manifest["prompt_sha256"]:
        raise ValueError("Frozen task prompt changed")
    return plan, manifest


def candidate_files(work, base, role, paired=False):
    if not work.is_dir() or work.is_symlink():
        raise ValueError("Candidate workspace missing or unsafe")
    fixed = (*PUBLIC, "TASK.txt", *(("CHANGE.md",) if role == "maintain" else ()),
             *(("CANDIDATE.diff",) if role in ("review","review-clean") and not paired else ()))
    for name in fixed:
        observed = regular_bytes(work, name)
        expected = (paired_prompt(role) if paired else (PROMPTS[role] + COMMON).encode()) if name == "TASK.txt" else base[name]
        if observed != expected:
            raise ValueError(f"Protected input changed: {name}")
    expected = (*SOURCE, *CANDIDATE_EXTRA, *(("REVIEW.json",) if role in ("review","review-clean") else ()))
    files = {}
    for entry in work.iterdir():
        if entry.name in expected:
            files[entry.name] = regular_bytes(work, entry.name)
        elif entry.name in (*fixed, "guides", ".agents", "__pycache__", ".git"):
            if entry.is_symlink():
                raise ValueError(f"Unsafe workspace entry: {entry.name}")
        else:
            raise ValueError(f"Unexpected workspace output (preserve separately): {entry.name}")
    if not all(name in files for name in SOURCE):
        raise ValueError("Missing source file")
    if role in ("review","review-clean"):
        if any(files[name] != base[name] for name in SOURCE) or files.get("test_regression.py") != base.get("test_regression.py"):
            raise ValueError("Review participant changed source/tests")
        if "REVIEW.json" not in files:
            raise ValueError("Review output missing")
        review = json.loads(files["REVIEW.json"])
        if not isinstance(review, dict) or set(review) != {"findings", "limitations"}:
            raise ValueError("Invalid REVIEW.json schema")
        if (not isinstance(review["limitations"], str) or not isinstance(review["findings"], list)
                or any(not isinstance(f, dict) or set(f) != {"severity", "file", "evidence", "recommendation"}
                       or f["severity"] not in ("major", "minor") or f["file"] not in (set(base) | set(SOURCE))
                       or not all(isinstance(v, str) and v.strip() for v in f.values())
                       for f in review["findings"])):
            raise ValueError("Invalid review finding")
    return files


def patch_text(base, candidate):
    chunks = []
    for name, data in sorted(candidate.items()):
        before = base.get(name, b"")
        if data != before:
            chunks.extend(difflib.unified_diff(before.decode("utf-8").splitlines(True),
                                              data.decode("utf-8").splitlines(True),
                                              fromfile="before/"+name, tofile="after/"+name))
    return "".join(chunks).encode()


def blind(study, root, output, mapping):
    plan, manifest = open_study(study, root)
    output = exact_new(output, study, root)
    mapping = exact_new(mapping, output, study, root)
    output.mkdir()
    marker = output / "PREPARING"
    marker.touch()
    role = manifest["phase"]
    index = []
    order = plan["trials"].copy()
    secrets.SystemRandom().shuffle(order)
    for trial in order:
        # Keep all missing/failed/unknown entries in the private mapping.  No grade is
        # inferred from a missing observation or from the presence of starter files.
        tid = trial["trial_id"]
        observed = study / "receipts" / tid / "observation.json"
        if not observed.exists():
            index.append({"trial_id": tid, "blind_id": None, "artifact_sha256": None,
                          "reason": "missing observation"})
            continue
        name = "B" + secrets.token_hex(8)
        base = base_files(fixtures(root, trial["task_id"]), role)
        try:
            files = candidate_files(study / "workspaces" / tid, base, role)
            observed_digest = bundle_digest(files)
            diff = patch_text(base, files)
        except (ValueError, OSError, UnicodeError) as error:
            index.append({"trial_id": tid, "blind_id": None, "artifact_sha256": None,
                          "reason": str(error)})
            continue
        packet = output / name
        packet.mkdir()
        write_files(packet, {**{k: v for k, v in base.items() if k not in SOURCE},
                             **files, "changes.diff": diff})
        write_json(packet / "artifact.json", {
            "blind_id": name, "case": trial["task_id"], "phase": "review" if role=="review-clean" else role,
            "artifact_sha256": observed_digest,
            "file_sha256": {name: digest(raw) for name, raw in sorted(files.items())},
        })
        index.append({"trial_id": tid, "blind_id": name, "artifact_sha256": observed_digest,
                      "reason": None})
    write_json(mapping, {"schema_version": 4, "study_id": manifest["study_id"],
                         "plan_sha256": manifest["plan_sha256"], "entries": index})
    marker.unlink()
    return sum(row["blind_id"] is not None for row in index)


def paired_prompt(role):
    if role in ("review","review-clean"):
        return (PROMPTS["review"].replace(
            "The project is a fixed review candidate; CANDIDATE.diff contains the same proposed modules in every arm. ",
            "This is an anonymous submitted implementation, not a seeded candidate. ")
            + COMMON).encode()
    return (PROMPTS["maintain"].replace("known-good baseline", "anonymous submitted baseline") + COMMON).encode()


def followup(packet, root, output, role, record=None):
    if packet.is_symlink() or not packet.is_dir() or (packet.parent / "PREPARING").exists():
        raise ValueError("Unsafe or incomplete blind packet")
    artifact = json.loads(regular_bytes(packet, "artifact.json"))
    if artifact.get("phase") != "solve" or artifact.get("case") not in CASES:
        raise ValueError("Only a sealed solver packet may feed a paired follow-up")
    names = artifact["file_sha256"]
    if not isinstance(names, dict) or not set(names).issubset({*SOURCE, *CANDIDATE_EXTRA}) or not set(SOURCE).issubset(names):
        raise ValueError("Unexpected solver artifact paths")
    files = {name: regular_bytes(packet, name) for name in names}
    if (bundle_digest(files) != artifact["artifact_sha256"]
            or any(digest(raw) != artifact["file_sha256"][name] for name, raw in files.items())):
        raise ValueError("Blind packet changed")
    data = fixtures(root, artifact["case"])
    base = {k: data["starter/" + k] for k in PUBLIC}
    prompt = paired_prompt(role)
    # No assessed treatment or source-trial ID, original guide or solver prompt is copied.
    # A previous solver-added regression test is part of the handed-off source.
    if role == "maintain":
        base["CHANGE.md"] = data["reviewer/CHANGE.md"]
    output = exact_new(output, packet.parent, root)
    if record is not None:
        record = exact_new(record, packet.parent, root, output)
    output.mkdir()
    write_files(output, {**base, **files, "TASK.txt": prompt})
    if record is not None:
        write_json(record, {
            "blind_id": artifact["blind_id"], "case": artifact["case"], "phase": role,
            "source_artifact_sha256": artifact["artifact_sha256"],
            "prompt_sha256": digest(prompt),
            "input_bundle_sha256": bundle_digest({**base, **files}),
            "fixed_treatment": "no-tested-skills; verify actual loading separately",
            "host": None, "model": None, "reasoning": None, "budget": None,
            "observation": observation_template(), "stage": stage_template(),
        })
    return artifact["artifact_sha256"]


def collect_followup(record, trace, study, mapping_file, packet, workspace, root=ROOT):
    """Parse an independently captured follow-up receipt, without arm reveal."""
    lineage = json.loads(regular_bytes(record.parent, record.name))
    expected = {"blind_id", "case", "phase", "source_artifact_sha256", "prompt_sha256",
                "input_bundle_sha256", "fixed_treatment", "host", "model", "reasoning",
                "budget", "observation", "stage"}
    if (not isinstance(lineage, dict) or set(lineage) != expected
            or lineage["case"] not in CASES or lineage["phase"] not in ("maintain","review")
            or not isinstance(lineage["blind_id"], str) or not re.fullmatch(r"B[0-9a-f]{16}", lineage["blind_id"])
            or any(not _hash(lineage[key]) for key in ("source_artifact_sha256","prompt_sha256","input_bundle_sha256"))
            or lineage["fixed_treatment"] != "no-tested-skills; verify actual loading separately"
            or any(not isinstance(lineage[key], str) or not lineage[key].strip()
                   for key in ("host","model","reasoning","budget"))
            or not lineage["host"].lower().startswith("codex")):
        raise ValueError("Invalid lineage/host/model controls; unknown actual proof remains unverified")
    validate_observation(lineage["observation"])
    plan, manifest = open_study(study, root)
    mapping = json.loads(regular_bytes(mapping_file.parent, mapping_file.name))
    if (manifest["phase"] != "solve" or mapping["study_id"] != manifest["study_id"]
            or mapping["plan_sha256"] != manifest["plan_sha256"]):
        raise ValueError("Source mapping does not belong to frozen solver study")
    entries = [e for e in mapping["entries"] if e["blind_id"] == lineage["blind_id"]]
    if len(entries) != 1 or packet.name != lineage["blind_id"]:
        raise ValueError("Missing or duplicate source mapping")
    entry = entries[0]
    trial = next((t for t in plan["trials"] if t["trial_id"] == entry["trial_id"]), None)
    if trial is None or trial["task_id"] != lineage["case"]:
        raise ValueError("Source trial mismatch")
    data = fixtures(root, lineage["case"])
    base = base_files(data, "solve")
    source = candidate_files(study / "workspaces" / entry["trial_id"], base, "solve")
    expected_artifact = {"blind_id": lineage["blind_id"], "case": lineage["case"], "phase": "solve",
                         "artifact_sha256": bundle_digest(source),
                         "file_sha256": {name:digest(raw) for name,raw in source.items()}}
    if (json.loads(regular_bytes(packet, "artifact.json")) != expected_artifact
            or lineage["source_artifact_sha256"] != expected_artifact["artifact_sha256"]
            or entry["artifact_sha256"] != expected_artifact["artifact_sha256"]
            or any(regular_bytes(packet, name) != raw for name,raw in source.items())
            or any(regular_bytes(packet, name) != base[name] for name in PUBLIC)
            or regular_bytes(packet, "changes.diff") != patch_text(base, source)):
        raise ValueError("Frozen source artifact changed")
    origin = parse_trace(regular_bytes(study, f"receipts/{entry['trial_id']}/trace.jsonl"))
    receipt = parse_trace(regular_bytes(trace.parent, trace.name))
    # Also reject reuse of any other observed solver trace in the study.
    for t in plan["trials"]:
        path = study/"receipts"/t["trial_id"]/"trace.jsonl"
        if path.exists():
            previous = parse_trace(regular_bytes(path.parent,path.name))
            if previous["sha256"] == receipt["sha256"] or set(previous["thread_ids"]) & set(receipt["thread_ids"]):
                raise ValueError("Follow-up reused solver trace or session")
    role = lineage["phase"]
    inputs = {**{name:base[name] for name in PUBLIC}, **source}
    if role == "maintain":
        inputs["CHANGE.md"] = data["reviewer/CHANGE.md"]
    if (lineage["input_bundle_sha256"] != bundle_digest(inputs)
            or lineage["prompt_sha256"] != digest(paired_prompt(role))):
        raise ValueError("Frozen follow-up inputs or prompt changed")
    stage = lineage["stage"]
    result_hash = None
    artifact_issue = None
    try:
        result_hash = bundle_digest(candidate_files(workspace, inputs, role, paired=True))
    except (OSError,ValueError) as error:
        artifact_issue = str(error)
    quality = lineage["observation"]["quality"]
    if role == "maintain":
        grades_verified = validate_stage(stage, data, json.loads(regular_bytes(root,"reviewer-hard-gates.json")),
                                         lineage["case"], role, quality, result_hash)
    else:
        # Seeded candidate keys do not grade arbitrary source review findings.
        if (set(stage) != set(stage_template()) or quality is not None
                or any(stage[k] is not None for k in ("test_outcomes","serious_failed_names","public_passed",
                    "public_total","hidden_passed","hidden_total","reviewer_findings","reviewer_rubric_sha256",
                    "reviewer_false_positives","reviewer_adjudications","reviewer_panel"))):
            raise ValueError("Arbitrary paired review requires independently adjudicated qualitative findings, not fixed scores")
        for key in ("unattributed_usage","external_usage"):
            _usage(stage[key])
        grades_verified = False
    if stage["artifact_sha256"] is not None and stage["artifact_sha256"] != result_hash:
        raise ValueError("Follow-up graded artifact mismatch")
    status = run_status(lineage["observation"], receipt)
    controls = all(lineage["observation"][k]["state"]=="verified" for k in
                   ("controls_evidence","inventory_evidence","load_evidence"))
    return {**lineage, "status":status, "trace":receipt,
            "source_trace_sha256":origin["sha256"], "current_artifact_sha256":result_hash,
            "artifact_issue":artifact_issue, "submitted_grade_complete":grades_verified,
            "evidence_complete_within_declared_controls": bool(grades_verified and controls and status=="completed"
                and len(origin["thread_ids"])==1 and not origin["errors"]),
            "metrics":run_metrics(lineage["observation"], receipt, status),
            "claim_scope":"Fixed-treatment paired follow-up; source/final bytes and submitted grades checked, not independent test execution, actual load or billing. Arbitrary reviewer quality remains descriptive."}


def check_studies(studies, root):
    studies_seen, ids, threads, trace_hashes = set(), set(), set(), set()
    for study in studies:
        plan, manifest = open_study(study, root)
        label = manifest["study_id"]
        if label in studies_seen:
            raise ValueError("Duplicate study ID; use distinct cohort IDs")
        studies_seen.add(label)
        trial_ids = {row["trial_id"] for row in plan["trials"]}
        if ids.intersection(trial_ids):
            raise ValueError("Trial ID reused across studies")
        ids.update(trial_ids)
        result = collect_all(plan, study / "receipts")
        for record in result["trial_records"]:
            trace = record["trace"]
            if trace_hashes.intersection({trace["sha256"]}):
                raise ValueError("Raw trace reused across studies")
            if threads.intersection(trace["thread_ids"]):
                raise ValueError("Session reused across studies")
            if trace["sha256"] != digest(b""):
                trace_hashes.add(trace["sha256"])
            threads.update(trace["thread_ids"])
    return len(ids)


def _tests(data, relative):
    tree = ast.parse(data[relative].decode(), filename=relative)
    return {f"{Path(relative).stem}.{node.name}.{method.name}"
            for node in tree.body if isinstance(node, ast.ClassDef)
            for method in node.body if isinstance(method, ast.FunctionDef)
            and method.name.startswith("test_")}


def _natural(value):
    return type(value) is int and value >= 0


def _measured(value):
    return type(value) in (float, int) and math.isfinite(value) and value >= 0


def _hash(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def _count_pair(passed, total):
    return (passed is None and total is None) or (
        _natural(passed) and _natural(total) and passed <= total)


def _usage(value):
    """External billable evidence cannot be inferred from absent token data."""
    if value is None:
        return
    counts = {"input_tokens", "cached_input_tokens", "output_tokens",
              "reasoning_output_tokens", "visible_tool_items"}
    if (not isinstance(value, dict) or set(value) != counts | {"wall_seconds", "cost_usd", "evidence"}
            or any(value[k] is not None and not _natural(value[k]) for k in counts)
            or any(value[k] is not None and not _measured(value[k]) for k in ("wall_seconds", "cost_usd"))
            or not isinstance(value["evidence"], str) or not value["evidence"].strip()):
        raise ValueError("Invalid external/unattributed usage evidence")
    for total, subset in (("input_tokens", "cached_input_tokens"),
                          ("output_tokens", "reasoning_output_tokens")):
        if value[total] is not None and value[subset] is not None and value[subset] > value[total]:
            raise ValueError("Invalid usage subtotal")


def validate_stage(values, case_data, gates, case, role, quality, actual_artifact, review_data=None):
    if not isinstance(values, dict) or set(values) != set(stage_template()):
        raise ValueError("Invalid stage fields")
    if values["artifact_sha256"] is not None and not _hash(values["artifact_sha256"]):
        raise ValueError("Invalid artifact hash")
    if values["grade_evidence"] is not None and (
            not isinstance(values["grade_evidence"], str) or not values["grade_evidence"].strip()):
        raise ValueError("Evidence must be nonempty")
    for prefix in ("public", "hidden"):
        if not _count_pair(values[prefix+"_passed"], values[prefix+"_total"]):
            raise ValueError(f"Invalid {prefix} totals")
    for key in ("manual_minutes",):
        if values[key] is not None and not _measured(values[key]):
            raise ValueError(f"Invalid {key}")
    for key in ("rework_count", "reviewer_false_positives"):
        if values[key] is not None and not _natural(values[key]):
            raise ValueError(f"Invalid {key}")
    for key in ("unattributed_usage", "external_usage"):
        _usage(values[key])
    evidence_complete = (values["artifact_sha256"] is not None
                         and values["artifact_sha256"] == actual_artifact
                         and values["grade_evidence"] is not None
                         and quality is not None)
    if values["artifact_sha256"] is not None and actual_artifact is not None and values["artifact_sha256"] != actual_artifact:
        raise ValueError("Graded artifact changed")
    if role in ("review","review-clean"):
        if any(values[key] is not None for key in ("test_outcomes","public_passed","public_total",
                    "hidden_passed","hidden_total","serious_failed_names")):
            raise ValueError("Review phase grades findings, not solver test scores")
        key = json.loads(case_data["reviewer/review-key.json"])
        ids = {item["id"] for item in key["findings"]} if role == "review" else set()
        matches = values["reviewer_findings"]
        adjudications = values["reviewer_adjudications"]
        if matches is not None and (not isinstance(matches, list)
                or any(not isinstance(item, str) or item not in ids for item in matches)
                or len(matches) != len(set(matches))):
            raise ValueError("Unknown or duplicate adjudicated core finding")
        key_hash = digest(case_data["reviewer/review-key.json"])
        if values["reviewer_rubric_sha256"] is not None and values["reviewer_rubric_sha256"] != key_hash:
            raise ValueError("Review answer key changed")
        if adjudications is None:
            return False
        panel=values["reviewer_panel"]
        if (not isinstance(panel,list) or len(panel)!=2 or len(set(panel))!=2 or
                any(not isinstance(x,str) or not x.strip() for x in panel)):
            raise ValueError("Require two distinct independent adjudicator IDs")
        if review_data is None or not isinstance(adjudications,list) or len(adjudications)!=len(review_data["findings"]):
            raise ValueError("Adjudication must cover each actual finding exactly")
        core=set()
        false=unknown=0
        for index, row in enumerate(adjudications):
            if (not isinstance(row,dict) or set(row)!={"index","verdict","core_id","evidence","reviewer_ids"}
                    or row["index"]!=index or row["verdict"] not in ("core","additional","false-positive","unknown")
                    or not isinstance(row["reviewer_ids"],list) or len(set(row["reviewer_ids"]))!=len(row["reviewer_ids"])
                    or any(not isinstance(x,str) or not x.strip() or x not in panel for x in row["reviewer_ids"])):
                raise ValueError("Malformed finding adjudication")
            verdict=row["verdict"]
            if verdict=="unknown":
                unknown+=1
                if row["core_id"] is not None: raise ValueError("Unknown core ID")
                continue
            if set(row["reviewer_ids"])!=set(panel) or not isinstance(row["evidence"],str) or not row["evidence"].strip():
                raise ValueError("Resolved findings require two independent reviewers and evidence")
            if verdict=="core":
                if row["core_id"] not in ids: raise ValueError("Invalid frozen core ID")
                core.add(row["core_id"])
            elif row["core_id"] is not None:
                raise ValueError("Non-core findings cannot claim core credit")
            if verdict=="false-positive":
                false+=1
        if matches is None or set(matches)!=core or values["reviewer_false_positives"]!=false:
            raise ValueError("Counts differ from independently adjudicated findings")
        # A clean reference does not have a nonzero core denominator. Never invent 0/0 quality.
        if role=="review-clean":
            if quality is not None: raise ValueError("Clean review core recall is not applicable")
            return bool(values["artifact_sha256"]==actual_artifact and actual_artifact and
                        values["grade_evidence"] and values["reviewer_rubric_sha256"]==key_hash and not unknown and not false)
        if quality is None:
            return False
        if quality["passed"]!=len(core) or quality["total"]!=len(ids) or quality["serious_errors"]!=(None if unknown else len(ids-core)):
            raise ValueError("Core recall/serious count differs from adjudication")
        return bool(evidence_complete and values["reviewer_rubric_sha256"]==key_hash and not unknown and not false and core==ids)
    if any(values[key] is not None for key in ("reviewer_findings","reviewer_false_positives","reviewer_rubric_sha256","reviewer_adjudications","reviewer_panel")):
        raise ValueError("Solver phase grades tests; blind review belongs in separate evidence")
    outcomes = values["test_outcomes"]
    if outcomes is None or quality is None:
        return False
    public = _tests(case_data, "starter/test_public.py")
    hidden = _tests(case_data, "reviewer/test_hidden.py")
    names = set(gates[case])
    if role == "maintain":
        hidden |= _tests(case_data, "reviewer/test_change.py")
        names |= set(gates["maintenance"][case])
    if not isinstance(outcomes, dict) or set(outcomes) != (public | hidden) or not all(
            isinstance(v, str) and v in ("pass", "fail", "error", "skip", "unknown") for v in outcomes.values()):
        raise ValueError("Named outcomes must cover frozen tests exactly")
    recorded = {key: sum(outcomes[t] == "pass" for t in tests)
                for key, tests in (("public", public), ("hidden", hidden))}
    for key, tests in (("public", public), ("hidden", hidden)):
        if values[key+"_passed"] != recorded[key] or values[key+"_total"] != len(tests):
            raise ValueError("Stage totals do not match named frozen outcomes")
    if not names.issubset({name.rsplit(".", 1)[-1] for name in hidden}):
        raise ValueError("Frozen hard gate is not a hidden test")
    hard = {t for t in hidden if t.rsplit(".", 1)[-1] in names}
    failed = sorted(t for t in hard if outcomes[t] in ("fail", "error"))
    unknown = any(outcomes[t] in ("skip", "unknown") for t in hard)
    if values["serious_failed_names"] != (None if unknown else failed):
        raise ValueError("Hard-gate evidence differs from named outcomes")
    if (quality["passed"] != sum(recorded.values()) or quality["total"] != len(public | hidden)
            or quality["serious_errors"] != (None if unknown else len(failed))):
        raise ValueError("Observation score differs from frozen named outcomes")
    return evidence_complete and all(v == "pass" for v in outcomes.values())


def aggregate(study, root):
    plan, manifest = open_study(study, root)
    result = collect_all(plan, study / "receipts")
    stages = []
    review_resolution = {}
    verified = set()
    gates = json.loads(regular_bytes(root, "reviewer-hard-gates.json"))
    records = {row["trial"]["trial_id"]: row for row in result["trial_records"]}
    for trial in plan["trials"]:
        tid = trial["trial_id"]
        stage_file = study / "receipts" / tid / "stage.json"
        if stage_file.exists():
            values = json.loads(regular_bytes(study, f"receipts/{tid}/stage.json"))
            data = fixtures(root, trial["task_id"])
            role = manifest["phase"]
            record = records.get(tid)
            quality = record["observation"]["quality"] if record is not None else None
            try:
                candidate = candidate_files(study / "workspaces" / tid, base_files(data, role), role)
                artifact = bundle_digest(candidate)
                review_data = json.loads(candidate["REVIEW.json"]) if role in ("review","review-clean") else None
            except (OSError, ValueError):
                artifact = None
                review_data = None
            accepted = validate_stage(values, data, gates, trial["task_id"], role, quality, artifact, review_data)
            if role in ("review","review-clean") and values["reviewer_adjudications"] is not None:
                rows=values["reviewer_adjudications"]
                core_ids={f["id"] for f in json.loads(data["reviewer/review-key.json"])["findings"]} if role=="review" else set()
                observed_core=set(values["reviewer_findings"])
                counts={v:sum(a["verdict"]==v for a in rows) for v in ("core","additional","false-positive","unknown")}
                complete=bool(not counts["unknown"] and artifact and artifact==values["artifact_sha256"]
                              and values["grade_evidence"] and values["reviewer_rubric_sha256"] and (role=="review-clean" or quality is not None))
                review_resolution[tid]={"state":"complete" if complete else "partial",
                    "core_applicable":role=="review","unique_core":len(observed_core),"verdict_counts":counts,
                    "confirmed_missing_core":sorted(core_ids-observed_core) if role=="review" and complete else None,
                    "unconfirmed_core":sorted(core_ids-observed_core) if role=="review" and not complete else None}
            if accepted:
                verified.add(tid)
        else:
            values = None
        stages.append({"trial_id": tid, "stage": values, "verified_usable_artifact": tid in verified})
    _, blocks = validate_plan(plan)
    by_case = {case: [] for case in manifest["cases"]}
    for (case, repeat), block in blocks.items():
        if manifest["phase"]!="review-clean" and all(tid in verified and tid in records and eligible(records[tid])
               and records[tid]["metrics"]["wall_seconds"] is not None
               and records[tid]["metrics"]["wall_seconds"] <= manifest["budget_seconds_per_trial"]
               for tid in block.values()):
            by_case[case].append({arm:records[tid] for arm,tid in block.items()})
    same_quality = {case:{"matched_triples":len(items),"measured":triple_metrics(items)}
                    for case,items in by_case.items()}
    result["workflow_v4"] = {
        "study_id": manifest["study_id"], "phase": manifest["phase"], "plan_sha256": manifest["plan_sha256"],
        "stage_records": stages, "verified_same_quality_within_budget": same_quality,
        "review_adjudication": [{"trial_id":tid,**row} for tid,row in review_resolution.items()],

        "per_arm": {arm: {
            "planned": len([row for row in plan["trials"] if row["arm"] == arm]),
            "verified_usable": sum(1 for row in result["trial_records"]
                if row["trial"]["arm"] == arm and eligible(row)
                and row["trial"]["trial_id"] in verified),
            "verified_usable_within_budget": sum(1 for row in result["trial_records"]
                if row["trial"]["arm"] == arm and eligible(row) and row["trial"]["trial_id"] in verified
                and row["metrics"]["wall_seconds"] is not None
                and row["metrics"]["wall_seconds"] <= manifest["budget_seconds_per_trial"]),
            "graded_full": sum(1 for row in result["trial_records"]
                if row["trial"]["arm"] == arm and row["observation"]["quality"] is not None
                and row["observation"]["quality"]["passed"] == row["observation"]["quality"]["total"]),
            "process_failed_or_timeout": sum(1 for row in result["trial_records"]
                if row["trial"]["arm"] == arm and row["status"] in ("failed", "timeout")),
            "known_graded_no_delivery": sum(1 for row in result["trial_records"]
                if manifest["phase"] in ("solve","maintain") and row["trial"]["arm"] == arm
                and row["observation"]["quality"] is not None
                and row["observation"]["quality"]["passed"] < row["observation"]["quality"]["total"]),
            "grade_unknown": sum(1 for row in plan["trials"] if row["arm"] == arm
                and ((review_resolution.get(row["trial_id"],{}).get("state")!="complete") if manifest["phase"] in ("review","review-clean") else
                (row["trial_id"] not in records or records[row["trial_id"]]["observation"]["quality"] is None))),
            "review_adjudication_complete": sum(1 for row in plan["trials"] if row["arm"]==arm and review_resolution.get(row["trial_id"],{}).get("state")=="complete"),
            "review_confirmed_rejected": sum(1 for row in plan["trials"] if row["arm"]==arm and review_resolution.get(row["trial_id"],{}).get("state")=="complete" and (review_resolution[row["trial_id"]]["verdict_counts"]["false-positive"] or review_resolution[row["trial_id"]]["confirmed_missing_core"])),
            "review_adjudication_partial": sum(1 for row in plan["trials"] if row["arm"]==arm and review_resolution.get(row["trial_id"],{}).get("state")=="partial"),
            "review_adjudication_absent": sum(1 for row in plan["trials"] if manifest["phase"] in ("review","review-clean") and row["arm"]==arm and row["trial_id"] not in review_resolution),
            "review_confirmed_false_positive_findings": (sum(review_resolution[row["trial_id"]]["verdict_counts"]["false-positive"] for row in plan["trials"] if row["arm"]==arm and row["trial_id"] in review_resolution) if any(row["trial_id"] in review_resolution for row in plan["trials"] if row["arm"]==arm) else None),
            "review_unknown_findings": (sum(review_resolution[row["trial_id"]]["verdict_counts"]["unknown"] for row in plan["trials"] if row["arm"]==arm and row["trial_id"] in review_resolution) if any(row["trial_id"] in review_resolution for row in plan["trials"] if row["arm"]==arm) else None),
            "protocol_ineligible": sum(1 for row in result["trial_records"]
                if row["trial"]["arm"] == arm and not eligible(row)),
            "missing_receipt": sum(1 for row in plan["trials"]
                if row["arm"] == arm and row["trial_id"] not in records),
            "token_observed": sum(1 for row in result["trial_records"]
                if row["trial"]["arm"] == arm and row["metrics"]["total_tokens"] is not None),
            "cost_observed": sum(1 for row in result["trial_records"]
                if row["trial"]["arm"] == arm and row["metrics"]["cost_usd"] is not None),
        } for arm in ARMS},
        "note": "Stages and study/model are separate; measured solver usage is not whole-workflow cost. Evidence-complete status checks submitted named grades and current bytes; it does not independently execute or authenticate the claimed tests, control/load proofs or billing.",
    }
    return result


def rendered(report):
    text = markdown(report).replace("# Three-arm Codex trial report", "# Process telemetry (control-eligible only; NOT evidence-complete equal-quality cost)")
    stage = report["workflow_v4"]
    lines = ["", "## Workflow v4 evidence coverage",
             f"Study: {stage['study_id']}, phase: {stage['phase']}",
             "This is not whole-workflow cost. Measured matched triples may differ by metric.",
             "", "| Arm | " + " | ".join(stage["per_arm"]["none"]) + " |",
             "|---|" + "---:|" * len(stage["per_arm"]["none"])]
    for arm, metrics in stage["per_arm"].items():
        lines.append("| " + arm + " | " + " | ".join(str(v) for v in metrics.values()) + " |")
    if stage["phase"] in ("review","review-clean"):
        lines += ["", "## Independent finding adjudication (coordinator only)",
                  "Core IDs deduplicated; supported additional findings are not false positives; unknown remains separate.",
                  "Clean-control core recall is not applicable (quality null); false positives are separately reported.",
                  "| Trial | Adjudication | Unique core | Additional | False-positive | Unknown |",
                  "|---|---|---:|---:|---:|---:|"]
        by_id={r["trial_id"]:r for r in stage["review_adjudication"]}
        for row in stage["stage_records"]:
            entry=by_id.get(row["trial_id"])
            if not entry:
                lines.append(f"| {row['trial_id']} | absent | unknown | unknown | unknown | unknown |")
            else:
                counts=entry["verdict_counts"]
                lines.append(f"| {row['trial_id']} | {entry['state']} | {entry['unique_core'] if entry['core_applicable'] else 'N/A'} | {counts['additional']} | {counts['false-positive']} | {counts['unknown']} |")
    lines += ["", "## Verified same-quality within-budget matched triples",
              "Requires all arms complete, same frozen full grade, evidence tied to current artifact, and within budget."]
    for case, item in stage["verified_same_quality_within_budget"].items():
        lines.append(f"### {case} — {item['matched_triples']} complete triples")
        if not item["matched_triples"]:
            lines.append("Insufficient evidence; no equal-quality cost comparison.")
            continue
        lines += ["| Metric | Matched triples | None mean | Full mean | Lean mean |", "|---|---:|---:|---:|---:|"]
        for key,metric in item["measured"].items():
            lines.append(f"| {key} | {metric['observed_triples']} | " + " | ".join(
                "unknown" if metric["means"][arm] is None else f"{metric['means'][arm]:.4g}" for arm in ARMS) + " |")
    return text.rstrip() + "\n" + "\n".join(lines) + "\n"


def pack(study, root, blind_root, mapping_file, output, scores=None):
    """Coordinator-only return package; never give this archive to a blind grader."""
    plan, manifest = open_study(study, root)
    output = exact_new(output, study, blind_root, root)
    if (blind_root / "PREPARING").exists() or blind_root.is_symlink():
        raise ValueError("Incomplete or unsafe blind output")
    mapping = json.loads(regular_bytes(mapping_file.parent, mapping_file.name))
    if (mapping.get("study_id") != manifest["study_id"]
            or mapping.get("plan_sha256") != manifest["plan_sha256"]):
        raise ValueError("Mapping does not belong to this study")
    entries = mapping["entries"]
    ids = {row["trial_id"] for row in plan["trials"]}
    if not isinstance(entries, list) or len(entries) != len(ids) or set(row["trial_id"] for row in entries) != ids:
        raise ValueError("Mapping must cover every planned trial")
    names = [entry["blind_id"] for entry in entries if entry["blind_id"] is not None]
    if len(set(names)) != len(names) or set(names) != {entry.name for entry in blind_root.iterdir()}:
        raise ValueError("Unexpected or duplicate blind packets")
    result = aggregate(study, root)
    payload = {
        "plan.json": regular_bytes(study, "plan.json"),
        "preparation.json": regular_bytes(study, "preparation.json"),
        "results.json": json.dumps(result, indent=2, ensure_ascii=False).encode(),
        "results.md": rendered(result).encode(),
        "mapping.private.json": regular_bytes(mapping_file.parent, mapping_file.name),
    }
    by_trial = {row["trial_id"]: row for row in plan["trials"]}
    artifacts = {}
    for entry in entries:
        name = entry["blind_id"]
        if name is None:
            continue
        if not isinstance(name, str) or not re.fullmatch(r"B[0-9a-f]{16}", name):
            raise ValueError("Invalid blind ID")
        packet = blind_root / name
        if packet.is_symlink():
            raise ValueError("Unsafe blind packet")
        raw = regular_bytes(packet, "artifact.json")
        artifact = json.loads(raw)
        trial = by_trial[entry["trial_id"]]
        if (artifact.get("blind_id") != name or artifact.get("artifact_sha256") != entry["artifact_sha256"]
                or artifact.get("case") != trial["task_id"] or artifact.get("phase") != ("review" if manifest["phase"]=="review-clean" else manifest["phase"])):
            raise ValueError("Blind packet identity changed")
        files = artifact["file_sha256"]
        allowed = {*SOURCE, *CANDIDATE_EXTRA, *(("REVIEW.json",) if manifest["phase"] in ("review","review-clean") else ())}
        if not isinstance(files, dict) or not set(files).issubset(allowed) or not set(SOURCE).issubset(files):
            raise ValueError("Unknown sealed source path")
        contents = {k: regular_bytes(packet, k) for k in files}
        if bundle_digest(contents) != entry["artifact_sha256"] or any(digest(v) != files[k] for k,v in contents.items()):
            raise ValueError("Sealed source changed")
        base = base_files(fixtures(root, artifact["case"]), manifest["phase"])
        current = candidate_files(study / "workspaces" / entry["trial_id"], base, manifest["phase"])
        if bundle_digest(current) != entry["artifact_sha256"]:
            raise ValueError("Private mapping does not match the current sealed candidate")
        for key, value in base.items():
            if key not in SOURCE and regular_bytes(packet, key) != value:
                raise ValueError("Blind public/maintenance contract changed")
        if regular_bytes(packet, "changes.diff") != patch_text(base, contents):
            raise ValueError("Blind patch changed")
        for filename in [*contents, *[k for k in base if k not in SOURCE], "changes.diff", "artifact.json"]:
            payload["blind/" + name + "/" + filename] = regular_bytes(packet, filename)
        artifacts[name] = entry["artifact_sha256"]
    rubric = json.loads(regular_bytes(root, "blind-rubric.json"))
    dimensions = {d["id"] for d in rubric["dimensions"]}
    reviews = {bid: [] for bid in artifacts}
    if scores is not None:
        raw = regular_bytes(scores.parent, scores.name)
        rows = json.loads(raw)
        if not isinstance(rows, list):
            raise ValueError("Blind scores must be a list")
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != set(rubric["example_template"]):
                raise ValueError("Invalid blind score fields")
            bid, reviewer = row["blind_id"], row["reviewer_id"]
            if (bid not in artifacts or artifacts[bid] != row["artifact_sha256"]
                    or not isinstance(reviewer, str) or not reviewer.strip()
                    or (bid, reviewer) in seen):
                raise ValueError("Blind score identity mismatch or reused reviewer")
            seen.add((bid, reviewer))
            values, evidence = row["scores"], row["evidence"]
            if not isinstance(values, dict) or set(values) != dimensions or any(
                    v is not None and (not _natural(v) or v > 4) for v in values.values()):
                raise ValueError("Invalid blind score")
            paths = set(json.loads(payload["blind/"+bid+"/artifact.json"])["file_sha256"]) | set(PUBLIC) | {"CHANGE.md","changes.diff","CANDIDATE.diff"}
            def specific(item):
                return (isinstance(item, dict) and item.get("path") in paths
                        and isinstance(item.get("evidence"),str) and bool(item["evidence"].strip()))
            if (not isinstance(evidence,dict) or set(evidence)!=dimensions
                    or any((evidence[k] is not None if values[k] is None else
                            not specific(evidence[k]) or set(evidence[k])!={"path","evidence"})
                           for k in dimensions)):
                raise ValueError("Every scored dimension requires concrete evidence; unknown must be null")
            if (not isinstance(row["findings"], list) or any(
                    not specific(f) or set(f)!={"severity","path","evidence","recommendation"}
                    or f["severity"] not in ("major","minor") or not isinstance(f["recommendation"],str)
                    or not f["recommendation"].strip() for f in row["findings"])
                    or not (row["limitations"] is None or isinstance(row["limitations"],str))):
                raise ValueError("Invalid blind score finding evidence")
            reviews[bid].append(row)
        payload["blind-scores.json"] = raw
    coverage = {bid:{"reviewer_count":len(rows),"two_reviewers_present":len(rows)>=2,
                    "dimension_coverage":{k:sum(r["scores"][k] is not None for r in rows) for k in sorted(dimensions)},
                    "disagreements":{k:sorted({r["scores"][k] for r in rows if r["scores"][k] is not None})
                                     for k in sorted(dimensions)
                                     if len({r["scores"][k] for r in rows if r["scores"][k] is not None})>1}}
                for bid,rows in reviews.items()}
    payload["blind-review-coverage.json"] = json.dumps(coverage,indent=2).encode()
    # Validation must complete before creating a user-visible output archive.
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for filename, raw in payload.items():
            archive.writestr(filename, raw)
    return len(names)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    prep = subs.add_parser("prepare")
    prep.add_argument("--repo", type=Path, default=Path.cwd())
    prep.add_argument("--fixtures", type=Path, default=ROOT)
    prep.add_argument("--output", type=Path, required=True)
    prep.add_argument("--study-id", required=True)
    prep.add_argument("--role", choices=ROLES, default="solve")
    prep.add_argument("--case", choices=CASES, action="append")
    prep.add_argument("--repeats", type=int, default=1)
    prep.add_argument("--seed", type=int, required=True)
    prep.add_argument("--max-calls", type=int, required=True)
    prep.add_argument("--budget-seconds", type=int, required=True)
    prep.add_argument("--decision-rule", required=True)
    prep.add_argument("--mode", choices=("text", "project-skills"), default="project-skills")
    prep.add_argument("--baseline-ref", default=FULL_REF)
    prep.add_argument("--candidate-ref", default=LEAN_REF)
    for label in ("host", "model", "reasoning", "environment"):
        prep.add_argument("--" + label, required=True)
    anon = subs.add_parser("blind")
    anon.add_argument("study", type=Path)
    anon.add_argument("--fixtures", type=Path, default=ROOT)
    anon.add_argument("--output", type=Path, required=True)
    anon.add_argument("--mapping", type=Path, required=True)
    paired = subs.add_parser("followup")
    paired.add_argument("packet", type=Path)
    paired.add_argument("--fixtures", type=Path, default=ROOT)
    paired.add_argument("--output", type=Path, required=True)
    paired.add_argument("--role", choices=("review", "maintain"), required=True)
    paired.add_argument("--record", type=Path, help="Private lineage/receipt template outside all solver paths")
    paired_collect = subs.add_parser("collect-followup")
    paired_collect.add_argument("record", type=Path)
    paired_collect.add_argument("trace", type=Path)
    for name in ("study","mapping","packet","workspace"):
        paired_collect.add_argument("--"+name, type=Path, required=True)
    paired_collect.add_argument("--fixtures", type=Path, default=ROOT)
    cross = subs.add_parser("check-studies")
    cross.add_argument("studies", nargs="+", type=Path)
    cross.add_argument("--fixtures", type=Path, default=ROOT)
    collect = subs.add_parser("collect")
    collect.add_argument("study", type=Path)
    collect.add_argument("--fixtures", type=Path, default=ROOT)
    collect.add_argument("--markdown", action="store_true")
    package = subs.add_parser("pack")
    package.add_argument("study", type=Path)
    package.add_argument("--fixtures", type=Path, default=ROOT)
    package.add_argument("--blind", type=Path, required=True)
    package.add_argument("--mapping", type=Path, required=True)
    package.add_argument("--output", type=Path, required=True)
    package.add_argument("--scores", type=Path)
    package.add_argument("--ack-coordinator-only", action="store_true", required=True,
                         help="Return only after blind scoring; never send arm mapping to grader/solver")
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            print(f"Prepared {prepare(args)} planned synthetic calls; no model executed.")
        elif args.action == "blind":
            print(f"Sealed {blind(args.study, args.fixtures, args.output, args.mapping)} blind candidates.")
        elif args.action == "followup":
            print(f"Prepared fixed-treatment follow-up of artifact {followup(args.packet, args.fixtures, args.output, args.role, args.record)}.")
        elif args.action == "collect-followup":
            print(json.dumps(collect_followup(args.record,args.trace,args.study,args.mapping,args.packet,args.workspace,args.fixtures), indent=2, ensure_ascii=False))
        elif args.action == "check-studies":
            print(f"{check_studies(args.studies, args.fixtures)} unique planned trials; no pooled model results.")
        elif args.action == "collect":
            report = aggregate(args.study, args.fixtures)
            print(rendered(report) if args.markdown else json.dumps(report, indent=2, ensure_ascii=False))
        elif args.action == "pack":
            print(f"Packaged {pack(args.study, args.fixtures, args.blind, args.mapping, args.output, args.scores)} sealed candidates; no raw traces or credentials are copied automatically.")
    except (ValueError, OSError, TypeError, KeyError) as error:
        print(f"Workflow v4: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
