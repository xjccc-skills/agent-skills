"""Coordinator-only mutation assessment. Never run on an unreviewed submission.
No model/provider/network calls. The run subcommand is opt-in local Docker only.
"""
import argparse
import json
import os
import selectors
import time
from pathlib import Path
import re
import subprocess
import uuid

from workflow_eval import ROOT, CASES, SOURCE, PUBLIC, regular_bytes, fixtures, digest, bundle_digest
from prepare_three_arm import write_files, write_json

HARNESS = """import json,sys,unittest
sys.path.insert(0,'/case')
class Result(unittest.TestResult):
    def __init__(self): super().__init__(); self.outcomes={}
    def addSuccess(self,t): super().addSuccess(t); self.outcomes[t.id()]='pass'
    def addFailure(self,t,e): super().addFailure(t,e); self.outcomes[t.id()]='fail'
    def addError(self,t,e): super().addError(t,e); self.outcomes[t.id()]='error'
    def addSkip(self,t,e): super().addSkip(t,e); self.outcomes[t.id()]='skip'
    def addExpectedFailure(self,t,e): super().addExpectedFailure(t,e); self.outcomes[t.id()]='skip'
    def addUnexpectedSuccess(self,t): super().addUnexpectedSuccess(t); self.outcomes[t.id()]='error'
r=Result()
unittest.defaultTestLoader.loadTestsFromName('test_regression').run(r)
print('V4_OUTCOMES:'+json.dumps(r.outcomes,sort_keys=True))
sys.exit(0 if r.outcomes and all(v=='pass' for v in r.outcomes.values()) else 1)
"""

def protocol(root):
    data=json.loads(regular_bytes(root,"mutation-protocol.json"))
    if data["schema_version"]!=4 or set(data["cases"])!=set(CASES):
        raise ValueError("Invalid frozen mutation protocol")
    return data

def apply_mutation(reference, mutation):
    files=reference.copy()
    key=mutation["file"]
    old,new=mutation["before"].encode(),mutation["after"].encode()
    if key not in SOURCE or files[key].count(old)!=1 or old==new:
        raise ValueError("Mutation must target exactly one frozen reference location")
    files[key]=files[key].replace(old,new,1)
    return files

def variants(root, case):
    data=fixtures(root,case)
    reference={k:data["reviewer/reference/"+k] for k in SOURCE}
    mutants={m["id"]:apply_mutation(reference,m) for m in protocol(root)["cases"][case]}
    return reference,mutants

def prepare(packet, output, root=ROOT):
    if output.exists() or output.is_symlink() or output.resolve().is_relative_to(root.resolve()) or output.resolve().is_relative_to(packet.resolve()):
        raise ValueError("Use a fresh private output outside source/packet")
    artifact=json.loads(regular_bytes(packet,"artifact.json"))
    case=artifact["case"]
    if case not in CASES or artifact["phase"]!="solve":
        raise ValueError("Expected v4 solver packet")
    hashes=artifact["file_sha256"]
    if set(hashes)!={*SOURCE,"test_regression.py"}:
        raise ValueError("Mutation assessment needs the exact four source modules plus candidate test_regression.py; otherwise unknown")
    source={k:regular_bytes(packet,k) for k in hashes}
    if bundle_digest(source)!=artifact["artifact_sha256"] or any(digest(source[k])!=v for k,v in hashes.items()):
        raise ValueError("Sealed candidate changed")
    data=fixtures(root,case)
    public={k:data["starter/"+k] for k in PUBLIC}
    if any(regular_bytes(packet,k)!=v for k,v in public.items()):
        raise ValueError("Public contract changed")
    reference,mutants=variants(root,case)
    common={**public,"test_regression.py":source["test_regression.py"]}
    packages={"candidate":{k:source[k] for k in SOURCE},"reference":reference,**mutants}
    output.mkdir()
    manifest={"schema_version":4,"case":case,"artifact_sha256":artifact["artifact_sha256"],
              "test_sha256":digest(source["test_regression.py"]),"protocol_sha256":digest(regular_bytes(root,"mutation-protocol.json")),
              "variants":{}}
    for ident,files in packages.items():
        name=output/ident;name.mkdir()
        complete=files|common
        write_files(name,complete)
        # Docker's unprivileged user must be able to read the closed synthetic bundle.
        for f in name.iterdir(): f.chmod(0o444)
        name.chmod(0o555)
        manifest["variants"][ident]={k:digest(v) for k,v in complete.items()}
    write_json(output/"manifest.json",manifest)
    return manifest

def checked_manifest(output, root):
    manifest=json.loads(regular_bytes(output,"manifest.json"))
    if (manifest["schema_version"]!=4 or manifest["case"] not in CASES or
            manifest["protocol_sha256"]!=digest(regular_bytes(root,"mutation-protocol.json"))):
        raise ValueError("Wrong or changed protocol")
    reference,mutants=variants(root,manifest["case"])
    if set(manifest["variants"])!={"candidate","reference",*mutants}:
        raise ValueError("Variant inventory mismatch")
    data=fixtures(root,manifest["case"])
    for ident, hashes in manifest["variants"].items():
        folder=output/ident
        if folder.is_symlink() or set(hashes)!={*SOURCE,*PUBLIC,"test_regression.py"} or set(p.name for p in folder.iterdir())!=set(hashes):
            raise ValueError("Unexpected variant files")
        files={k:regular_bytes(folder,k) for k in hashes}
        if any(digest(v)!=hashes[k] for k,v in files.items()) or digest(files["test_regression.py"])!=manifest["test_sha256"]:
            raise ValueError("Variant bytes changed")
        if any(files[k]!=data["starter/"+k] for k in PUBLIC):
            raise ValueError("Frozen public contract altered")
        if ident!="candidate":
            expected=reference if ident=="reference" else mutants[ident]
            if any(files[k]!=expected[k] for k in SOURCE):
                raise ValueError("Frozen mutant/reference changed")
        else:
            if bundle_digest({k:files[k] for k in (*SOURCE,"test_regression.py")})!=manifest["artifact_sha256"]:
                raise ValueError("Candidate artifact changed")
    return manifest

def classify(records, variant_ids):
    result={}
    base=[records.get(k) for k in ("candidate","reference")]
    def valid(item):
        return item and item.get("status")=="completed" and item.get("exit_code")==0 and item.get("outcomes") and all(v=="pass" for v in item["outcomes"].values())
    portable=all(valid(x) for x in base) and set(base[0]["outcomes"])==set(base[1]["outcomes"])
    base_unknown=any(not x or x.get("status")=="unknown" for x in base)
    ids=set(base[0]["outcomes"]) if portable else set()
    for ident in variant_ids:
        if ident in ("candidate","reference"): continue
        row=records.get(ident)
        if not row or row.get("status")=="unknown" or base_unknown: status="unknown"
        elif not portable: status="invalid-baseline"
        elif row["status"]=="timeout": status="timeout"
        elif row["status"]!="completed" or set(row.get("outcomes") or {})!=ids: status="invalid"
        elif row["exit_code"]==0 and all(v=="pass" for v in row["outcomes"].values()): status="survived"
        elif row["exit_code"]==1 and "fail" in row["outcomes"].values() and set(row["outcomes"].values())<={"pass","fail"}: status="killed"
        else: status="invalid"
        result[ident]=status
    counts={s:list(result.values()).count(s) for s in ("killed","survived","timeout","invalid","invalid-baseline","unknown")}
    assessed=counts["killed"]+counts["survived"]
    return {"portable_baselines":bool(portable),"statuses":result,"counts":counts,
            "kill_rate_valid_only":counts["killed"]/assessed if assessed else None,
            "kill_rate_all_planned":counts["killed"]/len(result) if portable and result else None,
            "claim_scope":"User-side confined test logs, not independent proof of runtime behavior. Baseline failure is not a mutant kill."}

def bounded_docker(command,name,timeout):
    """Bound host capture and wall clock; Docker's own limits are not host output limits."""
    start=time.monotonic()
    raw=bytearray()
    state="completed"
    with subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as proc:
        with selectors.DefaultSelector() as selector:
            selector.register(proc.stdout,selectors.EVENT_READ)
            while selector.get_map():
                remaining=timeout-(time.monotonic()-start)
                if remaining<=0:
                    state="timeout";break
                ready=selector.select(remaining)
                if not ready:
                    state="timeout";break
                chunk=os.read(ready[0][0].fd,65536)
                if not chunk:
                    selector.unregister(proc.stdout);break
                raw.extend(chunk[:max(0,1048576-len(raw))])
                if len(raw)>=1048576:
                    state="output-limit";break
        if state=="completed":
            try:
                code=proc.wait(timeout=max(0.01,timeout-(time.monotonic()-start)))
            except subprocess.TimeoutExpired:
                state="timeout"
        if state!="completed":
            proc.kill();proc.wait()
            cleanup=subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=15,check=False)
            # If engine cannot confirm cleanup, stop rather than launching more containers.
            if cleanup.returncode!=0 and b"No such container" not in cleanup.stderr:
                raise RuntimeError("Docker cleanup did not confirm container removal")
            code=None
    return state,code,bytes(raw),round(time.monotonic()-start,3)

def run(output, image, clearance, receipt, timeout, root=ROOT):
    if not re.fullmatch(r"sha256:[0-9a-f]{64}",image):
        raise ValueError("Require a locally available exact trusted image ID; no pull")
    if timeout<=0 or timeout>120 or receipt.exists() or receipt.is_symlink() or receipt.resolve().is_relative_to(output.resolve()):
        raise ValueError("Require fresh external receipt and timeout <=120 seconds")
    manifest=checked_manifest(output,root)
    approval=json.loads(regular_bytes(clearance.parent,clearance.name))
    if (approval.get("artifact_sha256")!=manifest["artifact_sha256"] or approval.get("test_sha256")!=manifest["test_sha256"]
            or approval.get("manifest_sha256")!=digest(regular_bytes(output,"manifest.json"))
            or approval.get("image")!=image or approval.get("approved") is not True
            or not isinstance(approval.get("review_evidence"),str) or not approval["review_evidence"].strip()):
        raise ValueError("Independent source/test inspection and explicit local clearance required")
    receipt.mkdir()
    records={}
    for ident in manifest["variants"]:
        name="workflow-v4-"+uuid.uuid4().hex
        mount_path=str((output/ident).resolve())
        if "," in mount_path or "\n" in mount_path:
            raise ValueError("Unsafe mount path")
        command=["docker","run","--rm","--pull=never","--name",name,"--network","none","--read-only",
                 "--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","64","--memory","256m",
                 "--cpus","1","--user","65534:65534","--mount",f"type=bind,src={mount_path},dst=/case,readonly",
                 "--workdir","/case","--entrypoint","python3",image,"-I","-B","-c",HARNESS]
        try:
            state,code,raw,wall=bounded_docker(command,name,timeout)
            lines=[l for l in raw.splitlines() if l.startswith(b"V4_OUTCOMES:")]
            outcomes=None
            try:
                if state=="completed" and len(lines)==1:
                    candidate=json.loads(lines[0].split(b":",1)[1])
                    if isinstance(candidate,dict) and candidate and all(isinstance(k,str) and v in ("pass","fail","error","skip") for k,v in candidate.items()):
                        outcomes=candidate
            except (ValueError,TypeError):
                pass
            row={"status":state if state!="completed" else ("completed" if outcomes else "invalid"),
                 "exit_code":code,"outcomes":outcomes,"wall_seconds":wall}
        except OSError as e:
            raw=str(e).encode();row={"status":"unknown","exit_code":None,"outcomes":None,"wall_seconds":None}
        (receipt/(ident+".log")).write_bytes(raw)
        row["log_sha256"]=digest(raw)
        records[ident]=row
    report={"schema_version":4,"manifest_sha256":digest(regular_bytes(output,"manifest.json")),
            "clearance_sha256":digest(regular_bytes(clearance.parent,clearance.name)),"image":image,
            "records":records,"summary":classify(records,manifest["variants"])}
    write_json(receipt/"results.json",report)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest="action",required=True)
    p=sub.add_parser("prepare");p.add_argument("packet",type=Path);p.add_argument("--output",type=Path,required=True)
    p=sub.add_parser("run");p.add_argument("output",type=Path);p.add_argument("--image",required=True);p.add_argument("--clearance",type=Path,required=True);p.add_argument("--receipt",type=Path,required=True);p.add_argument("--timeout",type=int,default=30);p.add_argument("--ack-local-cleared",required=True,action="store_true")
    args=parser.parse_args()
    if args.action=="prepare": result=prepare(args.packet,args.output)
    else: result=run(args.output,args.image,args.clearance,args.receipt,args.timeout)
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
