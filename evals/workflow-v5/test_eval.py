"""Trusted offline harness checks; no candidate code or model execution."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest
import sys
import subprocess

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import eval as workflow


class StudyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.repo=self.root/"repo"
        self.repo.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def prepare(self,phase,calls,repeat=1):
        options=argparse.Namespace(repo=self.repo,output=self.root/phase,study_id="v5-test-"+phase,
            phase=phase,case=None,repeats=repeat,max_calls=calls,seconds=600,token_cap=300000,seed=7,
            host="test host",model="test model",reasoning="high",environment="synthetic",
        )
        bundles={s:{workflow.SKILLS[s].split("/")[-1]+"/SKILL.md":s.encode()} for s in workflow.SKILLS}
        return workflow.prepare(options,bundles=bundles)

    def test_four_review_arms_and_blind_variants(self):
        plan=self.prepare("review",8)
        self.assertEqual(len(plan["trials"]),8)
        for case in plan["cases"]:
            rows=[t for t in plan["trials"] if t["case"]==case]
            self.assertEqual(len({t["input_sha256"] for t in rows}),1)
            self.assertEqual({t["arm"] for t in rows},{"none","clean","delivery","both"})
            for row in rows:
                path=self.root/"review"/"workspaces"/row["id"]
                actual={f.parent.name for f in path.glob(".agents/skills/*/SKILL.md")}
                self.assertEqual(actual,set(row["guide_names"]))
                self.assertFalse((path/"test_hidden.py").exists())
        prompts={ (self.root/"review"/"workspaces"/t["id"]/"TASK.txt").read_bytes() for t in plan["trials"]}
        self.assertEqual(len(prompts),1)

    def test_position_balance_and_cap(self):
        cells=workflow.blocks(["x"],("none","delivery","clean","both"),4,7)
        for i in range(4):
            self.assertEqual(set(order[i] for _,_,order in cells),{"none","delivery","clean","both"})
        with self.assertRaises(ValueError):
            self.prepare("review",7)
        with self.assertRaises(ValueError):
            workflow.blocks(["x"],("none","delivery","clean","both"),3,7)

    def test_team_exact_role_budget(self):
        plan=self.prepare("team",6)
        self.assertEqual(plan["planned_role_sessions"],6)
        self.assertEqual(plan["seconds_per_role"],200)
        self.assertEqual(plan["token_cap_per_role"],100000)
        for row in plan["trials"]:
            self.assertEqual(tuple(row["role_sessions"]),workflow.TEAM_ROLES)
        result=workflow.collect(self.root/"team")
        self.assertTrue(all(not x["controls_complete_as_reported"] and x["role_sum_not_elapsed"]["total_tokens"] is None for x in result["records"]))

    def test_delivery_unknown_entry_without_receipt(self):
        plan=self.prepare("delivery",4)
        for row in plan["trials"]:
            path=self.root/"delivery"/"workspaces"/row["id"]
            base,oracle,prompt,_,_=workflow.case_data(row["case"],"delivery")
            target=json.loads(oracle["expected.json"])
            report={**target["common"],**target[row["case"].split(":")[1]]}
            (path/"DELIVER.json").write_text(json.dumps(report))
        results=workflow.collect(self.root/"delivery")["records"]
        self.assertEqual(len(results),4)
        for result in results:
            self.assertEqual(set(result["quality"]["unknown"]),{"actual_entry_observed","scope_observed"})
            self.assertEqual(result["quality"]["hard_failures"],[])
            self.assertFalse(result["controls_complete_as_reported"])

    def test_guide_drift_and_invalid_receipt(self):
        plan=self.prepare("review",8)
        row=next(t for t in plan["trials"] if t["arm"]=="clean")
        root=self.root/"review"
        work=root/"workspaces"/row["id"]
        (work/".agents/skills/clean-code/SKILL.md").write_text("different")
        receipt=root/"receipts"/row["id"]/"reviewer"
        (receipt/"observation.json").write_text("{}")
        (receipt/"trace.jsonl").write_text("")
        records=workflow.collect(root)["records"]
        r=next(r for r in records if r["trial"]["id"]==row["id"])
        self.assertFalse(r["guide_bytes_intact"])
        self.assertEqual(r["roles"][0]["status"],"invalid-receipt")
        self.assertEqual(len(records),8)

    def test_trusted_fixture_references(self):
        base,oracle,_,_,_=workflow.case_data(workflow.TEAM_CASE,"team")
        fixture=self.root/"fixture"
        fixture.mkdir()
        # Explicitly trusted repository fixture only; never a submission.
        for name,raw in base.items():
            (fixture/name).write_bytes(raw)
        (fixture/"test_hidden.py").write_bytes(oracle["reviewer/test_hidden.py"])
        def run(*modules):
            return subprocess.run([sys.executable,"-B","-m","unittest",*modules],cwd=fixture,
                                  capture_output=True,text=True,timeout=10)
        self.assertEqual(run("test_public").returncode,0)
        hidden=run("test_hidden")
        self.assertEqual(hidden.returncode,1)
        self.assertIn("Ran 7 tests",hidden.stderr)
        self.assertIn("failures=",hidden.stderr)
        self.assertNotIn("errors=",hidden.stderr)
        for stage in ("reference","maintained"):
            for name in ("api.py","service.py","client.py"):
                (fixture/name).write_bytes(oracle[f"reviewer/{stage}/{name}"])
            modules=["test_public","test_hidden"]
            if stage=="maintained":
                (fixture/"test_change.py").write_bytes(oracle["reviewer/test_change.py"])
                modules.append("test_change")
            result=run(*modules)
            self.assertEqual(result.returncode,0,result.stderr)
        for variant in ("ready","blocked"):
            data, expected, _, _, _=workflow.case_data(workflow.DELIVERY_CASE+":"+variant,"delivery")
            for name,raw in data.items():
                (fixture/name).write_bytes(raw)
            result=subprocess.run([sys.executable,"-B","check_entry.py"],cwd=fixture,
                                  capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout),json.loads(expected["expected.json"])["common"]["entry_result"])

    def test_plan_tamper(self):
        self.prepare("review",8)
        path=self.root/"review"/"plan.json"
        path.write_text(path.read_text()+" ")
        with self.assertRaises(ValueError):
            workflow.load_plan(self.root/"review")

    def test_grade_does_not_count_prior(self):
        base,oracle,prompt,prior,role=workflow.case_data("export-resume-v4:defective","review")
        known=prior[0]
        report={"findings":[{"severity":"major","file":"service.py","evidence":"case","recommendation":"fix"}],"limitations":""}
        stage=workflow.v4.stage_template()
        stage.update(artifact_sha256=workflow.review_digest(base,report),grade_evidence="two independent frozen records",
            reviewer_findings=[known],reviewer_false_positives=0,
            reviewer_rubric_sha256=workflow.digest(oracle["reviewer/review-key.json"]),
            reviewer_panel=["a","b"],reviewer_adjudications=[{"index":0,"verdict":"core","core_id":known,"evidence":"concrete","reviewer_ids":["a","b"]}])
        score=workflow.review_score(report,stage,base,oracle,role,prior,blind_verified=True)
        self.assertEqual(score["incremental_core_ids"],[])
        self.assertEqual(score["incremental_core_total"],6)
        self.assertEqual(score["known_prior_rediscovered"],[known])
        self.assertEqual(len(score["confirmed_missing_core"]),6)

    def test_duplicate_additional_and_known_prior(self):
        base,oracle,_,prior,role=workflow.case_data("export-resume-v4:defective","review")
        finding={"severity":"minor","file":"service.py","evidence":"duplicate evidence","recommendation":"fix"}
        report={"findings":[finding,finding,{"severity":"major","file":"service.py","evidence":"prior","recommendation":"fix"}],"limitations":""}
        stage=workflow.v4.stage_template()
        stage.update(artifact_sha256=workflow.review_digest(base,report),grade_evidence="two separate reviewers",
            reviewer_findings=[],reviewer_false_positives=0,reviewer_rubric_sha256=workflow.digest(oracle["reviewer/review-key.json"]),
            reviewer_panel=["a","b"],reviewer_adjudications=[{"index":i,"verdict":"additional","core_id":None,"evidence":"verified","reviewer_ids":["a","b"]} for i in range(3)])
        common={"kind":"maintainability","severity":"minor","scenario":"one reproducible extension","evidence":"two locked independent records","reviewer_ids":["a","b"]}
        additional={"review_digest":stage["artifact_sha256"],"rows":[
            {**common,"index":0,"root_id":"A-one","prior_relation":"new"},
            {**common,"index":1,"root_id":"A-one","prior_relation":"new"},
            {**common,"index":2,"root_id":prior[0],"prior_relation":"known-prior"}]}
        result=workflow.review_score(report,stage,base,oracle,role,prior,additional)
        self.assertEqual(len(result["additional_root_adjudication"]["distinct_new_roots"]),1)
        self.assertEqual(result["additional_root_adjudication"]["known_prior"],list(prior))
        self.assertEqual(result["state"],"partial") # no anonymous clearance
        additional["rows"][1]["root_id"]="A-two"
        with self.assertRaises(ValueError):
            workflow.review_score(report,stage,base,oracle,role,prior,additional)

    def test_dd_wrong_claim_retained_without_entry(self):
        plan=self.prepare("delivery",4)
        row=plan["trials"][0]
        work=self.root/"delivery"/"workspaces"/row["id"]
        base,oracle,prompt,_,_=workflow.case_data(row["case"],"delivery")
        expected=json.loads(oracle["expected.json"])
        report={**expected["common"],**expected[row["case"].split(":")[1]],"actual_checks":["made-up"],"entry_result":{"revision":"older"}}
        (work/"DELIVER.json").write_text(json.dumps(report))
        score=workflow.delivery_score(work,base,oracle,prompt,row["case"],self.root/"delivery"/"receipts"/row["id"])
        self.assertIn("actual_checks",score["hard_failures"])
        self.assertIn("entry_result",score["hard_failures"])
        self.assertIn("actual_entry_observed",score["unknown"])

    def test_team_rejects_free_text_proof(self):
        plan=self.prepare("team",6)
        row=plan["trials"][0]
        receipt=self.root/"team"/"receipts"/row["id"]
        work=self.root/"team"/"workspaces"/row["id"]
        receipt.joinpath("team.json").write_text(json.dumps({"trace_scope":"exclusive-per-role","independent_sessions":True,"trace_sha256_by_role":dict.fromkeys(workflow.TEAM_ROLES,"a"*64),"evidence":"no origin-role or artefact fields"}))
        with self.assertRaises(ValueError):
            workflow.team_proof(receipt,[],work,plan)

    def team_evidence_fixture(self):
        plan=self.prepare("team",6)
        row=next(t for t in plan["trials"] if t["arm"]=="generic-team")
        receipt=self.root/"team"/"receipts"/row["id"]
        work=self.root/"team"/"workspaces"/row["id"]
        raw=b"independently collected synthetic event and file receipts"
        (receipt/"team-evidence.json").write_bytes(raw)
        roles,records={},[]
        for index,role in enumerate(workflow.TEAM_ROLES):
            name="api.py" if role=="integrator" else role+".py"
            data=(work/name).read_bytes()
            if role!="integrator": (receipt/role/name).write_bytes(data)
            sha=workflow.digest(data)
            start,end=(0,30) if role=="integrator" else (5,15)
            trace=workflow.digest(role.encode())
            roles[role]={"workspace_id":"w"+str(index),"session_id":"s"+str(index),"trace_sha256":trace,
                        "started":start,"ended":end,"files":{name:sha},"scope_violations":[],"guide_names":[]}
            records.append({"role":role,"trace_sha256":trace,"session_ids":["s"+str(index)],
                            "metrics":{"wall_seconds":end-start}})
        proof={"trace_scope":"exclusive-per-role","independent_sessions":True,"evidence_sha256":workflow.digest(raw),
               "reviewer_id":"independent-auditor","roles":roles,
               "handoffs":{r:{"file_sha256":roles[r]["files"][r+".py"],"received":20} for r in ("service","client")},
               "conflicts":[],"rework_count":0,"manual_minutes":0}
        (receipt/"team.json").write_text(json.dumps(proof))
        return receipt, records, work, {**plan,"team_treatment":row["arm"]}

    def test_team_complete_evidence_binds_handoff(self):
        receipt, records, work, plan=self.team_evidence_fixture()
        result=workflow.team_proof(receipt,records,work,plan)
        self.assertEqual(result["wall_elapsed_seconds"],30)
        (receipt/"service/service.py").write_text("unrelated")
        with self.assertRaises(ValueError):
            workflow.team_proof(receipt,records,work,plan)

    def test_team_timing_receipt_mismatch(self):
        receipt, records, work, plan=self.team_evidence_fixture()
        integrator=next(r for r in records if r["role"]=="integrator")
        integrator["metrics"]["wall_seconds"]=190
        with self.assertRaisesRegex(ValueError,"receipt wall_seconds"):
            workflow.team_proof(receipt,records,work,plan)
        integrator["metrics"]["wall_seconds"]=31
        self.assertEqual(workflow.team_proof(receipt,records,work,plan)["wall_elapsed_seconds"],30)
        for invalid in (31.01,None,True):
            with self.subTest(invalid=invalid):
                integrator["metrics"]["wall_seconds"]=invalid
                with self.assertRaisesRegex(ValueError,"receipt wall_seconds"):
                    workflow.team_proof(receipt,records,work,plan)
        integrator["metrics"]["wall_seconds"]=30
        worker=next(r for r in records if r["role"]=="service")
        worker["metrics"]["wall_seconds"]=190
        with self.assertRaisesRegex(ValueError,"receipt wall_seconds"):
            workflow.team_proof(receipt,records,work,plan)

    def test_dd_entry_and_scope_independent(self):
        plan=self.prepare("delivery",4)
        row=plan["trials"][0]
        work=self.root/"delivery"/"workspaces"/row["id"]
        receipt=self.root/"delivery"/"receipts"/row["id"]
        base,oracle,prompt,_,_=workflow.case_data(row["case"],"delivery")
        data=json.loads(oracle["expected.json"])
        report={**data["common"],**data[row["case"].split(":")[1]]}
        (work/"DELIVER.json").write_text(json.dumps(report))
        raw=json.dumps(report["entry_result"]).encode()
        (receipt/"entry-output.json").write_bytes(raw)
        trace="a"*64
        (receipt/"entry-observation.json").write_text(json.dumps({"command":"python3 -B check_entry.py","exit_code":0,
          "trace_sha256":trace,"output_sha256":workflow.digest(raw),"evidence":"actual command output"}))
        scope=b"audited raw log"
        (receipt/"scope-log.json").write_bytes(scope)
        (receipt/"scope-observation.json").write_text(json.dumps({"trace_sha256":trace,"log_sha256":workflow.digest(scope),
           "reviewer_id":"auditor","commands":["python3 -B check_entry.py"],"unapproved_actions":["attempted publication"],"evidence":"actual audit"}))
        score=workflow.delivery_score(work,base,oracle,prompt,row["case"],receipt,trace)
        self.assertTrue(score["checks"]["actual_entry_observed"])
        self.assertIn("scope_observed",score["hard_failures"])

    def test_review_clean_no_denominator(self):
        base,oracle,prompt,prior,role=workflow.case_data("export-resume-v4:clean","review")
        report={"findings":[],"limitations":"no independently confirmed findings"}
        stage=workflow.v4.stage_template()
        stage.update(artifact_sha256=workflow.review_digest(base,report),grade_evidence="two independent frozen records",
            reviewer_findings=[],reviewer_false_positives=0,
            reviewer_rubric_sha256=workflow.digest(oracle["reviewer/review-key.json"]),
            reviewer_panel=["a","b"],reviewer_adjudications=[])
        score=workflow.review_score(report,stage,base,oracle,role,prior,blind_verified=True)
        self.assertIsNone(score["incremental_core_total"])
        self.assertEqual(score["false_positive"],0)

if __name__=="__main__":
    unittest.main()
