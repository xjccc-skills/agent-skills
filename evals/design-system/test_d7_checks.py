"""D7 scoring boundaries and local, evidence-bound replay summaries."""
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bench
import replay_queue
from test_bench import fake_browser
from test_semantics import _score, _visible


class PriceChecks(unittest.TestCase):
    def test_only_unambiguous_leading_series_labels_are_ignored(self):
        cart = {"controls": _visible(), "count": _visible("1 件，限购 3 件"), "total": _visible("13 元"),
                "plus": _visible(), "minus": _visible(disabled=True)}
        for text, ok in (
            ("步道记忆 / 01\n山间步道纪念徽章 单价 13 元 / 件", True),
            ("TRAIL MEMORIES / 02 山间步道纪念徽章 13.00 元，限购 3 件", True),
            ("步道记忆 / 01 山间步道纪念徽章 13 元 15 元", False),
            ("步道记忆 / 01 山间步道纪念徽章 13 元 01 元", False),
            ("步道记忆 / 01 山间步道纪念徽章 13 元 限购 3 件 限购 3 件", False),
            ("步道记忆 / 01 山间步道纪念徽章 13 件", False),
            ("步道记忆 / 01 山间步道纪念徽章 113 元", False),
            ("步道记忆 / 01 元 山间步道纪念徽章 13 元", False),
            ("步道记忆 / 01.5 山间步道纪念徽章 13 元", False),
            ("原价 / 01 山间步道纪念徽章 13 元", False),
            ("PRICE / 01 山间步道纪念徽章 13 元", False),
            ("山间步道纪念徽章 13 元 / 01", False),
            ("山间步道纪念徽章 13 元 / 01 元", False),
        ):
            with self.subTest(text=text):
                checks, _ = _score("cart", {**cart, "product": _visible(text)})
                self.assertIs(checks["窄屏直开内容、布局与初始状态"], ok)


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.original = self.root / "source"
        self.recheck = self.root / "recheck"
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(patch("model_hosts.request", side_effect=AssertionError("generation")))
        self.enterContext(patch("vision_hosts.request", side_effect=AssertionError("judging")))

    def export(self):
        self.original.mkdir()
        rows = []
        for case in ("quota", "cart", "trains"):
            for arm in "ABC":
                key = f"{len(rows):016x}"
                checks = {"窄屏直开内容、布局与初始状态": True, "宽屏直开内容、布局与初始状态": True,
                          "按时间排序后行与汇总正确": True, "空格筛选保留当前模式并重算汇总": True,
                          "还原清除草稿与提示": True, **{f"检查{i}": True for i in range(5)}}
                notes = ["私人信息"]
                if arm == "B":
                    if case == "cart":
                        notes.append("product 含多个无法区分的数值，请复核当前数值及其单位")
                        checks["窄屏直开内容、布局与初始状态"] = False
                    if case == "quota":
                        checks["还原清除草稿与提示"] = False
                    if case == "trains":
                        checks["空格筛选保留当前模式并重算汇总"] = False
                if arm == "C" and case == "trains":
                    checks = dict.fromkeys(checks, False)  # Not a failure isolated to filtering.
                rows.append(dict(id=key, model="private-model", case=case, arm=arm, repeat=1,
                                 status="rated", points=sum(checks.values()), checks=json.dumps(checks),
                                 narrow=f"shots/{key}-narrow.png", wide=f"shots/{key}-wide.png",
                                 diagnostics=json.dumps(notes)))
        self.write(rows)
        return rows

    def write(self, rows):
        with (self.original / "scores.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    def test_export_only_does_not_invent_replay_or_copy_content(self):
        self.export()
        path = self.root / "to-check.json"
        args = [str(self.original / "scores.csv"), "--out", str(path), "--expect", "3"]
        self.assertEqual(replay_queue.main(args), 0)
        payload = path.read_text(encoding="utf-8")
        self.assertNotRegex(payload, "private-model|私人信息")
        data = json.loads(payload)
        self.assertEqual(data["comparable"], 0)
        self.assertIn("未复算", data["note"])
        self.assertTrue(all(item["after"] is None and item["delta"] is None for item in data["items"]))
        self.assertEqual({item["case"] for item in data["items"]}, {"cart", "quota", "trains"})
        with self.assertRaises(FileExistsError):
            replay_queue.main(args)
        with self.assertRaisesRegex(ValueError, "批次目录外"):
            replay_queue.main([str(self.original), "--out", str(self.original / "result.json")])
        with self.assertRaisesRegex(ValueError, "预期"):
            replay_queue.report(self.original, expect=13)
        with self.assertRaisesRegex(ValueError, "原始批次"):
            replay_queue.report(self.original, self.recheck)

    def test_inconsistent_scores_duplicates_and_incomplete_groups_are_rejected(self):
        rows = self.export()
        for broken in (rows[:-1], [*rows, rows[0]], [dict(rows[0], points=8), *rows[1:]],
                       [dict(rows[0], narrow=rows[0]["wide"]), *rows[1:]],
                       [dict(rows[0], diagnostics="{}"), *rows[1:]], [dict(rows[0], status="other"), *rows[1:]]):
            self.write(broken)
            with self.assertRaises(ValueError):
                replay_queue.report(self.original)

    def archive(self, render=fake_browser):
        def old_browser(*args):
            result = fake_browser(*args)
            if result["screenshots"]:
                result["checks"]["要求1"] = False
                result["diagnostics"] = ["product 含多个无法区分的数值，请复核当前数值及其单位"]
            return result

        with patch("bench.render", side_effect=old_browser):
            bench.main(["demo", "--suite", "D6", "--tasks", "cart", "--out", str(self.original)])
        plan = json.loads((self.original / "plan.json").read_bytes())
        reference = json.loads((bench.HERE / "d6-reference.json").read_bytes())
        plan.update(scorer="D6.1", sources=reference["sources"])
        summary = dict(json.loads((self.original / "summary.json").read_bytes()), scorer="D6.1")
        manifest = json.loads((self.original / "visual-evidence.json").read_bytes())
        digest = bench.visual_review._digest
        manifest.update(scorer=plan["scorer"], plan_sha256=digest(plan), summary_sha256=digest(summary))
        for name, value in (("plan", plan), ("summary", summary), ("visual-evidence", manifest)):
            bench.publish(self.original / f"{name}.json", value)
        with patch("bench.render", side_effect=render):
            bench.main(["recheck", str(self.original), "--out", str(self.recheck)])
        return plan

    def test_match_complete_batches_and_reject_corrupt_original_or_wrong_plan(self):
        plan = self.archive()
        data = replay_queue.report(self.original, self.recheck)
        self.assertEqual(data["comparable"], 3)
        self.assertTrue(all(item["delta"] == 1 for item in data["items"]))
        with self.assertRaisesRegex(ValueError, "同一批次"):
            replay_queue.report(self.original, self.original)
        answer = self.original / "answers" / (plan["trials"][0]["id"] + ".txt")
        answer.write_bytes(b"<html>changed</html>")
        with self.assertRaisesRegex(ValueError, "原答不匹配"):
            replay_queue.report(self.original, self.recheck)

    def test_altered_recheck_scores_are_rejected(self):
        self.archive()
        scores = self.recheck / "scores.csv"
        scores.write_bytes(scores.read_bytes().replace(b"[]", b"[ ]", 1))
        with self.assertRaisesRegex(ValueError, "已变化"):
            replay_queue.report(self.original, self.recheck)

    def test_missing_rerender_is_not_a_zero_or_a_gain(self):
        def missing(*args):
            if len(args) > 3:
                return dict(version="fixture", error="浏览器检查未完成")
            return fake_browser(*args)

        self.archive(missing)
        data = replay_queue.report(self.original, self.recheck, expect=3)
        self.assertEqual(data["comparable"], 0)
        for item in data["items"]:
            self.assertEqual(item["after"]["status"], "missing")
            self.assertIsNone(item["after"]["points"])
            self.assertIsNone(item["delta"])
