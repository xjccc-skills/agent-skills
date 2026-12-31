"""Synthetic offline regression checks, no inference or candidate execution."""
import argparse
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("review_v51", ROOT/"eval.py")
v51 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v51)


class ReviewIntakeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.repo=self.root/"repo"
        self.repo.mkdir()
        self.study=self.root/"study"
        args=argparse.Namespace(repo=self.repo,output=self.study,study_id="v51-test",case=None,
            repeats=1,max_calls=8,seconds=600,token_cap=300000,seed=7,host="synthetic",model="test-model",
            reasoning="high",environment="test")
        bundles={s:{v51.v5.SKILLS[s].split("/")[-1]+"/SKILL.md":s.encode()} for s in ("clean","delivery")}
        self.plan=v51.prepare(args,bundles=bundles)
        self.trial=next(t for t in self.plan["trials"] if t["case"].endswith(":defective") and t["arm"]=="none")
        self.work=self.study/"workspaces"/self.trial["id"]
        self.receipt=self.study/"receipts"/self.trial["id"]
        self.base=v51.supplied(self.trial["case"])[0]

    def tearDown(self):
        self.temp.cleanup()

    def omission(self):
        return dict(kind="omission",severity="minor",evidence_file="test_public.py",
                    evidence_lines=[5,13],missing_path="test_regression.py",
                    evidence="Public tests do not exercise exact lease deadline",
                    recommendation="Add a test for now == deadline")

    def existing(self):
        return dict(kind="existing-code",severity="major",evidence_file="service.py",
                    evidence_lines=[23,26],missing_path=None,evidence="Claim replaces an active lease",
                    recommendation="Return the current snapshot before expiry")

    def report(self,*rows):
        value={"findings":list(rows),"limitations":""}
        (self.work/"REVIEW.json").write_bytes(v51.canonical(value))
        return value

    def get(self):
        return v51.review_intake(self.work,self.base)

    def clearance(self,report,record=None):
        result=record or self.get()
        rows=[{"index":r["index"],**report["findings"][r["index"]]} for r in result["rows"] if not r["reason"]]
        (self.receipt/"redaction.json").write_bytes(v51.canonical({
            "raw_report_sha256":result["raw_report_sha256"],"checked_by":"coordinator",
            "rows":rows,"limitations":report["limitations"]}))

    def issue(self):
        packets=self.root/"blind"
        mapping=self.root/"private.json"
        v51.blind(self.study,packets,mapping)
        return packets,mapping,v51.parse(mapping.read_bytes())["entries"][0]

    def panel(self,entry,rows):
        for suffix in ("a","b"):
            (self.receipt/f"reviewer-{suffix}.json").write_bytes(v51.canonical({
                "reviewer_id":suffix,"blind_id":entry["blind_id"],"packet_sha256":entry["packet_sha256"],
                "redacted_report_sha256":entry["redacted_report_sha256"],"rows":rows}))

    def result(self,packets,mapping):
        return next(r for r in v51.collect(self.study,mapping,packets)["records"] if r["trial"]["id"]==self.trial["id"])

    def test_old_failure_reproduced_and_new_omission_preserved(self):
        base,_,prompt,_,_=v51.v5.case_data(self.trial["case"],"review")
        legacy=self.root/"legacy";legacy.mkdir()
        v51.v5.write_files(legacy,{**base,"TASK.txt":prompt,"REVIEW.json":v51.canonical({
            "findings":[{"severity":"minor","file":"test_regression.py","evidence":"Missing coverage","recommendation":"Add test"}],"limitations":""})})
        with self.assertRaisesRegex(ValueError,"Invalid review finding"):
            v51.v5.review_candidate(legacy,base,prompt)
        self.report(self.omission())
        r=self.get()
        self.assertEqual(r["state"],"structured-pending-adjudication")
        self.assertEqual(r["rows"][0]["state"],"valid-pending-adjudication")
        self.assertEqual(r["raw_report_sha256"],v51.sha((self.work/"REVIEW.json").read_bytes()))

    def test_nonexistent_code_claim_is_invalid(self):
        self.report({**self.existing(),"evidence_file":"test_regression.py","evidence_lines":[4,4]})
        r=self.get()
        self.assertEqual(r["state"],"partial")
        self.assertEqual(r["rows"][0]["reason"],"evidence-file-not-in-frozen-candidate")

    def test_mixed_findings_flow_keeps_valid_and_invalid(self):
        report=self.report(self.existing(),{**self.existing(),"evidence_file":"test_regression.py"},self.omission())
        record=self.get()
        self.assertEqual([r["index"] for r in record["rows"]],[0,1,2])
        self.assertEqual([r["state"] for r in record["rows"]],["valid-pending-adjudication","invalid","valid-pending-adjudication"])
        self.clearance(report,record)
        packets,mapping,entry=self.issue()
        rows=[{"index":0,"verdict":"core","root_id":"duplicate-lease","evidence":"independent code review","scenario":"active lease"},
              {"index":2,"verdict":"additional","root_id":"A-expiry-coverage","evidence":"public tests omit boundary","scenario":"finish at deadline"}]
        self.panel(entry,rows)
        result=self.result(packets,mapping)
        self.assertEqual(result["quality"]["incremental_core_ids"],["duplicate-lease"])
        self.assertEqual(result["quality"]["additional_distinct_roots"],["A-expiry-coverage"])
        self.assertEqual(result["quality"]["invalid_rows"],[1])
        self.assertEqual(result["quality"]["state"],"partial")
        self.assertIsNone(result["quality"]["false_positive"])
        self.assertFalse(result["eligible_complete_as_reported"])
        blind=v51.parse((packets/entry["blind_id"]/"REVIEW.json").read_bytes())
        self.assertEqual([r["index"] for r in blind["findings"]],[0,2])
        self.assertNotIn("trial_id",blind)

    def test_missing_path_and_evidence_boundaries(self):
        for target in ("../test_regression.py","/tmp/test_regression.py","a\\test_regression.py",
                       "test_public.py","./test_regression.py",None):
            with self.subTest(target=target):
                self.report({**self.omission(),"missing_path":target})
                self.assertEqual(self.get()["rows"][0]["state"],"invalid")
        self.report({**self.omission(),"evidence_lines":[True,2]})
        self.assertEqual(self.get()["rows"][0]["reason"],"evidence-lines-out-of-range")
        self.report({**self.omission(),"evidence":" "})
        self.assertEqual(self.get()["rows"][0]["state"],"invalid")
        self.report(self.omission())
        (self.work/"test_regression.py").symlink_to("nonexistent.py")
        self.assertEqual(self.get()["rows"][0]["reason"],"missing-path-present-or-unsafe")

    def test_duplicate_rows_have_no_extra_credit(self):
        self.report(self.omission(),self.omission())
        result=self.get()
        self.assertEqual(result["rows"][1]["reason"],"duplicate-finding")
        self.assertEqual(result["rows"][0]["row_sha256"],result["rows"][1]["row_sha256"])

    def test_whitespace_duplicate_preserves_distinct_raw_row_hashes(self):
        row=self.omission()
        duplicate={**row,"evidence":row["evidence"].replace(" ","  "),
                   "recommendation":row["recommendation"].replace(" ","\t"),
                   "severity":"major","evidence_lines":None}
        self.report(row,duplicate)
        records=self.get()["rows"]
        self.assertEqual(records[0]["state"],"valid-pending-adjudication")
        self.assertEqual(records[1]["reason"],"duplicate-finding")
        self.assertNotEqual(records[0]["row_sha256"],records[1]["row_sha256"])

    def test_unbound_tampering_and_reordered_indices(self):
        report=self.report(self.existing(),self.omission())
        self.clearance(report)
        clearance=v51.read(self.receipt,"redaction.json")
        clearance["rows"].reverse()
        with self.assertRaisesRegex(ValueError,"Unbound"):
            v51.redacted_rows(report,self.get(),clearance)
        self.clearance(report)
        packets,mapping,entry=self.issue()
        data=(packets/entry["blind_id"]/"service.py")
        data.write_bytes(data.read_bytes()+b"\n")
        self.assertIn("packet changed",self.result(packets,mapping)["adjudication_error"])
        self.report(self.existing())
        self.assertIn("intake changed",self.result(packets,mapping)["adjudication_error"])

    def test_unapproved_rewrite_and_missing_clearance(self):
        report=self.report(self.omission())
        packets=self.root/"none";mapping=self.root/"none.json"
        self.assertEqual(v51.blind(self.study,packets,mapping)["issued"],0)
        self.clearance(report)
        clearance=v51.read(self.receipt,"redaction.json")
        clearance["rows"][0]["evidence"]="new evidence"
        with self.assertRaisesRegex(ValueError,"rewrote"):
            v51.redacted_rows(report,self.get(),clearance)
        self.assertTrue(v51.mask_only("actual model ABC and skill XYZ","actual model [REDACTED] and skill [REDACTED]"))
        self.assertFalse(v51.mask_only("abc","abc[REDACTED]"))

    def test_omission_never_core_and_disagreement_unknown(self):
        report=self.report(self.omission())
        self.clearance(report)
        packets,mapping,entry=self.issue()
        row={"index":0,"verdict":"core","root_id":"duplicate-lease","evidence":"proof","scenario":"case"}
        self.panel(entry,[row])
        self.assertIn("Invalid frozen-core",self.result(packets,mapping)["adjudication_error"])
        row.update(verdict="additional",root_id="A-expiry")
        self.panel(entry,[row])
        self.assertEqual(self.result(packets,mapping)["quality"]["state"],"complete-as-reported")
        b=v51.read(self.receipt,"reviewer-b.json")
        b["rows"][0].update(verdict="unknown",root_id=None)
        (self.receipt/"reviewer-b.json").write_bytes(v51.canonical(b))
        r=self.result(packets,mapping)["quality"]
        self.assertEqual(r["state"],"partial")
        self.assertEqual(r["unknown_rows"],[0])
        self.assertIsNone(r["false_positive"])

    def test_reviewer_identity_whitespace_cannot_fake_two_reviewers(self):
        report=self.report(self.omission())
        self.clearance(report)
        packets,mapping,entry=self.issue()
        row={"index":0,"verdict":"additional","root_id":"A-expiry","evidence":"proof","scenario":"case"}
        self.panel(entry,[row])
        for suffix, reviewer_id in (("a","alice"),("b"," alice ")):
            path=self.receipt/f"reviewer-{suffix}.json"
            panel=v51.read(self.receipt,path.name)
            panel["reviewer_id"]=reviewer_id
            path.write_bytes(v51.canonical(panel))
        self.assertIn("not independent",self.result(packets,mapping)["adjudication_error"])

    def test_blind_creation_is_shuffled_before_writing(self):
        self.report(self.omission())
        self.clearance(v51.read(self.work,"REVIEW.json"))
        other=next(t for t in self.plan["trials"] if t["id"]!=self.trial["id"])
        work=self.study/"workspaces"/other["id"]
        receipt=self.study/"receipts"/other["id"]
        report={"findings":[self.omission()],"limitations":""}
        raw=v51.canonical(report)
        (work/"REVIEW.json").write_bytes(raw)
        (receipt/"redaction.json").write_bytes(v51.canonical({"raw_report_sha256":v51.sha(raw),
            "checked_by":"coordinator","rows":[{"index":0,**self.omission()}],"limitations":""}))
        ordered=[t["id"] for t in self.plan["trials"] if t["id"] in (other["id"],self.trial["id"])]
        packets,mapping=self.root/"blind",self.root/"mapping.json"
        with patch.object(v51.secrets,"SystemRandom") as rng:
            rng.return_value.shuffle.side_effect=lambda entries:entries.reverse()
            v51.blind(self.study,packets,mapping)
            rng.return_value.shuffle.assert_called_once()
        self.assertEqual([e["trial_id"] for e in v51.parse(mapping.read_bytes())["entries"]],ordered[::-1])

    def test_plan_four_arms_and_legacy_rejection(self):
        self.assertEqual(len(self.plan["trials"]),8)
        self.assertEqual(set(self.plan["arms"]),set(v51.ARMS))
        for case in self.plan["cases"]:
            cells=[t for t in self.plan["trials"] if t["case"]==case]
            self.assertEqual(len({t["input_sha256"] for t in cells}),1)
        self.assertEqual(v51.load_plan(self.study),self.plan)
        with self.assertRaises(ValueError):
            v51.v5.load_plan(self.study)

    def test_noncanonical_finding_does_not_discard_later_valid_row(self):
        for malformed in (b"1e9999", b'"\\ud800"'):
            raw=(b'{"findings":['+malformed+b','+v51.canonical(self.omission())+b'],"limitations":""}')
            (self.work/"REVIEW.json").write_bytes(raw)
            result=self.get()
            self.assertEqual(result["raw_report_sha256"],v51.sha(raw))
            self.assertEqual(result["state"],"partial")
            self.assertEqual(result["rows"][0],{"index":0,"row_sha256":None,
                "state":"invalid","reason":"noncanonical-finding"})
            self.assertEqual(result["rows"][1]["state"],"valid-pending-adjudication")
            self.assertEqual(result["rows"][1]["row_sha256"],v51.sha(v51.canonical(self.omission())))

    def test_duplicate_json_key_preserves_raw_bytes_and_unknown(self):
        raw=b'{"findings":[],"findings":[],"limitations":""}'
        (self.work/"REVIEW.json").write_bytes(raw)
        result=self.get()
        self.assertEqual(result["state"],"unknown")
        self.assertEqual(result["raw_report_sha256"],v51.sha(raw))
        self.assertIn("Duplicate JSON key",result["error"])


if __name__=="__main__":
    unittest.main()
