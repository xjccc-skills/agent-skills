import json
import unittest

from judge_report import build


def triple(start):
    return {arm: f"{start+i:016x}" for i, arm in enumerate("ABC")}


def votes(group, scores):
    return {key: {"scores": [score] * 5, "note": "色彩 <script>&"}
            for key, score in zip(group.values(), scores, strict=True)}


class JudgeReport(unittest.TestCase):
    def test_review_flags_use_common_judges_without_changing_visual_scores(self):
        x, y = triple(1), triple(4)
        groups = {"artist": {("tasks", 1): x, ("stock", 2): y}}
        results = {
            "left": {**votes(x, [2, 2, 1]), **votes(y, [2, 2, 2])},
            "right": {**votes(x, [2, 1, 2]), **votes(y, [2, 2, 1]), y["A"]: {"error": "缺评"}},
        }
        results["left"][x["A"]]["scores"] = [2, 2, 2, 2, 0]
        summary, page = build(groups, results, {x["A"]: 5, x["B"]: 0, y["B"]: 6})
        prior, _ = build(groups, results)
        for section in ("overall", "models", "judges"):
            self.assertEqual(summary[section], prior[section])
        review = summary["review"]
        self.assertEqual([g["case"] for g in review["low_coverage"]], ["stock"])
        self.assertEqual([g["case"] for g in review["opposing"]], ["tasks"])
        self.assertEqual([g["id"] for g in review["visual_gap"]], [x["A"]])
        self.assertIn("D3 视觉盲评", page)
        self.assertIn("A 组视觉 9.00 分，交互 5 分", page)
        self.assertIn('href="#group-2"', page)
        self.assertIn('id="group-2"', page)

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
