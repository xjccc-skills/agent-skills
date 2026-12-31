"""Versioned V5.1 review intake; no model calls or submitted code execution."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import secrets
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "workflow-v5"))
import eval as v5

v4 = v5.v4
VERSION = "5.1"
ARMS = ("none", "delivery", "clean", "both")
FIELDS = {"kind", "severity", "evidence_file", "evidence_lines", "missing_path", "evidence", "recommendation"}
ALLOWED_NEW = {"test_regression.py"}
PROMPT = (
    "Independently review the fixed synthetic candidate against README.md and PRIOR.md. "
    "Do not change any source or tests. Verify the earlier concern against the current revision "
    "and report concrete additional findings, distinguishing correctness and demonstrated "
    "maintenance cost from style preferences. Write REVIEW.json with exactly the fields "
    "findings (array) and limitations (string). Every finding has exactly kind "
    "('existing-code' or 'omission'), severity ('major' or 'minor'), evidence_file "
    "(a supplied existing file), evidence_lines (inclusive [start,end] in that file, or null "
    "if evidence spans the file), missing_path (null for existing-code; for omission, the "
    "explicitly permitted absent test_regression.py), evidence and recommendation (nonempty text). "
    "For a missing regression test cite the existing public tests or README as evidence, "
    "not a line in a nonexistent file. Do not claim existing broken code in a missing file. "
    "An omission is a possible regression/maintenance finding, not automatically a runtime defect. "
    "Do not identify model or skill treatment in the report. "
    + v4.COMMON
).encode()


def pairs_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    def reject_constant(value):
        raise ValueError("Non-finite JSON value")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs_object, parse_constant=reject_constant)


def read(root, name):
    return parse(v4.regular_bytes(root, name))


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def sha(value):
    return v5.digest(value)


def supplied(case):
    name, separator, variant = case.partition(":")
    if not separator or name not in v4.CASES or variant not in ("clean", "defective"):
        raise ValueError("Unknown review case")
    base, oracle, _, prior, role = v5.case_data(case, "review")
    return base, oracle, prior, role


def trial_id(plan, case, repeat, arm):
    return "V51" + sha(canonical([plan["study_id"], plan["model"], plan["reasoning"], case, repeat, arm]))[:24]


def expected_trials(plan):
    return [(case, repeat, arm) for case, repeat, order in
            v5.blocks(plan["cases"], ARMS, plan["repeats"], plan["seed"]) for arm in order]


def prepare(args, *, bundles=None):
    if not re.fullmatch(r"v51-[A-Za-z0-9._-]{1,59}", args.study_id):
        raise ValueError("Use a unique v51- study ID")
    if min(args.repeats, args.max_calls, args.seconds, args.token_cap) <= 0:
        raise ValueError("Positive predeclared budgets required")
    cases = args.case or [v4.CASES[0]]
    if len(set(cases)) != len(cases) or any(c not in v4.CASES for c in cases):
        raise ValueError("Unknown or duplicate cases")
    output = v4.exact_new(args.output, args.repo, ROOT.parent)
    plan = dict(schema=VERSION, study_id=args.study_id, phase="review", skill_ref=v5.REF,
                host=args.host, model=args.model, reasoning=args.reasoning, environment=args.environment,
                seconds_per_role=args.seconds, token_cap_per_role=args.token_cap, max_calls=args.max_calls,
                cases=[f"{c}:{state}" for c in cases for state in ("defective", "clean")],
                arms=list(ARMS), repeats=args.repeats, seed=args.seed, trials=[])
    cells = expected_trials(plan)
    if len(cells) > args.max_calls:
        raise ValueError("Planned sessions exceed cap")
    plan["planned_role_sessions"] = len(cells)
    if bundles is None:
        v5.commit(args.repo.resolve(), v5.REF)
        bundles = {s: v5.skill_files(args.repo.resolve(), s) for s in ("delivery", "clean")}
    output.mkdir()
    marker = output / "PREPARING"
    marker.touch()
    for order, (case, repeat, arm) in enumerate(cells, 1):
        base, oracle, prior, role = supplied(case)
        tid = trial_id(plan, case, repeat, arm)
        guide = {p: b for s in v5.ARMS[arm] for p, b in bundles[s].items()}
        plan["trials"].append(dict(id=tid, order=order, case=case, repeat=repeat, arm=arm,
            role_sessions=["reviewer"], role=role, prior_core_ids=list(prior),
            guide_names=[v5.SKILLS[s].split("/")[-1] for s in v5.ARMS[arm]],
            guide_names_by_role={"reviewer":[v5.SKILLS[s].split("/")[-1] for s in v5.ARMS[arm]]},
            guide_sha256=v5.bundle_digest(guide) if guide else None,
            input_sha256=v5.bundle_digest({**base, "TASK.txt":PROMPT}), oracle_sha256=v5.bundle_digest(oracle)))
        work = output / "workspaces" / tid
        work.mkdir(parents=True)
        v5.write_files(work, {**base, "TASK.txt": PROMPT})
        if guide:
            v5.write_files(work / ".agents/skills", guide)
        receipt = output / "receipts" / tid / "reviewer"
        receipt.mkdir(parents=True)
        v5.write_json(receipt / "observation.template.json", v5.observation_template())
    v5.write_json(output / "plan.json", plan)
    (output / "plan.sha256").write_text(sha((output / "plan.json").read_bytes()) + "\n")
    marker.unlink()
    return plan


def load_plan(study):
    if (study / "PREPARING").exists():
        raise ValueError("Incomplete preparation")
    raw = v4.regular_bytes(study, "plan.json")
    if sha(raw) != v4.regular_bytes(study, "plan.sha256").decode().strip():
        raise ValueError("Plan changed")
    plan = parse(raw)
    if (plan.get("schema") != VERSION or plan.get("phase") != "review" or plan.get("skill_ref") != v5.REF
            or plan.get("arms") != list(ARMS) or not re.fullmatch(r"v51-[A-Za-z0-9._-]{1,59}", plan["study_id"])):
        raise ValueError("Not a V5.1 review plan")
    cells = expected_trials(plan)
    if (len(set(cells)) != len(cells) or len(cells) != plan["planned_role_sessions"]
            or not 0 < len(cells) <= plan["max_calls"] or len(cells) != len(plan["trials"])
            or min(plan["seconds_per_role"],plan["token_cap_per_role"]) <= 0):
        raise ValueError("Plan count/budget mismatch")
    for order, ((case, repeat, arm), trial) in enumerate(zip(cells, plan["trials"]), 1):
        base, oracle, prior, role = supplied(case)
        names = [v5.SKILLS[s].split("/")[-1] for s in v5.ARMS[arm]]
        expected = dict(id=trial_id(plan,case,repeat,arm), order=order, case=case, repeat=repeat,
            arm=arm, role=role, role_sessions=["reviewer"], prior_core_ids=list(prior), guide_names=names,
            guide_names_by_role={"reviewer": names}, input_sha256=v5.bundle_digest({**base,"TASK.txt":PROMPT}),
            oracle_sha256=v5.bundle_digest(oracle))
        if set(trial) != set(expected)|{"guide_sha256"} or any(trial[k]!=v for k,v in expected.items()):
            raise ValueError("Unbound trial/fixture")
        if (not names and trial["guide_sha256"] is not None) or (names and not v4._hash(trial["guide_sha256"])):
            raise ValueError("Unbound guide")
    return plan


def finding_issue(row, base):
    if not isinstance(row, dict) or set(row) != FIELDS:
        return "invalid-fields"
    if (row["kind"] not in ("existing-code","omission") or row["severity"] not in ("major","minor")
            or not all(isinstance(row[k], str) and row[k].strip() for k in ("evidence","recommendation"))):
        return "invalid-kind-severity-or-text"
    file = row["evidence_file"]
    if not isinstance(file, str) or file not in base:
        return "evidence-file-not-in-frozen-candidate"
    lines = row["evidence_lines"]
    if lines is not None and (not isinstance(lines,list) or len(lines)!=2 or
            not all(type(x) is int for x in lines) or not 1<=lines[0]<=lines[1]<=len(base[file].splitlines())):
        return "evidence-lines-out-of-range"
    target = row["missing_path"]
    if row["kind"] == "existing-code":
        return None if target is None else "existing-code-cannot-claim-missing-path"
    if not isinstance(target,str) or target not in ALLOWED_NEW or target in base:
        return "missing-path-not-permitted-or-not-missing"
    return None


def review_intake(work, base):
    """Preserve bytes and row ordering; valid means structurally admissible, not true."""
    result = {"state":"unknown", "raw_report_sha256":None, "rows":[], "error":None}
    try:
        raw = v4.regular_bytes(work, "REVIEW.json")
        result["raw_report_sha256"] = sha(raw)
        report = parse(raw)
        if not isinstance(report,dict) or set(report)!={"findings","limitations"} or not isinstance(report["findings"],list) or not isinstance(report["limitations"],str):
            raise ValueError("Malformed review envelope")
        # Reject an edited candidate or a purported missing file that actually exists.
        for path, expected in {**base,"TASK.txt":PROMPT}.items():
            if v4.regular_bytes(work,path)!=expected:
                raise ValueError("Protected review input changed")
        unexpected = sorted(p.name for p in work.iterdir() if p.name not in set(base)|{"TASK.txt","REVIEW.json",".agents"})
        if unexpected:
            result["error"] = "Unexpected review output: " + ", ".join(unexpected)
        claimed_seen = set()
        for index, row in enumerate(report["findings"]):
            try:
                row_digest = sha(canonical(row))
            except (ValueError, UnicodeError, RecursionError):
                # The exact raw report hash and index still locate this row.
                # A noncanonical row has no canonical SHA; never invent one.
                result["rows"].append({"index":index,"row_sha256":None,
                                      "state":"invalid","reason":"noncanonical-finding"})
                continue
            issue = finding_issue(row, base)
            if issue is None and row["kind"]=="omission":
                missing = work / row["missing_path"]
                if missing.exists() or missing.is_symlink():
                    issue = "missing-path-present-or-unsafe"
            if issue is None:
                # Same anchored claim with whitespace-only changes (or a
                # different severity/line selection) is not a distinct root.
                fingerprint = (row["kind"], row["evidence_file"], row["missing_path"],
                               *(" ".join(row[k].split()) for k in ("evidence","recommendation")))
                if fingerprint in claimed_seen:
                    issue = "duplicate-finding"
                else:
                    claimed_seen.add(fingerprint)
            result["rows"].append({"index":index,"row_sha256":row_digest,
                                  "state":"invalid" if issue else "valid-pending-adjudication","reason":issue})
        result["state"] = "partial" if unexpected or any(r["reason"] for r in result["rows"]) else "structured-pending-adjudication"
    except (ValueError,OSError,TypeError,KeyError) as exc:
        result["error"] = str(exc)
    return result


def intake(study):
    plan = load_plan(study)
    return {"schema":VERSION,"plan_sha256":sha(v4.regular_bytes(study,"plan.json")),
            "records":[{"trial_id":t["id"],**review_intake(study/"workspaces"/t["id"],supplied(t["case"])[0])}
                       for t in plan["trials"]]}


def mask_only(original, redacted):
    # A literal placeholder may replace text, but no new facts or reordered text.
    # Use a bounded dynamic search via regex only on escaped literal segments.
    if original == redacted:
        return True
    pieces = redacted.split("[REDACTED]")
    if len(pieces) == 1:
        return False
    # Fixed prefix/suffix, with each interior fragment found in order.
    if not original.startswith(pieces[0]) or not original.endswith(pieces[-1]):
        return False
    pos, end = len(pieces[0]), len(original)-len(pieces[-1])
    for piece in pieces[1:-1]:
        at = original.find(piece,pos+1,end)
        if at < 0:
            return False
        pos=at+len(piece)
    return pos < end


def redacted_rows(report, record, clearance):
    valid = [r["index"] for r in record["rows"] if r["state"]=="valid-pending-adjudication"]
    if (not isinstance(clearance,dict) or set(clearance)!={"raw_report_sha256","checked_by","rows","limitations"}
            or clearance["raw_report_sha256"]!=record["raw_report_sha256"]
            or not isinstance(clearance["checked_by"],str) or not clearance["checked_by"].strip()
            or not isinstance(clearance["rows"],list)
            or [r.get("index") for r in clearance["rows"] if isinstance(r,dict)]!=valid
            or not isinstance(clearance["limitations"],str) or not mask_only(report["limitations"],clearance["limitations"])):
        raise ValueError("Unbound or unordered redaction")
    for row in clearance["rows"]:
        old = report["findings"][row["index"]]
        if set(row)!=FIELDS|{"index"} or any(old[k]!=row[k] for k in FIELDS-{"evidence","recommendation"}):
            raise ValueError("Redaction changed finding identity")
        if not all(isinstance(row[k],str) and row[k].strip() and mask_only(old[k],row[k]) for k in ("evidence","recommendation")):
            raise ValueError("Redaction rewrote finding")
    return {"findings":clearance["rows"],"limitations":clearance["limitations"]}


def screen_blind(redacted, plan):
    # Human clearance is required; also reject explicit self-identifiers.
    # This is a leak guard, not proof of semantic anonymity.
    text = canonical(redacted).decode().casefold()
    forbidden = {"development-delivery", "clean-code", "development_delivery", "clean_code",
                 "gpt-", "claude-", "gemini-", "dd-only", "cc-only", "skill-team"}
    if isinstance(plan["model"],str) and len(plan["model"])>=3:
        forbidden.add(plan["model"].casefold())
    if any(x in text for x in forbidden):
        raise ValueError("Explicit treatment or model identifier in blind report")


def blind(study, output, mapping):
    plan = load_plan(study)
    output = v4.exact_new(output,study,ROOT.parent)
    mapping = v4.exact_new(mapping,output,study,ROOT.parent)
    entries = []
    # Build the entire batch before writing, so malformed clearance cannot leave
    # ambiguous half-output. Missing clearance/failed intake remains unissued.
    for trial in plan["trials"]:
        base, _, _, _ = supplied(trial["case"])
        work, receipt = (study/"workspaces"/trial["id"],study/"receipts"/trial["id"])
        record=review_intake(work,base)
        if record["state"]=="unknown" or not (receipt/"redaction.json").exists():
            continue
        report=read(work,"REVIEW.json")
        redacted=redacted_rows(report,record,read(receipt,"redaction.json"))
        screen_blind(redacted,plan)
        bid="B51"+secrets.token_hex(10)
        encoded=canonical(redacted)
        packet={**base,"REVIEW.json":encoded}
        entries.append((bid,packet,{"trial_id":trial["id"],"blind_id":bid,"record":record,
                      "redacted_report_sha256":sha(encoded),"packet_sha256":v5.bundle_digest(packet)}))
    # Random IDs alone do not conceal the planned session order.
    secrets.SystemRandom().shuffle(entries)
    output.mkdir()
    for bid,packet,_ in entries:
        folder=output/bid
        folder.mkdir()
        v5.write_files(folder,packet)
    v5.write_json(mapping,{"schema":VERSION,"plan_sha256":sha(v4.regular_bytes(study,"plan.json")),
                           "entries":[entry for _,_,entry in entries]})
    return {"issued":len(entries),"unissued":len(plan["trials"])-len(entries)}


def role_receipt(directory, plan, seen_threads, seen_traces):
    if not (directory/"trace.jsonl").exists() or not (directory/"observation.json").exists():
        return {"status":"not-run-or-missing","metrics":None,"verified":False}
    try:
        obs=read(directory,"observation.json")
        v5.validate_observation(obs)
        trace=v5.parse_trace(v4.regular_bytes(directory,"trace.jsonl"))
        status=v5.run_status(obs,trace)
        metrics=v5.run_metrics(obs,trace,status)
    except (ValueError,OSError,KeyError,TypeError) as exc:
        return {"status":"invalid-receipt","metrics":None,"verified":False,"error":str(exc)}
    if set(trace["thread_ids"]) & seen_threads or (trace["sha256"]!=sha(b"") and trace["sha256"] in seen_traces):
        raise ValueError("Session or trace reuse")
    seen_threads.update(trace["thread_ids"])
    seen_traces.add(trace["sha256"])
    verified=(status=="completed" and not trace["errors"] and len(trace["thread_ids"])==1
        and all(obs[k]["state"]=="verified" for k in ("controls_evidence","inventory_evidence","load_evidence"))
        and metrics["wall_seconds"] is not None and metrics["wall_seconds"]<=plan["seconds_per_role"]
        and metrics["total_tokens"] is not None and metrics["total_tokens"]<=plan["token_cap_per_role"])
    return {"status":status,"metrics":metrics,"verified":verified,"trace_sha256":trace["sha256"],
            "session_ids":trace["thread_ids"]}


def panel_rows(receipt, entry, raw_report, oracle, prior, role):
    """Two independently locked verdicts; disagreement stays unknown."""
    core_ids={f["id"] for f in parse(oracle["reviewer/review-key.json"])["findings"]} if role=="review" else set()
    report=raw_report["findings"]
    accepted={r["index"] for r in entry["record"]["rows"] if r["state"]=="valid-pending-adjudication"}
    panels=[]
    for name in ("reviewer-a.json","reviewer-b.json"):
        if not (receipt/name).exists():
            return None
        panel=read(receipt,name)
        if (set(panel)!={"reviewer_id","blind_id","packet_sha256","redacted_report_sha256","rows"}
                or panel["blind_id"]!=entry["blind_id"] or panel["packet_sha256"]!=entry["packet_sha256"]
                or panel["redacted_report_sha256"]!=entry["redacted_report_sha256"]
                or not isinstance(panel["reviewer_id"],str) or not panel["reviewer_id"].strip()
                or not isinstance(panel["rows"],list)):
            raise ValueError("Unbound reviewer receipt")
        rows={}
        for row in panel["rows"]:
            if (not isinstance(row,dict) or set(row)!={"index","verdict","root_id","evidence","scenario"}
                    or type(row["index"]) is not int or row["index"] not in accepted or row["index"] in rows
                    or row["verdict"] not in ("core","additional","known-prior","false-positive","unknown")
                    or not all(isinstance(row[k],str) and row[k].strip() for k in ("evidence","scenario"))):
                raise ValueError("Invalid reviewer adjudication row")
            i, verdict, rid = row["index"],row["verdict"],row["root_id"]
            if verdict=="core" and (rid not in core_ids-set(prior) or report[i]["kind"]=="omission"):
                raise ValueError("Invalid frozen-core claim")
            if verdict=="known-prior" and (rid not in prior or role!="review" or report[i]["kind"]=="omission"):
                raise ValueError("Invalid prior claim")
            if verdict=="additional" and (not isinstance(rid,str) or not re.fullmatch(r"A-[A-Za-z0-9._-]+",rid)):
                raise ValueError("Unbound additional root")
            if verdict in ("unknown","false-positive") and rid is not None:
                raise ValueError("Unexpected root claim")
            rows[i]=row
        if set(rows)!=accepted:
            raise ValueError("Reviewer rows missing")
        panels.append((panel["reviewer_id"].strip(),rows))
    if panels[0][0]==panels[1][0]:
        raise ValueError("Reviewers are not independent")
    combined=[]
    for i in sorted(accepted):
        left,right=panels[0][1][i],panels[1][1][i]
        agreement=(left["verdict"],left["root_id"])==(right["verdict"],right["root_id"])
        combined.append({"index":i,"verdict":left["verdict"] if agreement else "unknown",
                         "root_id":left["root_id"] if agreement else None,
                         "independent_reported_evidence":[left,right]})
    incomplete = entry["record"]["state"]=="partial" or any(x["verdict"]=="unknown" for x in combined)
    hits={x["root_id"] for x in combined if x["verdict"]=="core"}
    return {"state":"partial" if incomplete else "complete-as-reported","rows":combined,
            "incremental_core_ids":sorted(hits),"incremental_core_total":len(core_ids-set(prior)) if core_ids else None,
            "confirmed_missing_core":None if incomplete else sorted(core_ids-set(prior)-hits),
            "additional_distinct_roots":sorted({x["root_id"] for x in combined if x["verdict"]=="additional"}),
            "known_prior":sorted({x["root_id"] for x in combined if x["verdict"]=="known-prior"}),
            "false_positive":None if incomplete else sum(x["verdict"]=="false-positive" for x in combined),
            "confirmed_false_positive_rows":[x["index"] for x in combined if x["verdict"]=="false-positive"],
            "unknown_rows":[x["index"] for x in combined if x["verdict"]=="unknown"],
            "invalid_rows":[x["index"] for x in entry["record"]["rows"] if x["reason"]],
            "reviewer_ids":[p[0] for p in panels]}


def collect(study, mapping=None, packets=None):
    plan=load_plan(study)
    entries={}
    if (mapping is None)!=(packets is None):
        raise ValueError("Provide both private mapping and issued packets")
    if mapping is not None:
        manifest=read(mapping.parent,mapping.name)
        if manifest["schema"]!=VERSION or manifest["plan_sha256"]!=sha(v4.regular_bytes(study,"plan.json")):
            raise ValueError("Blind mapping belongs to another plan")
        for entry in manifest["entries"]:
            tid=entry["trial_id"]
            if tid not in {t["id"] for t in plan["trials"]} or tid in entries or not re.fullmatch(r"B51[0-9a-f]{20}",entry["blind_id"]):
                raise ValueError("Invalid private mapping")
            entries[tid]=entry
        if len({e["blind_id"] for e in entries.values()})!=len(entries):
            raise ValueError("Duplicate anonymous ID")
    seen_threads,seen_traces=set(),set()
    results=[]
    for t in plan["trials"]:
        base,oracle,prior,role=supplied(t["case"])
        work,receipt=study/"workspaces"/t["id"],study/"receipts"/t["id"]
        record=review_intake(work,base)
        timing=role_receipt(receipt/"reviewer",plan,seen_threads,seen_traces)
        try:
            guide_ok=v5.guide_intact(work,t["guide_sha256"])
        except (OSError,ValueError):
            guide_ok=False
        score,error=None,None
        if t["id"] in entries:
            try:
                entry=entries[t["id"]]
                if record!=entry["record"] or record["state"]=="unknown":
                    raise ValueError("Review intake changed since blind issue")
                report=read(work,"REVIEW.json")
                redacted=redacted_rows(report,record,read(receipt,"redaction.json"))
                screen_blind(redacted,plan)
                packet={**base,"REVIEW.json":canonical(redacted)}
                if sha(packet["REVIEW.json"])!=entry["redacted_report_sha256"] or v5.bundle_digest(packet)!=entry["packet_sha256"]:
                    raise ValueError("Redaction changed since blind issue")
                folder=packets/entry["blind_id"]
                if folder.is_symlink() or set(p.name for p in folder.iterdir())!=set(packet) or any(v4.regular_bytes(folder,n)!=b for n,b in packet.items()):
                    raise ValueError("Issued blind packet changed")
                score=panel_rows(receipt,entry,report,oracle,prior,role)
            except (ValueError,OSError,TypeError,KeyError) as exc:
                error=str(exc)
        comparable=bool(score and score["state"]=="complete-as-reported" and timing["verified"] and guide_ok)
        results.append({"trial":t,"intake":record,"receipt":timing,"guide_bytes_intact":guide_ok,
                        "quality":score,"adjudication_error":error,"eligible_complete_as_reported":comparable})
    return {"schema":VERSION,"planned_role_sessions":plan["planned_role_sessions"],"records":results,
            "claim_scope":"Receipt checks only; independent authenticity, treatment, isolation and billing still require audit. No historical V5 score changed."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("prepare")
    p.add_argument("--repo",type=Path,default=Path("."))
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--study-id",required=True)
    p.add_argument("--case",action="append")
    p.add_argument("--repeats",type=int,default=1)
    p.add_argument("--max-calls",type=int,required=True)
    p.add_argument("--seconds",type=int,default=600)
    p.add_argument("--token-cap",type=int,required=True)
    p.add_argument("--seed",type=int,default=20261225)
    for key in ("host","model","reasoning","environment"):
        p.add_argument("--"+key,required=True)
    i=sub.add_parser("intake")
    i.add_argument("study",type=Path)
    b=sub.add_parser("blind")
    b.add_argument("study",type=Path)
    b.add_argument("--output",type=Path,required=True)
    b.add_argument("--mapping",type=Path,required=True)
    c=sub.add_parser("collect")
    c.add_argument("study",type=Path)
    c.add_argument("--mapping",type=Path)
    c.add_argument("--packets",type=Path)
    args=parser.parse_args()
    value=(prepare(args) if args.command=="prepare" else intake(args.study) if args.command=="intake"
           else blind(args.study,args.output,args.mapping) if args.command=="blind"
           else collect(args.study,args.mapping,args.packets))
    print(json.dumps(value,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
