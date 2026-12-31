"""Exercise both D7 visual rubrics with isolated synthetic requests and real receipts."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import judge
import test_judge
import visual_d7
import visual_review
from compare_report import write_report
from trial import D7_SUITES, SCORER


def response(scores=None, contradiction=None, **usage):
    data = dict(scores=scores or [2] * 5, narrow="窄屏主按钮清晰", wide="宽屏与标题对齐", contradiction=contradiction)
    return json.dumps(data), usage, "ok"


def read(path):
    return json.loads(path.read_bytes())


class VisualD7(unittest.TestCase):
    def setUp(self):
        # Reuse the exact PNG, plan and dispatch harness used by D3 through D6.
        fx = self.fx = test_judge.Judging()
        self.addCleanup(fx.doCleanups)
        fx.setUp()
        # Start with untouched screenshots, not the D3 human template created by the harness.
        (fx.batch / "visual.csv").unlink()
        self.out = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.baseline, self.extended = self.out / "old", self.out / "new"
        self.diff = self.out / "difference"
        self.compare = ["compare", str(fx.batch), "--baseline", str(self.baseline),
                        "--extended", str(self.extended), "--out", str(self.diff)]

    def independent_runs(self):
        self.fx.publish("D7")
        old = self.fx.args + ["--rubric", "baseline", "--out", str(self.baseline)]
        new = self.fx.args + ["--out", str(self.extended)]
        self.fx.request.return_value = test_judge.OK
        self.assertEqual(judge.main(old), 0)
        self.assertTrue(all(call.args[3] == judge.PROMPT for call in self.fx.request.call_args_list))
        self.fx.request.return_value = response(input_tokens=10, output_tokens=5)
        self.assertEqual(judge.main(new), 0)
        self.fx.request.reset_mock()
        self.fx.catalog.reset_mock()
        return old, new

    def test_all_d7_suites_use_the_same_blind_extended_prompt_and_dimension_order(self):
        self.fx.request.return_value = response([1, 2, 2, 2, 2], "列表已选 2 项，标题却显示 <script>0 项")
        for suite in D7_SUITES:
            self.fx.publish(suite)
            out = self.out / suite
            args = self.fx.args + ["--out", str(out)]
            self.assertEqual(judge.main(args + ["--dry-run"]), 0)
            self.assertFalse(out.exists())
            self.assertEqual(judge.main(args), 0)
            summary = read(out / "judge-summary.json")
            self.assertEqual(summary["config"]["rubric_name"], "extended")
            self.assertTrue(summary["contribution"])
            self.assertEqual(tuple(summary["overall"]["arms"]["B"]["mean_dimensions"]), visual_d7.DIMENSIONS)
            self.assertEqual(summary["overall"]["arms"]["B"]["mean_points"], 9)
            self.assertEqual(len(summary["review"]["contradiction"]), 3)
            self.assertEqual(summary["review"]["contradiction"][0]["dimension"], "内容自洽")
            page = (out / "judge-report.html").read_text()
            self.assertIn("单项贡献", page)
            self.assertIn("待核原文", page)
            self.assertIn("&lt;script&gt;", page)
            self.assertNotIn("<script>", page)
            self.assertIn("操作结果未知", page)
        self.assertEqual(self.fx.request.call_count, 9)
        for call in self.fx.request.call_args_list:
            self.assertEqual(call.args[3:5], (visual_d7.PROMPT, self.fx.images))
            for text in ("Author", "私有诊断", "A 组", self.fx.rows[0]["id"]):
                self.assertNotIn(text, call.args[3])

    def test_nonempty_notes_are_review_candidates_even_when_the_judge_denies_a_conflict(self):
        self.fx.publish("D7")
        self.fx.request.return_value = test_judge.OK
        self.assertEqual(judge.main(self.fx.args + ["--rubric", "baseline", "--out", str(self.baseline)]), 0)
        notes = ["未见明确矛盾", "无法确认"]
        self.fx.request.side_effect = [response([1, 2, 2, 2, 2], note) for note in notes] + [response()]
        self.assertEqual(judge.main(self.fx.args + ["--out", str(self.extended)]), 0)
        self.fx.request.reset_mock()
        review = self.out / "review"
        self.assertEqual(judge.main(["review", str(self.fx.batch), "--judges", str(self.extended),
                                     "--out", str(review)]), 0)
        self.assertEqual(judge.main(self.compare), 0)
        self.fx.request.assert_not_called()
        summary = read(review / "judge-summary.json")
        self.assertEqual(summary["ratings"], read(self.extended / "judge-summary.json")["ratings"])
        self.assertCountEqual([row["evidence"]["critic"] for row in summary["review"]["contradiction"]], notes)
        data = read(self.diff / "rubric-comparison.json")
        self.assertEqual(sum(row["flagged_pages"] for row in data["arms"].values()), 2)
        for path in (review / "judge-report.html", self.diff / "rubric-comparison.html"):
            self.assertIn("包括否认矛盾或无法判断的说明", path.read_text())
        self.assertNotIn("矛盾说明", (self.baseline / "judge-report.html").read_text())

    def test_old_sources_cannot_be_silently_graded_with_the_new_rubric(self):
        self.fx.publish("D6")
        with self.assertRaisesRegex(ValueError, "D7"):
            judge.main(self.fx.args + ["--rubric", "extended"])
        self.fx.request.assert_not_called()

    def test_invalid_contradiction_evidence_is_not_a_vote(self):
        for payload in (response(contradiction="标题与明细矛盾"), response([1] * 5, ""),
                        response([0] * 5, 1), response([0] * 5, "a\nb"), test_judge.OK):
            with self.assertRaises(ValueError):
                judge._rating(json.loads(payload[0]), extended=True)

    def test_failed_invalid_and_partial_counts_are_included_without_imputation(self):
        self.fx.publish("D7")
        self.fx.request.side_effect = [TimeoutError(), ("{}", dict(input_tokens=8, output_tokens=1), "ok"),
                                       response(input_tokens=2)]
        self.assertEqual(judge.main(self.fx.args), 1)
        self.assertEqual(judge.main(self.fx.args + ["--resume"]), 1)
        self.assertEqual(self.fx.request.call_count, 3)
        with ZipFile(self.fx.out / "judge-results.zip") as archive:
            raw = archive.read("judge-summary.json")
            self.assertNotIn(b"started_unix_ms", raw)
            self.assertNotIn(b"elapsed_ms", raw)
            cost = json.loads(raw)["cost"]
            self.assertEqual(cost["issued"], 3)
            self.assertEqual(cost["seconds"]["known"], 3)
            self.assertEqual(cost["tokens"], {"known": 1, "known_total": 9, "total": None})
            self.assertEqual(cost["input_tokens"]["known_total"], 10)

    def test_resume_cannot_change_rubrics_or_reissue_any_vote(self):
        old, new = self.independent_runs()
        for args, label in [(old, "extended"), (new, "baseline")]:
            self.assertEqual(judge.main(args + ["--resume"]), 0)
            switched = self.fx.args + ["--out", args[-1], "--rubric", label, "--resume"]
            with self.assertRaisesRegex(ValueError, "量表"):
                judge.main(switched)
        self.fx.request.assert_not_called()

    def test_interrupted_receipts_reject_invalid_status_and_placeholder_without_summary(self):
        self.fx.publish("D7")
        self.fx.request.side_effect = [response(input_tokens=2, output_tokens=3), KeyboardInterrupt()]
        with self.assertRaises(KeyboardInterrupt):
            judge.main(self.fx.args)
        self.fx.request.reset_mock()
        self.fx.request.side_effect = None
        receipt, = (self.fx.out / "receipts").glob("*.json")
        original = read(receipt)
        self.assertFalse((self.fx.out / "judge-summary.json").exists())
        for change in (dict(outcome="missing"), dict(outcome="invalid"), dict(outcome=None),
                       dict(rating={"error": "失败"}), dict(rating={"error": "未签发"}),
                       dict(outcome="missing", rating={"error": "已签发但未收到评分"}),
                       dict(outcome="invalid", rating={"error": "未签发"})):
            receipt.write_text(json.dumps(dict(original, **change)))
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "评分回执"):
                judge.main(self.fx.args + ["--resume"])
        self.fx.request.assert_not_called()
        receipt.write_text(json.dumps(original))
        self.assertEqual(judge.main(["review", str(self.fx.batch), "--out", str(self.diff)]), 1)
        data = read(self.diff / "judge-summary.json")
        self.assertEqual((data["unissued"], data["cost"]["issued"]), (1, 2))
        self.assertEqual(data["cost"]["tokens"], dict(known=1, known_total=5, total=None))

    def test_changed_published_rating_or_cost_blocks_resume_and_offline_review(self):
        self.fx.publish("D7")
        self.fx.request.side_effect = [response([2, 2, 2, 2, 0], input_tokens=2, output_tokens=3),
                                       ("{}", {}, "ok")]
        self.assertEqual(judge.main(self.fx.args + ["--pause-invalid", "1"]), 1)
        self.fx.request.reset_mock()
        self.fx.request.side_effect = None
        receipt = next(p for p in (self.fx.out / "receipts").glob("*.json") if read(p)["outcome"] == "rated")
        original = read(receipt)
        published = self.fx.out / "judge-summary.json"
        summary = published.read_bytes()
        self.assertEqual(read(published)["unissued"], 1)
        for change in (dict(rating=dict(original["rating"], scores=[2] * 5)),
                       dict(usage=dict(input_tokens=800, output_tokens=300)),
                       dict(usage=dict(input_tokens=3, output_tokens=2))):
            receipt.write_text(json.dumps(dict(original, **change)))
            for args in (self.fx.args + ["--resume", "--dry-run"], self.fx.args + ["--resume"],
                         ["review", str(self.fx.batch), "--out", str(self.diff)]):
                with self.subTest(change=change, args=args), self.assertRaisesRegex(ValueError, "原评审汇总"):
                    judge.main(args)
                self.assertEqual(published.read_bytes(), summary)
                self.assertFalse(self.diff.exists())
        self.fx.request.assert_not_called()
        receipt.write_text(json.dumps(original))
        self.fx.request.return_value = response(input_tokens=4, output_tokens=6)
        self.assertEqual(judge.main(self.fx.args + ["--resume"]), 1)
        self.assertEqual(self.fx.request.call_count, 1)
        self.assertEqual(read(published)["cost"]["issued"], 3)
        self.assertEqual(read(published)["cost"]["tokens"]["known_total"], 15)

    def test_new_dispatch_after_partial_report_does_not_change_previously_published_cost(self):
        self.fx.publish("D7")
        self.fx.request.side_effect = [("{}", dict(input_tokens=1, output_tokens=1), "ok")]
        self.assertEqual(judge.main(self.fx.args + ["--pause-invalid", "1"]), 1)
        self.fx.request.side_effect = [response(input_tokens=2, output_tokens=3), KeyboardInterrupt()]
        with self.assertRaises(KeyboardInterrupt):
            judge.main(self.fx.args + ["--resume"])
        self.fx.request.reset_mock()
        self.assertEqual(judge.main(self.fx.args + ["--resume"]), 1)
        self.fx.request.assert_not_called()
        data = read(self.fx.out / "judge-summary.json")
        self.assertEqual(data["cost"]["issued"], 3)
        self.assertEqual(data["cost"]["tokens"], dict(known=2, known_total=7, total=None))

    def test_comparison_is_offline_and_only_publishes_paired_results(self):
        self.independent_runs()
        self.assertEqual(judge.main(self.compare), 0)
        self.fx.catalog.assert_not_called()
        self.fx.request.assert_not_called()
        self.assertEqual({f.name for f in self.diff.iterdir()}, {"rubric-comparison.html", "rubric-comparison.json"})
        data = read(self.diff / "rubric-comparison.json")
        self.assertEqual((data["paired"], data["planned"]), (1, 1))
        self.assertEqual(data["arms"]["B"]["delta"], 6)
        self.assertEqual(data["cost"]["extended"]["tokens"]["total"], 45)
        self.assertIsNone(data["cost"]["baseline"]["tokens"]["total"])
        self.assertNotIn("私有诊断", str(data))
        self.assertNotIn("identity", str(data))
        self.assertIn("同图量表对照", (self.diff / "rubric-comparison.html").read_text())
        with self.assertRaises(ValueError):
            judge.main(self.compare)

    def test_comparison_rejects_changed_images_labels_and_usage(self):
        self.independent_runs()
        with self.assertRaisesRegex(ValueError, "量表"):
            judge.main(self.compare[:3] + [str(self.extended)] + self.compare[4:])
        shot = self.extended / self.fx.rows[0]["screenshots"][0]
        receipt = next((self.baseline / "receipts").glob("*.json"))
        for path, invalid in ((shot, b"broken"), (receipt, json.dumps(dict(read(receipt), elapsed_ms=False)).encode())):
            original = path.read_bytes()
            path.write_bytes(invalid)
            with self.assertRaises(ValueError):
                judge.main(self.compare)
            self.assertFalse(self.diff.exists())
            path.write_bytes(original)
        self.fx.request.assert_not_called()

    def test_comparison_requires_same_panel_settings(self):
        self.independent_runs()
        alternate = self.out / "alternate"
        args = self.fx.args + ["--out", str(alternate), "--timeout", "90"]
        self.assertEqual(judge.main(args), 0)
        self.fx.request.reset_mock()
        with self.assertRaisesRegex(ValueError, "运行配置"):
            judge.main(self.compare[:5] + [str(alternate)] + self.compare[6:])
        self.fx.request.assert_not_called()

    def test_missing_vote_excludes_whole_judge_for_both_sets_of_three(self):
        def marks(a, b, c):
            return {k: dict(scores=[value] * 5, contradiction=None) for k, value in zip("ABC", (a, b, c))}
        groups = {"artist": {("tasks", 1): {a: a for a in "ABC"}}}
        old = {"x": marks(0, 1, 2), "partial": marks(2, 1, 2)}
        new = {"x": marks(2, 1, 2), "partial": marks(0, 1, 2)}
        new["partial"]["C"] = {"error": "缺评"}
        result = visual_d7.compare(groups, old, new, "D7")
        self.assertEqual(result["groups"][0]["common"], 1)
        self.assertEqual(result["contrasts"]["A-B"]["reversals"], 1)
        self.assertEqual(result["arms"]["A"]["delta"], 10)
        old["x"]["B"] = {"error": "缺评"}
        result = visual_d7.compare(groups, old, new, "D7")
        self.assertEqual(result["paired"], 0)
        self.assertIsNone(result["arms"]["A"]["delta"])

    def test_frozen_d6_receipts_replay_the_original_baseline(self):
        self.fx.frozen_plan("D6", "D6.1")
        write_report(self.fx.batch, self.fx.rows, paper_suite="D6")
        summary = self.fx.batch / "summary.json"
        summary.write_text(json.dumps(dict(read(summary), scorer="D6.1")))
        visual_review.prepare(self.fx.batch, self.fx.rows)
        current = judge._plan

        def previous(*args):
            return dict(current(*args), scorer="D6.1", sources=read(judge.HERE / "d6-reference.json")["judge_sources"])

        with patch("judge._plan", side_effect=previous):
            self.assertEqual(judge.main(self.fx.args), 0)
        for receipt in (self.fx.out / "receipts").glob("*.json"):
            row = read(receipt)
            del row["usage"]
            receipt.write_text(json.dumps(row))
        self.fx.request.reset_mock()
        self.fx.catalog.reset_mock()
        self.assertEqual(judge.main(["review", str(self.fx.batch), "--out", str(self.diff)]), 0)
        data = read(self.diff / "judge-summary.json")
        self.assertEqual((data["scorer"], data["config"]["scorer"]), (SCORER, "D6.1"))
        self.assertEqual(data["rubric_name"], "baseline")
        self.assertIsNone(data["cost"]["tokens"]["total"])
        self.fx.request.assert_not_called()
        self.fx.catalog.assert_not_called()

    def test_archived_d7_panels_keep_cost_and_receipt_validation(self):
        self.fx.frozen_plan("D7", "D7.1")
        with patch("compare_report.SCORER", "D7.1"):
            write_report(self.fx.batch, self.fx.rows, paper_suite="D7")
        visual_review.prepare(self.fx.batch, self.fx.rows)
        current = judge._plan
        sources = read(judge.HERE / "d7-reference.json")["judge_sources"]

        def previous(*args):
            return dict(current(*args), scorer="D7.1", sources=sources)

        with patch("judge._plan", side_effect=previous):
            for name, out, vote in (("baseline", self.baseline, test_judge.OK),
                                    ("extended", self.extended, response(input_tokens=10, output_tokens=5))):
                self.fx.request.return_value = vote
                self.assertEqual(judge.main(self.fx.args + ["--rubric", name, "--out", str(out)]), 0)
        self.fx.request.reset_mock()
        self.fx.catalog.reset_mock()
        receipt = next((self.extended / "receipts").glob("*.json"))
        summary = self.extended / "judge-summary.json"
        for path, field in ((receipt, "usage"), (receipt, "outcome"), (summary, "cost")):
            original = read(path)
            path.write_text(json.dumps({k: v for k, v in original.items() if k != field}))
            with self.assertRaises(ValueError):
                judge.main(self.compare)
            path.write_text(json.dumps(original))
        self.assertEqual(judge.main(self.compare), 0)
        result = read(self.diff / "rubric-comparison.json")
        self.assertEqual(result["cost"]["extended"]["tokens"]["total"], 45)
        self.fx.catalog.assert_not_called()
        self.fx.request.assert_not_called()
