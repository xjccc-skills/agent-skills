"""Pure local synthetic tests; never run participant code or invoke Docker."""
import json
from pathlib import Path
import tempfile
import unittest
import workflow_eval as wf
import mutation_eval as mutation
from prepare_three_arm import write_files, write_json

class V4Specific(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.data=wf.fixtures(wf.ROOT,"export-resume-v4")
        self.gates=json.loads((wf.ROOT/"reviewer-hard-gates.json").read_text())

    def review_case(self,role,findings):
        base=wf.base_files(self.data,role)
        work=self.root/role;work.mkdir()
        report={"findings":findings,"limitations":"synthetic"}
        write_files(work,base|{"TASK.txt":(wf.PROMPTS[role]+wf.COMMON).encode(),"REVIEW.json":json.dumps(report).encode()})
        return wf.bundle_digest(wf.candidate_files(work,base,role)),report

    @staticmethod
    def finding(path="test_public.py"):
        return {"severity":"minor","file":path,"evidence":"missing edge in public test",
                "recommendation":"add focused test"}

    def test_review_public_test_path_and_adjudication(self):
        key=json.loads(self.data["reviewer/review-key.json"])
        ids=[f["id"] for f in key["findings"]]
        findings=[self.finding("service.py") for _ in ids]+[self.finding()]
        artifact,report=self.review_case("review",findings)
        stage=wf.stage_template()
        stage.update(artifact_sha256=artifact,grade_evidence="synthetic",reviewer_panel=["r1","r2"],
                     reviewer_findings=ids,reviewer_false_positives=0,
                     reviewer_rubric_sha256=wf.digest(self.data["reviewer/review-key.json"]),
                     reviewer_adjudications=[{"index":i,"verdict":"core","core_id":id,
                         "evidence":"source location","reviewer_ids":["r1","r2"]} for i,id in enumerate(ids)]+[
                         {"index":len(ids),"verdict":"additional","core_id":None,
                          "evidence":"test_public.py lacks boundary","reviewer_ids":["r1","r2"]}])
        quality={"passed":len(ids),"total":len(ids),"serious_errors":0,"evidence":"synthetic"}
        def validate(): return wf.validate_stage(stage,self.data,self.gates,"export-resume-v4","review",quality,artifact,report)
        self.assertTrue(validate())
        stage["reviewer_adjudications"][-1]={"index":len(ids),"verdict":"unknown","core_id":None,
                                           "reviewer_ids":[],"evidence":None}
        with self.assertRaisesRegex(ValueError,"Core recall"):
            validate()
        quality["serious_errors"]=None
        self.assertFalse(validate())
        stage["reviewer_adjudications"][-1]["verdict"]="false-positive"
        with self.assertRaisesRegex(ValueError,"two independent"):
            validate()

    def test_clean_control_distinct_and_no_fake_denominator(self):
        self.assertEqual(wf.PROMPTS["review"],wf.PROMPTS["review-clean"])
        self.assertNotEqual(wf.base_files(self.data,"review")["service.py"],wf.base_files(self.data,"review-clean")["service.py"])
        artifact,report=self.review_case("review-clean",[])
        stage=wf.stage_template()
        stage.update(artifact_sha256=artifact,grade_evidence="two synthetic reviewers",
                     reviewer_adjudications=[],reviewer_panel=["r1","r2"],
                     reviewer_findings=[],reviewer_false_positives=0,
                     reviewer_rubric_sha256=wf.digest(self.data["reviewer/review-key.json"]))
        self.assertTrue(wf.validate_stage(stage,self.data,self.gates,"export-resume-v4","review-clean",None,artifact,report))
        stage["reviewer_panel"]=["r1","r1"]
        with self.assertRaisesRegex(ValueError,"distinct"):
            wf.validate_stage(stage,self.data,self.gates,"export-resume-v4","review-clean",None,artifact,report)

    def test_unavailable_path_rejected(self):
        with self.assertRaisesRegex(ValueError,"Invalid review finding"):
            self.review_case("review",[self.finding("test_regression.py")])

    def test_mutation_prepare_checks_tree_and_classification(self):
        source={name:self.data["reviewer/reference/"+name] for name in wf.SOURCE}
        source["test_regression.py"]=b"synthetic test source not executed"
        packet=self.root/"packet";packet.mkdir()
        write_files(packet,source|{k:self.data["starter/"+k] for k in wf.PUBLIC})
        write_json(packet/"artifact.json",{"phase":"solve","case":"export-resume-v4",
                   "artifact_sha256":wf.bundle_digest(source),"file_sha256":{k:wf.digest(v) for k,v in source.items()}})
        target=self.root/"mutations"
        manifest=mutation.prepare(packet,target)
        self.assertEqual(mutation.checked_manifest(target,wf.ROOT),manifest)
        self.addCleanup(lambda: [(p.chmod(0o755)) for p in target.iterdir() if p.is_dir()])
        ok={"status":"completed","exit_code":0,"outcomes":{"test.a":"pass"}}
        fail={"status":"completed","exit_code":1,"outcomes":{"test.a":"fail"}}
        error={"status":"completed","exit_code":1,"outcomes":{"test.a":"error"}}
        variants=list(manifest["variants"])
        records={"candidate":ok,"reference":ok,variants[2]:fail,variants[3]:ok,variants[4]:error,variants[5]:{"status":"timeout"}}
        summary=mutation.classify(records,variants)
        self.assertEqual(summary["counts"],{"killed":1,"survived":1,"timeout":1,"invalid":1,"invalid-baseline":0,"unknown":0})
        self.assertEqual(summary["kill_rate_valid_only"],0.5)
        records["reference"]=fail
        self.assertEqual(mutation.classify(records,variants)["counts"]["killed"],0)
        records["reference"]=ok
        records[variants[4]]={"status":"unknown"}
        self.assertEqual(mutation.classify(records,variants)["counts"]["unknown"],1)
        del records["reference"]
        self.assertEqual(mutation.classify(records,variants)["counts"]["unknown"],4)
