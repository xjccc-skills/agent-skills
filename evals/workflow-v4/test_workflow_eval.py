"""Only synthetic preparation/receipt tests; never call a model or execute its output."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

import workflow_eval as wf


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Synthetic")
        self.git("config", "user.email", "fixture@example.invalid")
        for root in wf.SKILL_ROOTS:
            path = self.repo / root / "SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text("full unrelated synthetic guide\n")
        self.git("add", ".")
        self.git("commit", "-qm", "full")
        self.baseline = self.git("rev-parse", "HEAD").strip()
        for root in wf.SKILL_ROOTS:
            (self.repo / root / "SKILL.md").write_text("lean unrelated synthetic guide\n")
        self.git("add", ".")
        self.git("commit", "-qm", "lean")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True)

    def args(self, **kw):
        base = dict(repo=self.repo, fixtures=wf.ROOT, output=self.root/"study",
                    study_id="v4-smoke-model1-solve", role="solve", case=["export-resume-v4"],
                    repeats=1, seed=2, max_calls=3, budget_seconds=600,
                    mode="project-skills", baseline_ref=self.baseline, candidate_ref="HEAD",
                    host="codex-cli synthetic fixture", model="strong-model", reasoning="high",
                    environment="isolated fixture; no real calls",
                    decision_rule="exploratory; no superiority claim")
        return argparse.Namespace(**(base | kw))

    def make(self, **kw):
        args = self.args(**kw)
        wf.prepare(args)
        return args.output

    @staticmethod
    def load(path):
        return json.loads(path.read_text())

    def observe(self, study, trial, quality=None, trace_id=None):
        target = study/"receipts"/trial["trial_id"]
        obs = wf.observation_template()
        obs["exit_code"] = 0
        obs["wall_seconds"] = 30
        for field in ("controls_evidence", "inventory_evidence", "load_evidence"):
            obs[field] = {"state":"verified","evidence":"synthetic collector fixture only"}
        obs["quality"] = quality
        wf.write_json(target/"observation.json", obs)
        events = [
            {"type":"thread.started", "thread_id":trace_id or trial["trial_id"]},
            {"type":"turn.started"},
            {"type":"turn.completed", "usage":{"input_tokens":100, "cached_input_tokens":50,
                 "output_tokens":10,"reasoning_output_tokens":2}},
        ]
        (target/"trace.jsonl").write_text("".join(json.dumps(e)+"\n" for e in events))

    def test_prepare_separates_model_and_role_and_no_hidden_files(self):
        studies = [self.make(), self.make(role="review", model="mid-model", study_id="v4-smoke-model2-review",
                                         output=self.root/"review")]
        plans = [wf.open_study(s, wf.ROOT)[0] for s in studies]
        for s, plan in zip(studies, plans):
            for row in plan["trials"]:
                files = {f.name for f in (s/"workspaces"/row["trial_id"]).iterdir()}
                self.assertTrue(set(wf.SOURCE).issubset(files))
                self.assertNotIn("reviewer", files)
                self.assertNotIn("test_hidden.py", files)
                self.assertNotIn("CHANGE.md", files)
                self.assertNotIn("plan.json", files)
        self.assertEqual(wf.check_studies(studies, wf.ROOT), 6)
        self.assertEqual(len({t["trial_id"] for p in plans for t in p["trials"]}), 6)

    def test_balanced_three_six_repeats(self):
        for count in (3, 6):
            blocks = wf.balanced_blocks(wf.CASES, count, 10)
            for name in wf.CASES:
                orders = [order for case, _, order in blocks if case == name]
                self.assertEqual(len(set(orders)), count)
                for pos in range(3):
                    self.assertEqual(Counter(order[pos] for order in orders),
                                     {arm:count//3 for arm in wf.ARMS})
        with self.assertRaises(ValueError):
            wf.balanced_blocks(wf.CASES, 2, 1)

    def test_cap_plan_freeze_and_duplicate_ids(self):
        with self.assertRaisesRegex(ValueError, "exceed"):
            wf.prepare(self.args(repeats=3, max_calls=8))
        first = self.make()
        second = self.make(output=self.root/"other", model="other-model")
        with self.assertRaisesRegex(ValueError, "Duplicate study ID"):
            wf.check_studies([first,second], wf.ROOT)
        path = first/"plan.json"
        path.write_text(path.read_text()+"\n")
        with self.assertRaisesRegex(ValueError, "Plan changed"):
            wf.open_study(first, wf.ROOT)

    def test_duplicate_trace_across_model_plans_rejected(self):
        a = self.make()
        b = self.make(study_id="v4-another-study", output=self.root/"another", model="mid-model")
        for study in (a,b):
            trial = self.load(study/"plan.json")["trials"][0]
            self.observe(study, trial, trace_id="same-synthetic-session")
        with self.assertRaisesRegex(ValueError, "reused across"):
            wf.check_studies([a,b], wf.ROOT)

    def test_blind_pack_and_followup_privacy(self):
        study = self.make()
        trial = self.load(study/"plan.json")["trials"][0]
        self.observe(study, trial)
        blind = self.root/"blind"
        mapping = self.root/"private.json"
        self.assertEqual(wf.blind(study, wf.ROOT, blind, mapping), 1)
        private = self.load(mapping)
        self.assertEqual(len(private["entries"]), 3)
        packet = next(blind.iterdir())
        self.assertNotIn("arm", self.load(packet/"artifact.json"))
        self.assertNotIn("model", self.load(packet/"artifact.json"))
        self.assertFalse((packet/"TASK.txt").exists())
        self.assertFalse((packet/"guides").exists())
        self.assertFalse((packet/".agents").exists())
        record = self.root/"lineage.json"
        workspace = self.root/"followup"
        wf.followup(packet,wf.ROOT,workspace,"maintain",record)
        self.assertTrue((workspace/"CHANGE.md").exists())
        self.assertFalse((workspace/"test_change.py").exists())
        self.assertFalse((workspace/"artifact.json").exists())
        self.assertEqual(self.load(record)["source_artifact_sha256"],
                         self.load(packet/"artifact.json")["artifact_sha256"])
        lineage = self.load(record)
        lineage.update(host="codex-cli synthetic", model="strong-model",
                       reasoning="high", budget="600 seconds")
        lineage["observation"]["exit_code"] = 0
        lineage["observation"]["wall_seconds"] = 30
        record.write_text(json.dumps(lineage))
        original_trace = study/"receipts"/trial["trial_id"]/"trace.jsonl"
        with self.assertRaisesRegex(ValueError,"reused solver"):
            wf.collect_followup(record, original_trace, study, mapping, packet, workspace)
        trace = self.root/"followup.jsonl"
        trace.write_text(original_trace.read_text().replace(trial["trial_id"], "new-thread"))
        def collect():
            return wf.collect_followup(record, trace, study, mapping, packet, workspace)
        report = collect()
        self.assertEqual(report["source_artifact_sha256"], lineage["source_artifact_sha256"])
        self.assertIn("metrics", report)
        self.assertFalse(report["submitted_grade_complete"])
        self.assertNotIn("arm", report)
        data = wf.fixtures(wf.ROOT,"export-resume-v4")
        public = wf._tests(data,"starter/test_public.py")
        hidden = wf._tests(data,"reviewer/test_hidden.py") | wf._tests(data,"reviewer/test_change.py")
        lineage["observation"]["quality"] = {"passed":len(public|hidden),"total":len(public|hidden),
            "serious_errors":0,"evidence":"synthetic"}
        lineage["stage"].update(artifact_sha256=report["current_artifact_sha256"],
            test_outcomes={name:"pass" for name in public|hidden},public_passed=len(public),public_total=len(public),
            hidden_passed=len(hidden),hidden_total=len(hidden),serious_failed_names=[],grade_evidence="synthetic")
        record.write_text(json.dumps(lineage))
        self.assertTrue(collect()["submitted_grade_complete"])
        failed = next(iter(public))
        lineage["stage"]["test_outcomes"][failed] = "fail"
        record.write_text(json.dumps(lineage))
        with self.assertRaisesRegex(ValueError, "totals"):
            collect()
        lineage["stage"]["public_passed"] -= 1
        lineage["observation"]["quality"]["passed"] -= 1
        record.write_text(json.dumps(lineage))
        self.assertFalse(collect()["submitted_grade_complete"])
        (workspace/"api.py").write_text("changed")
        with self.assertRaisesRegex(ValueError,"artifact changed|artifact mismatch"):
            collect()
        lineage["host"] = "non-codex"
        record.write_text(json.dumps(lineage))
        with self.assertRaisesRegex(ValueError, "Invalid lineage"):
            collect()
        path = self.root/"coordinator.zip"
        wf.pack(study,wf.ROOT,blind,mapping,path)
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            self.assertIn("mapping.private.json", names)
            self.assertIn("results.json", names)
            self.assertFalse(any("trace.jsonl" in n or ".agents" in n for n in names))
        rubric = self.load(wf.ROOT/"blind-rubric.json")["example_template"]
        score = dict(rubric, blind_id=packet.name, artifact_sha256=self.load(packet/"artifact.json")["artifact_sha256"],
                     reviewer_id="R1")
        score["scores"]["contract"] = 2
        scores = self.root/"scores.json"
        scores.write_text(json.dumps([score]))
        with self.assertRaisesRegex(ValueError,"concrete evidence"):
            wf.pack(study,wf.ROOT,blind,mapping,self.root/"no-evidence.zip",scores)
        score["evidence"]["contract"] = {"path":"api.py","evidence":"synthetic observation"}
        scores.write_text(json.dumps([score]))
        scored = self.root/"scored.zip"
        wf.pack(study,wf.ROOT,blind,mapping,scored,scores)
        with zipfile.ZipFile(scored) as archive:
            coverage = json.loads(archive.read("blind-review-coverage.json"))[packet.name]
        self.assertEqual(coverage["reviewer_count"],1)
        self.assertFalse(coverage["two_reviewers_present"])
        self.assertEqual(coverage["dimension_coverage"]["contract"],1)
        (packet/"api.py").write_text("changed")
        with self.assertRaisesRegex(ValueError,"Blind packet changed"):
            wf.followup(packet,wf.ROOT,self.root/"changed","maintain")
        with self.assertRaisesRegex(ValueError,"Sealed source changed"):
            wf.pack(study,wf.ROOT,blind,mapping,self.root/"rejected.zip")
        self.assertFalse((self.root/"rejected.zip").exists())

    def test_modified_public_tests_and_review_source_fail_sealing(self):
        study = self.make(role="review")
        trial = self.load(study/"plan.json")["trials"][0]
        work = study/"workspaces"/trial["trial_id"]
        self.assertTrue((work/"CANDIDATE.diff").exists())
        self.assertFalse((work/"review-key.json").exists())
        (work/"REVIEW.json").write_text(json.dumps({"findings":[],"limitations":"none"}))
        self.observe(study, trial)
        (work/"api.py").write_text("changed")
        output = self.root/"blind"
        mapping = self.root/"map.json"
        self.assertEqual(wf.blind(study,wf.ROOT,output,mapping),0)
        self.assertIn("changed source", self.load(mapping)["entries"][0]["reason"]
                      if self.load(mapping)["entries"][0]["trial_id"] == trial["trial_id"]
                      else next(row["reason"] for row in self.load(mapping)["entries"] if row["trial_id"] == trial["trial_id"]))

    def test_grade_requires_exact_stage_named_outcomes_and_current_hash(self):
        study = self.make()
        trial = self.load(study/"plan.json")["trials"][0]
        data = wf.fixtures(wf.ROOT,"export-resume-v4")
        public = wf._tests(data,"starter/test_public.py")
        hidden = wf._tests(data,"reviewer/test_hidden.py")
        quality = {"passed":len(public|hidden),"total":len(public|hidden),
                   "serious_errors":0,"evidence":"synthetic scores only"}
        self.observe(study,trial,quality)
        result = wf.aggregate(study,wf.ROOT)
        arm = trial["arm"]
        self.assertEqual(result["workflow_v4"]["per_arm"][arm]["verified_usable"],0)
        work = study/"workspaces"/trial["trial_id"]
        base = wf.base_files(data,"solve")
        stage = wf.stage_template()
        stage.update(artifact_sha256=wf.bundle_digest(wf.candidate_files(work,base,"solve")),
                     test_outcomes={name:"pass" for name in public|hidden},
                     public_passed=len(public),public_total=len(public),
                     hidden_passed=len(hidden),hidden_total=len(hidden),
                     serious_failed_names=[],grade_evidence="synthetic exact outcome evidence")
        filename=study/"receipts"/trial["trial_id"]/"stage.json"
        wf.write_json(filename,stage)
        result=wf.aggregate(study,wf.ROOT)
        # This tests rubric bookkeeping only: it is NOT a real candidate grade.
        self.assertEqual(result["workflow_v4"]["per_arm"][arm]["verified_usable_within_budget"],1)
        self.assertEqual(result["workflow_v4"]["verified_same_quality_within_budget"]["export-resume-v4"]["matched_triples"],0)
        for t in self.load(study/"plan.json")["trials"][1:]:
            self.observe(study,t,quality)
            stage["artifact_sha256"] = wf.bundle_digest(wf.candidate_files(study/"workspaces"/t["trial_id"],base,"solve"))
            wf.write_json(study/"receipts"/t["trial_id"]/"stage.json",stage)
        comparable = wf.aggregate(study,wf.ROOT)["workflow_v4"]["verified_same_quality_within_budget"]["export-resume-v4"]
        self.assertEqual(comparable["matched_triples"],1)
        self.assertEqual(comparable["measured"]["cost_usd"]["observed_triples"],0)
        (work/"api.py").write_text("altered candidate")
        with self.assertRaisesRegex(ValueError,"artifact changed"):
            wf.aggregate(study,wf.ROOT)

    def test_clean_review_complete_partial_absent_are_distinct(self):
        study=self.make(role="review-clean")
        plan=self.load(study/"plan.json")
        for idx,t in enumerate(plan["trials"]):
            self.observe(study,t)
            if idx==2:
                continue
            data=wf.fixtures(wf.ROOT,t["task_id"])
            base=wf.base_files(data,"review-clean")
            work=study/"workspaces"/t["trial_id"]
            findings=[] if idx==0 else [{"severity":"minor","file":"test_public.py",
                       "evidence":"unconfirmed","recommendation":"check edge"}]
            wf.write_json(work/"REVIEW.json",{"findings":findings,"limitations":"synthetic"})
            artifact=wf.bundle_digest(wf.candidate_files(work,base,"review-clean"))
            stage=wf.stage_template()
            stage.update(artifact_sha256=artifact,grade_evidence="synthetic",reviewer_panel=["r1","r2"],
                         reviewer_findings=[],reviewer_false_positives=0,
                         reviewer_rubric_sha256=wf.digest(data["reviewer/review-key.json"]),
                         reviewer_adjudications=[] if idx==0 else [{"index":0,"verdict":"unknown","core_id":None,
                                                                     "evidence":None,"reviewer_ids":[]}])
            wf.write_json(study/"receipts"/t["trial_id"]/"stage.json",stage)
        result=wf.aggregate(study,wf.ROOT)["workflow_v4"]["per_arm"]
        self.assertEqual(result[plan["trials"][0]["arm"]]["grade_unknown"],0)
        self.assertEqual(result[plan["trials"][0]["arm"]]["review_adjudication_complete"],1)
        self.assertEqual(result[plan["trials"][1]["arm"]]["review_adjudication_partial"],1)
        self.assertEqual(result[plan["trials"][1]["arm"]]["review_unknown_findings"],1)
        self.assertEqual(result[plan["trials"][2]["arm"]]["review_adjudication_absent"],1)
        self.assertEqual(result[plan["trials"][2]["arm"]]["grade_unknown"],1)

    def test_partial_review_unknown_is_not_confirmed_rejection(self):
        study=self.make(role="review")
        trial=self.load(study/"plan.json")["trials"][0]
        data=wf.fixtures(wf.ROOT,trial["task_id"])
        keys=self.load(wf.ROOT/trial["task_id"]/"reviewer/review-key.json")["findings"]
        self.observe(study,trial,{"passed":0,"total":len(keys),"serious_errors":None,"evidence":"synthetic unresolved"})
        work=study/"workspaces"/trial["trial_id"]
        wf.write_json(work/"REVIEW.json",{"findings":[{"severity":"major","file":"service.py",
                     "evidence":"unconfirmed possible issue","recommendation":"check"}],"limitations":"pending adjudication"})
        artifact=wf.bundle_digest(wf.candidate_files(work,wf.base_files(data,"review"),"review"))
        stage=wf.stage_template()
        stage.update(artifact_sha256=artifact,grade_evidence="synthetic",reviewer_panel=["r1","r2"],
                     reviewer_findings=[],reviewer_false_positives=0,
                     reviewer_rubric_sha256=wf.digest(data["reviewer/review-key.json"]),
                     reviewer_adjudications=[{"index":0,"verdict":"unknown","core_id":None,
                                              "evidence":None,"reviewer_ids":[]}])
        wf.write_json(study/"receipts"/trial["trial_id"]/"stage.json",stage)
        row=wf.aggregate(study,wf.ROOT)["workflow_v4"]["per_arm"][trial["arm"]]
        self.assertEqual(row["grade_unknown"],1)
        self.assertEqual(row["review_adjudication_partial"],1)
        self.assertEqual(row["known_graded_no_delivery"],0)
        self.assertEqual(row["review_confirmed_rejected"],0)

    def test_maintenance_has_contract_not_hidden_or_reference_tree(self):
        study = self.make(role="maintain")
        trial = self.load(study/"plan.json")["trials"][0]
        files = {f.name for f in (study/"workspaces"/trial["trial_id"]).iterdir()}
        self.assertIn("CHANGE.md", files)
        self.assertNotIn("test_change.py", files)
        self.assertNotIn("reviewer", files)

    def test_missing_and_unattributed_usage_stay_unknown(self):
        study = self.make()
        report = wf.aggregate(study,wf.ROOT)
        for arm in wf.ARMS:
            row = report["workflow_v4"]["per_arm"][arm]
            self.assertEqual(row["missing_receipt"],1)
            self.assertEqual(row["grade_unknown"],1)
            self.assertEqual(row["cost_observed"],0)
        self.assertIn("unknown", wf.rendered(report))
        with self.assertRaises(ValueError):
            wf._usage({"cost_usd":0})

if __name__ == "__main__":
    unittest.main()
