import json
import unittest

from judge_report import build
from trial import SCORER


def triple(start):
    return {arm: f"{start+i:016x}" for i, arm in enumerate("ABC")}


def votes(group, scores):
    return {key: {"scores": [score] * 5, "note": "色彩 <script>&"}
            for key, score in zip(group.values(), scores, strict=True)}


class JudgeReport(unittest.TestCase):
    def test_cross_review_links_gaps_and_disagreement_to_unmodified_matched_panels(self):
        x = triple(1)
        groups = {"artist": {("routes", 1): x}}
        results = {"first": votes(x, [1, 2, 2]), "second": votes(x, [1, 2, 2]),
                   "partial": votes(x, [2, 0, 0]), "ARTIST": votes(x, [2, 0, 0])}
        results["first"][x["B"]]["scores"] = [2, 2, 2, 2, 0]
        results["partial"][x["C"]] = {"error": "缺评"}
        points = {x["A"]: 9, x["B"]: 5, x["C"]: 9}
        summary, page = build(groups, results, points, source="D6")
        review = summary["review"]
        self.assertEqual([x["A"]], [item["id"] for item in review["interaction_gap"]])
        self.assertEqual([x["B"]], [item["id"] for item in review["visual_gap"]])
        spread, = review["judge_spread"]
        self.assertEqual((spread["id"], spread["lowest"], spread["highest"], spread["common"]),
                         (x["B"], 8, 10, 2))
        item, = review["reversal"]
        self.assertEqual((item["pair"], item["left_id"], item["right_id"]), ("A-B", x["A"], x["B"]))
        self.assertEqual((item["visual_delta"], item["interaction_delta"]), (-4, 4))
        self.assertIn('href="#paper-' + x["A"] + '"', page)
        self.assertIn('id="paper-' + x["A"] + '"', page)
        self.assertIn("A-B 视觉 -4.00 分，交互 +4 分", page)
        self.assertEqual(summary["overall"]["arms"]["B"]["mean_points"], 9)

    def test_missing_points_and_ties_are_never_contrasts_or_zeroes(self):
        x = triple(1)
        groups = {"artist": {("cart", 1): x}}
        results = {"first": votes(x, [1, 1, 0]), "second": votes(x, [1, 1, 0])}
        results["first"][x["B"]]["scores"] = [2, 2, 2, 1, 0]
        summary, page = build(groups, results, {x["A"]: 8, x["B"]: 10}, source="D5-recheck")
        for flag in ("interaction_gap", "reversal", "visual_gap"):
            self.assertEqual(summary["review"][flag], [])
        self.assertIn("C 组 · 视觉 0.00 分", page)
        self.assertIn("交互 —", page)

    def test_review_flags_use_common_judges_without_changing_visual_scores(self):
        x, y = triple(1), triple(4)
        groups = {"artist": {("tasks", 1): x, ("stock", 2): y}}
        results = {
            "left": {**votes(x, [2, 2, 1]), **votes(y, [2, 2, 1])},
            "right": {**votes(x, [2, 1, 2]), **votes(y, [2, 2, 1]), y["A"]: {"error": "缺评"}},
        }
        results["left"][x["A"]]["scores"] = [2, 2, 2, 2, 0]
        summary, page = build(groups, results, {x["A"]: 5, x["B"]: 0, y["B"]: 6})
        prior, _ = build(groups, results)
        for section in ("overall", "models", "judges"):
            self.assertEqual(summary[section], prior[section])
        self.assertEqual(summary["multi_judge"]["paired"], 1)
        self.assertEqual(summary["multi_judge"]["arms"]["C"]["delta_vs_b"], 0)
        self.assertEqual(summary["overall"]["arms"]["C"]["delta_vs_b"], -2.5)
        review = summary["review"]
        self.assertEqual([g["case"] for g in review["low_coverage"]], ["stock"])
        self.assertEqual([g["case"] for g in review["opposing"]], ["tasks"])
        self.assertEqual([g["id"] for g in review["visual_gap"]], [x["A"]])
        self.assertIn("来源未核验", page)
        self.assertNotIn("D3 视觉盲评", page)
        self.assertIn("A 组视觉 9.00 分，交互 5 分", page)
        self.assertIn('href="#group-2"', page)
        self.assertIn('id="group-2"', page)

    def test_d4_uses_the_same_matched_panel_for_entry_and_guide_effects(self):
        x, y = triple(1), triple(4)
        groups = {"artist": {("tasks", 1): x}, "other": {("stock", 1): y}}
        results = {"critic": votes(x, [1, 0, 2])}
        results["critic"][x["A"]]["scores"][0] = 0
        expected, original = build(groups, results, source="D3")
        summary, page = build(groups, results, source="D4")
        self.assertEqual(summary["overall"]["arms"], expected["overall"]["arms"])
        self.assertEqual(summary["overall"]["contrasts"]["C-B"], expected["overall"]["contrasts"]["C-B"])
        self.assertEqual(summary["overall"]["contrasts"]["C-A"]["delta"], 6)
        self.assertEqual(summary["cases"]["tasks"]["contrasts"]["A-B"]["wins"], 1)
        self.assertIsNone(summary["cases"]["stock"]["contrasts"]["A-B"]["delta"])
        self.assertNotIn("C − A", original)
        self.assertIn("C − B <strong>+10.00</strong>", page)
        for pair, change in (("A − B", "+4.00"), ("C − A", "+6.00")):
            self.assertIn(f"{pair} <strong>{change}</strong>", page)
            self.assertIn(f"{pair} <strong>—</strong>", page)

    def test_lite_tracks_opposing_entry_and_guide_preferences_only_for_matched_panels(self):
        x, y = triple(1), triple(4)
        groups = {"artist": {("tasks", 1): x, ("tasks", 2): y}}
        results = {
            "left": {**votes(x, [2, 1, 1]), **votes(y, [1, 1, 1])},
            "right": {**votes(x, [0, 1, 1]), **votes(y, [2, 0, 1]), y["B"]: {"error": "未签发"}},
        }
        summary, page = build(groups, results, source="D4-lite", paused=["<已暂停>"])
        self.assertEqual(summary["paused"], ["<已暂停>"])
        self.assertEqual(summary["scorer"], SCORER)
        self.assertIn(f"评分器 {SCORER}", page)
        self.assertIn("&lt;已暂停&gt;", page)
        self.assertIn("D4-lite 视觉盲评", page)
        self.assertIn("未签发", page)
        self.assertNotIn("沿用 D3 的评审协议和 B、C 两组题面", page)
        for pair, flag in (("A-B", "opposing_a_b"), ("C-A", "opposing_c_a")):
            self.assertEqual([r["repeat"] for r in summary["review"][flag]], [1])
            self.assertEqual(summary["cases"]["tasks"]["contrasts"][pair]["ties"], 2)
            self.assertEqual(summary["multi_judge"]["contrasts"][pair]["ties"], 1)
        self.assertFalse(summary["review"]["opposing"])
        self.assertEqual(summary["judges"]["left"]["contrasts"]["C-A"]["losses"], 1)
        self.assertEqual(summary["judges"]["right"]["contrasts"]["C-A"]["wins"], 1)

    def test_each_group_counts_once_and_only_complete_panels_vote(self):
        x, y = triple(1), triple(4)
        groups = {"artist": {("tasks", 1): x}, "second": {("stock", 2): y}}
        results = {
            "critic": {**votes(x, [2, 2, 0]), **votes(y, [0, 1, 2])},
            "Second": votes(x, [0, 0, 0]),
            "partial": {**votes(x, [2, 2, 2]), x["B"]: {"error": "无效 <回复>"}},
        }
        summary, page = build(groups, results)
        self.assertEqual(json.loads(json.dumps(summary, allow_nan=False)), summary)
        overall = summary["overall"]
        self.assertEqual((overall["paired"], overall["planned"]), (2, 2))
        self.assertEqual(overall["arms"]["A"]["mean_points"], 2.5)
        self.assertEqual(overall["arms"]["A"]["mean_dimensions"]["层次"], .5)
        self.assertEqual(overall["arms"]["C"]["delta_vs_b"], 0)
        self.assertEqual(summary["models"]["artist"]["arms"]["C"]["mean_points"], 0)
        self.assertEqual(summary["judges"]["Second"]["planned"], 1)
        self.assertEqual(summary["judges"]["partial"]["paired"], 0)
        self.assertEqual(summary["judges"]["critic"]["paired"], 2)
        self.assertIn("最高与最低差 10 分", page)
        self.assertIn("无效 &lt;回复&gt;", page)
        self.assertIn("三卷未评齐", page)
        self.assertIn("色彩 &lt;script&gt;&amp;", page)
        self.assertNotIn("<script>", page)
        self.assertEqual(page.count("<img "), 12)
        self.assertIn(f'src="shots/{y["B"]}-wide.png"', page)

    def test_self_missing_images_and_no_common_judge_produce_no_score(self):
        x, y, z = triple(1), triple(4), triple(7)
        groups = {"creator": {("tasks", 1): x, ("stock", 1): y, ("album", 1): z}}
        results = {"CREATOR": votes(x, [2, 2, 2]),
                   "left": {**votes(z, [2, 1, 0]), z["A"]: {"error": "超时"}},
                   "right": {**votes(z, [0, 1, 2]), z["C"]: {"error": "截断"}}}
        summary, page = build(groups, results)
        stats = summary["overall"]
        self.assertEqual((stats["paired"], stats["planned"]), (0, 3))
        self.assertEqual([g["common"] for g in summary["review"]["low_coverage"]], [0, 0, 0])
        self.assertFalse(summary["review"]["opposing"])
        self.assertEqual(summary["judges"]["CREATOR"]["planned"], 0)
        self.assertIsNone(stats["arms"]["B"]["mean_points"])
        self.assertIsNone(stats["arms"]["C"]["delta_vs_b"])
        self.assertIn("无共同评委", page)
        self.assertNotIn(x["A"], page)
        self.assertNotIn(y["B"], page)
        self.assertEqual(page.count("<img "), 6)
