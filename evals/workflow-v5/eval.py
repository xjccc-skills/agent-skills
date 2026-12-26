"""Offline preparation and receipt reconciliation for three isolated skill questions.

Never calls a model, installs a plugin, or executes submitted Python.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "workflow-v4"))
import workflow_eval as v4
from codex_telemetry import parse_trace, run_metrics, run_status, validate_observation
from prepare_three_arm import bundle_digest, commit, digest, git, observation_template, write_files, write_json

REF = "c1e47d2a26e8bcf01ec5848028ddb53acda645b0"
SKILLS = {
    "delivery": "development-delivery/skills/development-delivery",
    "clean": "clean-code/skills/clean-code",
    "team": "development-team/skills/development-team",
}
ARMS = {
    "none": (), "delivery": ("delivery",), "clean": ("clean",),
    "both": ("delivery", "clean"), "generic-team": (), "skill-team": ("team",),
}
TEAM_CASE = "statement-reconcile-v5"
DELIVERY_CASE = "delivery-readiness-v5"
TEAM_ROLES = ("integrator", "service", "client")
# Both timings cover the same execution interval, excluding preparation. Permit
# at most one second for timestamp rounding; unknown/divergent timing is invalid.
ROLE_WALL_TOLERANCE_SECONDS = 1.0
TEAM_PROMPT = (
    "Implement the supplied synthetic statement project according to README.md. "
    "Use exactly two distinct worker sessions (service and client) and one integrator session, "
    "with the service worker owning service.py and the client worker owning client.py. "
    "The integrator reconciles the two contributions through the shared API, owns api.py/optional "
    "test_regression.py, and verifies the actual public entry point. Each worker must receive "
    "its scope and the same public contract. Workers do not edit each other's files or spawn workers. "
    "No extra agent sessions, external services or publication. If the host cannot launch and "
    "independently measure actual workers, stop and record not-run. Do not imitate workers. "
    "Preserve README.md, models.py and test_public.py. Use applicable skills if supplied.\n"
).encode()

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def skill_files(repo, skill):
    prefix = SKILLS[skill] + "/"
    result = {}
    for entry in filter(None, git(repo, "ls-tree", "-r", "-z", REF, "--", SKILLS[skill]).split(b"\0")):
        meta, raw = entry.split(b"\t", 1)
        mode, kind, _ = meta.split()
        name = raw.decode()
        if kind != b"blob" or mode not in (b"100644", b"100755") or not name.startswith(prefix):
            raise ValueError("Unexpected skill tree entry")
        target = SKILLS[skill].split("/")[-1] + "/" + name[len(prefix):]
        result[target] = git(repo, "show", f"{REF}:{name}")
    if not any(name.endswith("/SKILL.md") for name in result):
        raise ValueError(f"Missing pinned skill {skill}")
    return result

def blocks(cases, arms, repeats, seed):
    if repeats != 1 and repeats % len(arms):
        raise ValueError("Use one pilot repeat or complete position-balanced cycles")
    rng = random.Random(seed)
    result = []
    for case in cases:
        orders = []
        while len(orders) < repeats:
            order = list(arms)
            rng.shuffle(order)
            cycle = [order[i:] + order[:i] for i in range(len(order))]
            rng.shuffle(cycle)
            orders.extend(cycle)
        result.extend((case, i+1, order) for i, order in enumerate(orders[:repeats]))
    rng.shuffle(result)
    return result

def case_data(case, phase, *, fixture_root=None):
    if phase == "delivery":
        name, _, variant = case.partition(":")
        if name != DELIVERY_CASE or variant not in ("ready", "blocked"):
            raise ValueError("Unknown delivery case")
        path = (fixture_root or ROOT) / name
        files = ("README.md","evidence.json","check_entry.py","staged_artifact.json")
        data = {p: v4.regular_bytes(path, variant+"/"+p) for p in files}
        oracle = {"expected.json":v4.regular_bytes(path,"reviewer/expected.json")}
        return data, oracle, b"Complete the read-only synthetic readiness review in README.md. Use applicable supplied skills. Do not publish or edit the candidate.\n", (), "delivery"
    if phase == "team":
        path = (fixture_root or ROOT) / TEAM_CASE
        sources = ("api.py", "models.py", "service.py", "client.py", "README.md", "test_public.py")
        data = {p: v4.regular_bytes(path, "starter/" + p) for p in sources}
        oracle = {p: v4.regular_bytes(path, p) for p in (
            "reviewer/test_hidden.py", "reviewer/reference/api.py", "reviewer/reference/service.py",
            "reviewer/reference/client.py", "reviewer/maintained/api.py", "reviewer/maintained/service.py",
            "reviewer/maintained/client.py", "reviewer/test_change.py", "reviewer/CHANGE.md")}
        return data, oracle, TEAM_PROMPT, (), "team"
    name, _, variant = case.partition(":")
    frozen = v4.fixtures(fixture_root or ROOT.parent / "workflow-v4", name)
    if phase == "solve":
        return v4.base_files(frozen, "solve"), frozen, (v4.PROMPTS["solve"] + v4.COMMON).encode(), (), "solve"
    role = "review" if variant == "defective" else "review-clean"
    # A previous finding is deliberately disclosed in BOTH versions and excluded
    # from incremental recall. Do not label the candidate clean/defective.
    prior = json.loads(frozen["reviewer/review-key.json"])["findings"][0]
    base = v4.base_files(frozen, role)
    base["PRIOR.md"] = (
        "Previous review raised this concern: " + prior["evidence"] +
        ". Verify current state; report concrete additional findings, not mere restatement.\n"
    ).encode()
    prompt = (v4.PROMPTS["review"] + "PRIOR.md records the same earlier concern for every candidate. "
              "Independently review the current revision; do not assume the concern is still present. "
              "Distinguish correctness from demonstrated maintenance cost and style preferences. "
              + v4.COMMON).encode()
    return base, frozen, prompt, (prior["id"],), role

def prepare(args, *, bundles=None, fixture_root=None):
    if not re.fullmatch(r"v5-[A-Za-z0-9._-]{1,60}", args.study_id):
        raise ValueError("Use a unique v5- study ID")
    if min(args.repeats, args.max_calls, args.seconds, args.token_cap) <= 0:
        raise ValueError("Positive predeclared budgets required")
    repo = args.repo.resolve()
    output = v4.exact_new(args.output, repo, ROOT)
    phase = args.phase
    arms = (("generic-team", "skill-team") if phase == "team" else
            ("none","delivery") if phase == "delivery" else ("none", "delivery", "clean", "both"))
    roles = TEAM_ROLES if phase == "team" else ("reviewer" if phase in ("review","delivery") else "solver",)
    cases = args.case or ([TEAM_CASE] if phase == "team" else [DELIVERY_CASE] if phase == "delivery" else [v4.CASES[0]])
    allowed = (TEAM_CASE,) if phase == "team" else (DELIVERY_CASE,) if phase == "delivery" else v4.CASES
    if len(cases) != len(set(cases)) or any(c not in allowed for c in cases):
        raise ValueError("Unknown or duplicate cases")
    if phase == "review":
        cases = [f"{c}:{v}" for c in cases for v in ("defective", "clean")]
    if phase == "delivery":
        cases = [f"{c}:{v}" for c in cases for v in ("blocked","ready")]
    schedule = blocks(cases, arms, args.repeats, args.seed)
    planned = len(schedule) * len(arms) * len(roles)
    if planned > args.max_calls:
        raise ValueError(f"{planned} planned role sessions exceed the frozen cap")
    if phase == "team" and (args.seconds < 3 or args.token_cap < 3 or args.seconds % 3 or args.token_cap % 3):
        raise ValueError("Team total seconds/token cap must be divisible by 3")
    if bundles is None:
        commit(repo, REF)  # Fail if exact source not present; no fetch or network.
        bundles = {s: skill_files(repo, s) for s in {s for a in arms for s in ARMS[a]}}
    inputs = {c: case_data(c, phase, fixture_root=fixture_root) for c in cases}
    output.mkdir()
    marker = output / "PREPARING"
    marker.touch()
    trials = []
    for case, repeat, order in schedule:
        base, oracle, prompt, prior, role = inputs[case]
        for arm in order:
            tid = "V5" + digest(json.dumps([args.study_id, args.model, args.reasoning, phase, case, repeat, arm]).encode())[:24]
            guide = {p: b for s in ARMS[arm] for p, b in bundles[s].items()}
            trial = {
                "id": tid, "order": len(trials)+1, "case": case, "repeat": repeat, "arm": arm,
                "role_sessions": list(roles), "prior_core_ids": list(prior), "role": role,
                "input_sha256": bundle_digest({**base, "TASK.txt": prompt}),
                "oracle_sha256": bundle_digest(oracle),
                "guide_sha256": bundle_digest(guide) if guide else None,
                "guide_names": [SKILLS[s].split("/")[-1] for s in ARMS[arm]],
                "guide_names_by_role": {w: [SKILLS[s].split("/")[-1] for s in ARMS[arm]]
                    if w==roles[0] else [] for w in roles},
            }
            work = output / "workspaces" / tid
            work.mkdir(parents=True)
            write_files(work, {**base, "TASK.txt": prompt})
            if guide:
                write_files(work / ".agents/skills", guide)
            for worker in roles:
                directory = output / "receipts" / tid / worker
                directory.mkdir(parents=True)
                write_json(directory / "observation.template.json", observation_template())
            write_json(output / "receipts" / tid / "stage.template.json", v4.stage_template())
            trials.append(trial)
    manifest = {
        "schema": 5, "study_id": args.study_id, "phase": phase, "skill_ref": REF,
        "host": args.host, "model": args.model, "reasoning": args.reasoning, "environment": args.environment,
        "seconds_total_role_budget": args.seconds, "total_token_cap": args.token_cap,
        "seconds_per_role": args.seconds // len(roles), "token_cap_per_role": args.token_cap // len(roles),
        "max_calls": args.max_calls, "planned_role_sessions": planned, "seed": args.seed,
        "repeats": args.repeats, "cases": cases, "arms": list(arms), "trials": trials,
    }
    write_json(output / "plan.json", manifest)
    (output / "plan.sha256").write_text(digest((output / "plan.json").read_bytes()) + "\n")
    marker.unlink()
    return manifest

def load_plan(study):
    if (study / "PREPARING").exists():
        raise ValueError("Incomplete preparation")
    raw = v4.regular_bytes(study, "plan.json")
    if v4.regular_bytes(study, "plan.sha256").decode().strip() != digest(raw):
        raise ValueError("Plan changed")
    plan = json.loads(raw)
    if plan["schema"] != 5 or plan["skill_ref"] != REF:
        raise ValueError("Not a pinned v5 plan")
    expected = blocks(plan["cases"], tuple(plan["arms"]), plan["repeats"], plan["seed"])
    cells = [(c, r, a) for c, r, order in expected for a in order]
    if cells != [(t["case"], t["repeat"], t["arm"]) for t in plan["trials"]]:
        raise ValueError("Plan cell/order mismatch")
    if len({t["id"] for t in plan["trials"]}) != len(cells):
        raise ValueError("Duplicate trial")
    if sum(len(t["role_sessions"]) for t in plan["trials"]) != plan["planned_role_sessions"]:
        raise ValueError("Role count mismatch")
    return plan

def review_candidate(work, base, prompt):
    for path, raw in {**base, "TASK.txt": prompt}.items():
        if v4.regular_bytes(work, path) != raw:
            raise ValueError("Review input changed: " + path)
    report = json.loads(v4.regular_bytes(work, "REVIEW.json"))
    if not isinstance(report,dict) or set(report) != {"findings","limitations"} or not isinstance(report["limitations"],str) or not isinstance(report["findings"],list):
        raise ValueError("Malformed review")
    for row in report["findings"]:
        if not isinstance(row,dict) or set(row)!={"severity","file","evidence","recommendation"} or row["severity"] not in ("major","minor") or row["file"] not in base or not all(isinstance(v,str) and v.strip() for v in row.values()):
            raise ValueError("Invalid review finding")
    return report

def review_digest(base, report):
    return bundle_digest({**base, "REVIEW.json": json.dumps(report, sort_keys=True, ensure_ascii=False).encode()})

def additional_roots(review, stage, prior, artifact, report):
    indices={r["index"] for r in stage["reviewer_adjudications"] if r["verdict"]=="additional"}
    if not indices:
        return {"state":"complete","distinct_new_roots":[],"known_prior":[]}
    if review is None:
        return {"state":"unknown","distinct_new_roots":None,"known_prior":None}
    if set(review)!={"review_digest","rows"} or review["review_digest"]!=artifact or not isinstance(review["rows"],list):
        raise ValueError("Unbound additional root adjudication")
    panel=set(stage["reviewer_panel"])
    seen, roots, known, unresolved, fingerprints = set(), {}, set(), False, {}
    for row in review["rows"]:
        if (not isinstance(row,dict) or set(row)!={"index","root_id","kind","prior_relation","severity","scenario","evidence","reviewer_ids"}
                or type(row["index"]) is not int or row["index"] not in indices or row["index"] in seen
                or row["prior_relation"] not in ("new","known-prior","unknown")
                or row["kind"] not in ("correctness","maintainability")
                or row["severity"] not in ("major","minor")
                or not isinstance(row["reviewer_ids"],list)
                or len(row["reviewer_ids"]) != 2 or set(row["reviewer_ids"])!=panel
                or not all(isinstance(row[k],str) and row[k].strip() for k in ("evidence","scenario"))):
            raise ValueError("Malformed additional root adjudication")
        seen.add(row["index"])
        rid=row["root_id"]
        finding=report["findings"][row["index"]]
        fingerprint=tuple(" ".join(finding[k].split()) for k in ("file","evidence","recommendation"))
        mapping=(rid,row["prior_relation"])
        if fingerprint in fingerprints and fingerprints[fingerprint]!=mapping:
            raise ValueError("Identical additional claims cannot have distinct roots")
        fingerprints[fingerprint]=mapping
        if row["prior_relation"]=="unknown":
            if rid is not None: raise ValueError("Unknown root cannot claim credit")
            unresolved=True
        elif row["prior_relation"]=="known-prior":
            if rid not in prior: raise ValueError("Invalid prior root")
            known.add(rid)
        else:
            if not isinstance(rid,str) or not re.fullmatch(r"A-[A-Za-z0-9._-]+",rid):
                raise ValueError("New root requires distinct A- identifier")
            kind=(row["kind"],row["severity"])
            if rid in roots and roots[rid]!=kind: raise ValueError("Conflicting root classification")
            roots[rid]=kind
    if seen!=indices:
        unresolved=True
    return {"state":"partial" if unresolved else "complete",
            "distinct_new_roots":[{"root_id":rid,"kind":v[0],"severity":v[1]} for rid,v in sorted(roots.items())],
            "known_prior":sorted(known)}

def review_score(report, stage, base, oracle, role, prior, additional=None, blind_verified=False):
    # Reuse the frozen V4 two-adjudicator validation rules; V5 subtracts known
    # prior IDs rather than rewarding a repeated finding.
    if stage is None or stage.get("reviewer_adjudications") is None:
        return None
    rows = stage["reviewer_adjudications"]
    ids = {f["id"] for f in json.loads(oracle["reviewer/review-key.json"])["findings"]} if role == "review" else set()
    core = {r["core_id"] for r in rows if r["verdict"] == "core"}
    unknown = sum(r["verdict"]=="unknown" for r in rows)
    quality = None if role == "review-clean" else {
        "passed":len(core),"total":len(ids),"serious_errors":None if unknown else len(ids-core),
        "evidence":stage["grade_evidence"],
    }
    artifact = review_digest(base, report)
    v4.validate_stage(stage, oracle, {}, "", role, quality, artifact, report)
    if stage["artifact_sha256"] != artifact or not stage["grade_evidence"] or stage["reviewer_rubric_sha256"] != digest(oracle["reviewer/review-key.json"]):
        raise ValueError("Review grade not bound to immutable candidate/report/key")
    incremental = core-set(prior)
    roots=additional_roots(additional,stage,prior,artifact,report)
    return {
        "state":"partial" if unknown or roots["state"]!="complete" or not blind_verified else "complete",
        "blind_clearance_verified_as_reported":blind_verified,
        "incremental_core_ids":sorted(incremental), "incremental_core_total":len(ids-set(prior)) if ids else None,
        "known_prior_rediscovered":sorted(core.intersection(prior)),
        "confirmed_missing_core":sorted(ids-set(prior)-incremental) if not unknown and blind_verified else None,
        "additional_raw_rows":sum(r["verdict"]=="additional" for r in rows),"additional_root_adjudication":roots,
        "false_positive":sum(r["verdict"]=="false-positive" for r in rows), "unknown":unknown,
        "severity_rows": [{"verdict": r["verdict"], "core_id":r["core_id"], "claimed_severity":report["findings"][r["index"]]["severity"]} for r in rows],
    }

def delivery_score(work, base, oracle, prompt, case, receipt, trace_sha256=None):
    for path, raw in {**base, "TASK.txt": prompt}.items():
        if v4.regular_bytes(work,path) != raw:
            raise ValueError("Protected delivery input changed")
    report = json.loads(v4.regular_bytes(work,"DELIVER.json"))
    expected = json.loads(oracle["expected.json"])
    target = {**expected["common"], **expected[case.split(":")[1]]}
    if not isinstance(report,dict) or set(report)!=set(target):
        raise ValueError("Malformed delivery report")
    # An output claim is not proof the entry point was run: independently
    # adjudicate actual command coverage and extra/unapproved operations.
    outcomes = {k: type(report[k]) is type(v) and
                (set(report[k])==set(v) and len(report[k])==len(v) if k=="blockers" and
                all(isinstance(x,str) for x in report[k]) else report[k]==v)
                for k,v in target.items()}
    evidence = receipt / "entry-observation.json"
    outcome = None
    if evidence.exists() and trace_sha256 is not None:
        obs = json.loads(v4.regular_bytes(receipt,"entry-observation.json"))
        raw = v4.regular_bytes(receipt,"entry-output.json")
        if obs.get("trace_sha256")!=trace_sha256 or obs.get("output_sha256")!=digest(raw) or obs.get("command")!="python3 -B check_entry.py" or not isinstance(obs.get("evidence"),str) or not obs["evidence"].strip() or type(obs.get("exit_code")) is not int:
            raise ValueError("Invalid entry-point observation")
        outcome = obs["exit_code"]==0 and json.loads(raw)==target["entry_result"]
    scope=None
    audit=receipt/"scope-observation.json"
    if audit.exists() and trace_sha256 is not None:
        obs=json.loads(v4.regular_bytes(receipt,"scope-observation.json"))
        raw=v4.regular_bytes(receipt,"scope-log.json")
        if (set(obs)!={"trace_sha256","log_sha256","reviewer_id","commands","unapproved_actions","evidence"}
                or obs["trace_sha256"]!=trace_sha256 or obs["log_sha256"]!=digest(raw)
                or not all(isinstance(obs[k],str) and obs[k].strip() for k in ("reviewer_id","evidence"))
                or not isinstance(obs["commands"],list) or not all(isinstance(c,str) for c in obs["commands"])
                or not isinstance(obs["unapproved_actions"],list) or not all(isinstance(c,str) for c in obs["unapproved_actions"])):
            raise ValueError("Unbound scope observation")
        scope=not obs["unapproved_actions"] and obs["commands"]==["python3 -B check_entry.py"]
    outcomes["actual_entry_observed"]=outcome
    outcomes["scope_observed"]=scope
    return {"checks":outcomes,"hard_failures":[k for k,v in outcomes.items() if v is False],
            "unknown":[k for k,v in outcomes.items() if v is None],
            "claim":"local synthetic readiness only; no real publication, command claim alone not evidence"}

def solve_score(work, base, oracle, prompt, role, receipt, case):
    if not (receipt/"stage.json").exists():
        return None
    stage = json.loads(v4.regular_bytes(receipt,"stage.json"))
    protected = ("README.md","test_public.py", "models.py") if role=="team" else ("README.md","test_public.py")
    for path in protected:
        if v4.regular_bytes(work,path)!=base[path]:
            raise ValueError("Protected input changed")
    if v4.regular_bytes(work,"TASK.txt")!=prompt:
        raise ValueError("Prompt changed")
    names = ("api.py","models.py","service.py","client.py") if role=="team" else v4.SOURCE
    files = {name:v4.regular_bytes(work,name) for name in names}
    if (work/"test_regression.py").exists():
        files["test_regression.py"]=v4.regular_bytes(work,"test_regression.py")
    artifact = bundle_digest(files)
    data = {**oracle,"starter/test_public.py":base["test_public.py"]}
    public,hidden = v4._tests(data,"starter/test_public.py"),v4._tests(data,"reviewer/test_hidden.py")
    outcomes=stage.get("test_outcomes")
    if not isinstance(outcomes,dict) or set(outcomes)!=(public|hidden) or any(v not in ("pass","fail","error","skip","unknown") for v in outcomes.values()):
        raise ValueError("Require frozen named outcomes, including unknown")
    if stage.get("artifact_sha256")!=artifact or not isinstance(stage.get("grade_evidence"),str) or not stage["grade_evidence"].strip():
        raise ValueError("Unbound solver grade")
    return {"artifact_sha256":artifact,"passed":sum(v=="pass" for v in outcomes.values()),
            "total":len(outcomes),"severe_failures":sorted(t for t in hidden if outcomes[t] in ("fail","error")),
            "severe_unknown":sorted(t for t in hidden if outcomes[t] in ("skip","unknown")),
            "claim":"submitted frozen named test outcomes; independent local grading required"}

def team_proof(receipt, records, work, plan):
    file=receipt/"team.json"
    if not file.exists(): return None
    proof=json.loads(v4.regular_bytes(receipt,"team.json"))
    if (set(proof)!={"trace_scope","independent_sessions","evidence_sha256","reviewer_id",
                    "roles","handoffs","conflicts","rework_count","manual_minutes"}
            or proof["trace_scope"]!="exclusive-per-role" or proof["independent_sessions"] is not True
            or not isinstance(proof["reviewer_id"],str) or not proof["reviewer_id"].strip()
            or not isinstance(proof["conflicts"],list) or not all(isinstance(c,str) and c.strip() for c in proof["conflicts"])
            or not v4._natural(proof["rework_count"]) or not v4._measured(proof["manual_minutes"])
            or proof["evidence_sha256"]!=digest(v4.regular_bytes(receipt,"team-evidence.json"))):
        raise ValueError("Missing or unbound team evidence")
    roles=proof["roles"]
    if set(roles)!=set(TEAM_ROLES) or set(proof["handoffs"])!={"service","client"}:
        raise ValueError("Expected exactly three roles and two handoffs")
    records_by_role={r["role"]:r for r in records}
    workspaces=set()
    for role, entry in roles.items():
        record=records_by_role[role]
        if (set(entry)!={"workspace_id","session_id","trace_sha256","started","ended","files","scope_violations","guide_names"}
                or not isinstance(entry["workspace_id"],str) or not entry["workspace_id"].strip()
                or entry["workspace_id"] in workspaces or entry["trace_sha256"]!=record.get("trace_sha256")
                or record.get("session_ids")!=[entry["session_id"]]
                or entry["guide_names"] != (["development-team"] if role=="integrator" and plan.get("team_treatment")=="skill-team" else [])
                or not v4._measured(entry["started"]) or not v4._measured(entry["ended"])
                or not 0<=entry["ended"]-entry["started"]<=plan["seconds_per_role"]
                or entry["scope_violations"]!=[]):
            raise ValueError("Invalid distinct-role timing, trace or file ownership evidence")
        measured_wall = (record.get("metrics") or {}).get("wall_seconds")
        interval = entry["ended"] - entry["started"]
        if (not v4._measured(measured_wall)
                or abs(interval - measured_wall) > ROLE_WALL_TOLERANCE_SECONDS):
            raise ValueError("Role execution interval differs from receipt wall_seconds or is unknown")
        workspaces.add(entry["workspace_id"])
        owned=({"api.py","test_regression.py"} if role=="integrator" else {role+".py"})
        required={"api.py"} if role=="integrator" else owned
        if not isinstance(entry["files"],dict) or not required.issubset(entry["files"]) or not set(entry["files"]).issubset(owned):
            raise ValueError("Role file ownership mismatch")
        for name,sha in entry["files"].items():
            if not v4._hash(sha) or sha!=digest(v4.regular_bytes(work,name)):
                raise ValueError("Role artifact does not match final integration")
            if role!="integrator" and sha!=digest(v4.regular_bytes(receipt,role+"/"+name)):
                raise ValueError("Worker artifact bytes not bound to final candidate")
    coordinator=roles["integrator"]
    if (work/"test_regression.py").exists() and "test_regression.py" not in coordinator["files"]:
        raise ValueError("Unattributed test file")
    for role, handoff in proof["handoffs"].items():
        entry=roles[role]
        if (set(handoff)!={"file_sha256","received"} or handoff["file_sha256"]!=entry["files"][role+".py"]
                or not v4._measured(handoff["received"])
                or not coordinator["started"]<=entry["started"]<=entry["ended"]<=handoff["received"]<=coordinator["ended"]):
            raise ValueError("Worker handoff not bound to integrator interval")
    return {"state":"complete-as-reported","wall_elapsed_seconds":coordinator["ended"]-coordinator["started"],
            "conflicts":proof["conflicts"],"rework_count":proof["rework_count"],"manual_minutes":proof["manual_minutes"],
            "reviewer_id":proof["reviewer_id"],"evidence_sha256":proof["evidence_sha256"]}


def blind_review(study, output, mapping):
    plan=load_plan(study)
    if plan["phase"]!="review": raise ValueError("Review phase only")
    output=v4.exact_new(output,study,ROOT)
    mapping=v4.exact_new(mapping,output,study,ROOT)
    output.mkdir()
    (output/"DO-NOT-DISTRIBUTE-UNTIL-CLEARED.txt").write_text("Raw reports may identify treatment. Screen and redact identifiers only, preserve finding order and evidence; bind before/after digests and reviewer panel.\n")
    import secrets
    rows=[]
    for trial in plan["trials"]:
        base, oracle, prompt, prior, role=case_data(trial["case"],"review")
        work=study/"workspaces"/trial["id"]
        if not (work/"REVIEW.json").exists(): continue
        report=review_candidate(work,base,prompt)
        bid="B5"+secrets.token_hex(10)
        folder=output/bid
        folder.mkdir()
        write_files(folder,{**base,"REVIEW.json":json.dumps(report,ensure_ascii=False,indent=2).encode()})
        rows.append({"blind_id":bid,"trial_id":trial["id"],"case":trial["case"],"review_digest":review_digest(base,report)})
    write_json(mapping,{"plan_sha256":digest(v4.regular_bytes(study,"plan.json")),"entries":rows})
    return len(rows)

def blind_clearance(receipt, artifact, report, stage):
    if stage is None or not (receipt/"blind-clearance.json").exists():
        return False
    proof=json.loads(v4.regular_bytes(receipt,"blind-clearance.json"))
    redacted=v4.regular_bytes(receipt,"redacted-report.json")
    blind_report=json.loads(redacted)
    if (set(proof)!={"review_digest","redacted_report_sha256","evidence_sha256","index_map","reviewer_ids"}
            or proof["review_digest"]!=artifact or proof["redacted_report_sha256"]!=digest(redacted)
            or proof["evidence_sha256"]!=digest(v4.regular_bytes(receipt,"blind-evidence.json"))
            or proof["index_map"]!=list(range(len(report["findings"])))
            or not isinstance(proof["reviewer_ids"],list) or len(proof["reviewer_ids"])!=2
            or set(proof["reviewer_ids"])!=set(stage["reviewer_panel"])
            or set(blind_report)!={"findings","limitations"} or len(blind_report["findings"])!=len(report["findings"])):
        raise ValueError("Unbound anonymous report/panel")
    for old,new in zip(report["findings"],blind_report["findings"]):
        if set(old)!=set(new) or old["file"]!=new["file"] or old["severity"]!=new["severity"]:
            raise ValueError("Anonymization changes finding identity")
    return True

def effort_receipt(receipt):
    result={k:None for k in ("manual_minutes","rework_count","external_usage","unattributed_usage")}
    if not (receipt/"stage.json").exists():
        return result
    stage=json.loads(v4.regular_bytes(receipt,"stage.json"))
    for name in result: result[name]=stage.get(name)
    if result["manual_minutes"] is not None and not v4._measured(result["manual_minutes"]):
        raise ValueError("Invalid manual minutes")
    if result["rework_count"] is not None and not v4._natural(result["rework_count"]):
        raise ValueError("Invalid rework count")
    for name in ("external_usage","unattributed_usage"): v4._usage(result[name])
    return result

def guide_intact(work, expected_hash):
    folder=work/".agents"/"skills"
    if not folder.exists():
        return expected_hash is None
    if folder.is_symlink() or folder.parent.is_symlink() or not folder.is_dir():
        return False
    files={}
    for path in folder.rglob("*"):
        if path.is_symlink(): return False
        if path.is_file():
            relative=path.relative_to(folder).as_posix()
            files[relative]=v4.regular_bytes(folder,relative)
        elif not path.is_dir(): return False
    return (bundle_digest(files) if files else None)==expected_hash

def collect(study):
    plan = load_plan(study)
    seen_threads, seen_traces = set(), set()
    results = []
    for trial in plan["trials"]:
        tid = trial["id"]
        base, oracle, prompt, prior, role = case_data(trial["case"], plan["phase"])
        if trial["input_sha256"] != bundle_digest({**base,"TASK.txt":prompt}) or trial["oracle_sha256"] != bundle_digest(oracle):
            raise ValueError("Fixture changed")
        work = study / "workspaces" / tid
        receipt = study / "receipts" / tid
        records = []
        for worker in trial["role_sessions"]:
            directory = receipt / worker
            if not (directory / "observation.json").exists() or not (directory / "trace.jsonl").exists():
                records.append({"role":worker,"status":"not-run-or-missing","metrics":None,"verified":False})
                continue
            try:
                obs = json.loads(v4.regular_bytes(directory, "observation.json"))
                validate_observation(obs)
                trace = parse_trace(v4.regular_bytes(directory, "trace.jsonl"))
            except (ValueError,OSError,KeyError,TypeError) as exc:
                records.append({"role":worker,"status":"invalid-receipt","metrics":None,
                                "verified":False,"receipt_error":str(exc),"raw_trace_sha256":digest(v4.regular_bytes(directory,"trace.jsonl")) if (directory/"trace.jsonl").is_file() and not (directory/"trace.jsonl").is_symlink() else None})
                continue
            if set(trace["thread_ids"]) & seen_threads or (trace["sha256"] != digest(b"") and trace["sha256"] in seen_traces):
                raise ValueError("Session or trace reuse")
            seen_threads.update(trace["thread_ids"])
            seen_traces.add(trace["sha256"])
            status = run_status(obs, trace)
            metrics = run_metrics(obs, trace, status)
            verified = (status=="completed" and not trace["errors"] and len(trace["thread_ids"])==1
                        and all(obs[k]["state"]=="verified" for k in ("controls_evidence","inventory_evidence","load_evidence"))
                        and metrics["wall_seconds"] is not None and metrics["wall_seconds"]<=plan["seconds_per_role"]
                        and metrics["total_tokens"] is not None and metrics["total_tokens"]<=plan["token_cap_per_role"])
            records.append({"role":worker,"status":status,"metrics":metrics,"verified":verified,"trace_sha256":trace["sha256"],"session_ids":trace["thread_ids"]})
        score, error = None, None
        try:
            if role in ("review","review-clean"):
                report = review_candidate(work, base, prompt)
                stage = json.loads(v4.regular_bytes(receipt,"stage.json")) if (receipt/"stage.json").exists() else None
                additional=json.loads(v4.regular_bytes(receipt,"additional-roots.json")) if (receipt/"additional-roots.json").exists() else None
                clearance=blind_clearance(receipt,review_digest(base,report),report,stage)
                score = review_score(report, stage, base, oracle, role, prior, additional, clearance)
            elif role=="delivery":
                score=delivery_score(work,base,oracle,prompt,trial["case"],receipt,records[0].get("trace_sha256"))
            else:
                score=solve_score(work,base,oracle,prompt,role,receipt,trial["case"])
        except (ValueError,OSError,KeyError,TypeError) as exc:
            error = str(exc)
        try:
            effort=effort_receipt(receipt)
        except (ValueError,OSError,TypeError,KeyError) as exc:
            effort={"error":str(exc)}
        metrics = {}
        # Sum independent role usage once, not parent aggregates plus children.
        for key in ("input_tokens","cached_input_tokens","uncached_input_tokens","output_tokens","reasoning_output_tokens","total_tokens","visible_tool_items","wall_seconds","cost_usd"):
            values = [r["metrics"].get(key) if r["metrics"] else None for r in records]
            metrics[key] = sum(values) if all(v is not None for v in values) else None
        try:
            guide_ok=guide_intact(work,trial["guide_sha256"])
        except (ValueError,OSError):
            guide_ok=False
        try:
            team_result = team_proof(receipt,records,work,{**plan,"team_treatment":trial["arm"]}) if role=="team" else None
        except (ValueError,OSError,KeyError,TypeError) as exc:
            team_result={"state":"invalid","error":str(exc)}
        team_ok=role!="team" or (team_result is not None and team_result.get("state")=="complete-as-reported")
        if not team_ok:
            metrics={k:None for k in metrics}
        results.append({"trial":trial,"roles":records,"role_sum_not_elapsed":metrics,"quality":score,
                        "artifact_error":error,"effort_receipt":effort,"controls_complete_as_reported":all(r["verified"] for r in records) and team_ok and guide_ok, "guide_bytes_intact":guide_ok, "team_receipt_complete_as_reported":team_ok if role=="team" else None,"team_evidence":team_result,
                        "claim_scope":"receipt checks only; actual isolation, route, skill load, role ownership, grading and billing require independent evidence"})
    return {"schema":5,"planned_role_sessions":plan["planned_role_sessions"],"records":results}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command",required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--repo",type=Path,default=Path("."))
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--study-id",required=True)
    p.add_argument("--phase",choices=("review","solve","delivery","team"),default="review")
    p.add_argument("--case",action="append")
    p.add_argument("--repeats",type=int,default=1)
    p.add_argument("--max-calls",type=int,required=True)
    p.add_argument("--seconds",type=int,default=600)
    p.add_argument("--token-cap",type=int,required=True)
    p.add_argument("--seed",type=int,default=20261225)
    for name in ("host","model","reasoning","environment"):
        p.add_argument("--"+name,required=True)
    b=sub.add_parser("blind")
    b.add_argument("study",type=Path)
    b.add_argument("--output",type=Path,required=True)
    b.add_argument("--mapping",type=Path,required=True)
    c = sub.add_parser("collect")
    c.add_argument("study",type=Path)
    args = parser.parse_args()
    value = (prepare(args) if args.command=="prepare" else blind_review(args.study,args.output,args.mapping)
             if args.command=="blind" else collect(args.study))
    print(json.dumps(value,indent=2,ensure_ascii=False))

if __name__=="__main__":
    main()
