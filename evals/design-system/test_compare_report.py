import csv
import json
from pathlib import Path
import re
import tempfile
import unittest

from compare_report import write_report
import trial


class ComparisonReport(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name)
        self.rows = []

    def add_triple(self, model, repeat, scores, case="album"):
        for arm, points in zip("ABC", scores, strict=True):
            key = f"{len(self.rows):016x}"
            status = "missing" if points is None else "invalid" if points == "invalid" else "rated"
            checks = {f"检查 {i}": i < points for i in range(10)} if status == "rated" else {}
            self.rows.append(dict(
                id=key, model=model, case=case, repeat=repeat, arm=arm, status=status,
                points=0 if status == "invalid" else points, checks=checks, reason="",
                tokens=0, seconds=1.25, screenshots=[],
            ))

    def report(self):
        write_report(self.out, self.rows)
        return json.loads((self.out / "summary.json").read_text(encoding="utf-8"))["models"]

    def test_pairs_within_model_case_and_repeat_and_distinguishes_zero(self):
        self.add_triple("x", 1, (7, 8, 10))
        self.add_triple("x", 2, (9, 9, "invalid"))
        self.add_triple("x", 1, (5, 5, 5), case="tasks")
        self.add_triple("x", 2, (None, 10, 10), case="tasks")
        self.rows[-1]["seconds"] = None
        self.add_triple("y", 1, (10, 10, None))
        summary = self.report()
        x, y = summary["x"], summary["y"]
        self.assertEqual((x["paired"], x["planned"]), (3, 4))
        self.assertEqual(x["arms"]["A"]["missing"], 1)
        c = x["arms"]["C"]
        self.assertEqual((c["rated"], c["invalid"], c["points"], c["mean_points"]), (3, 1, 15, 5))
        self.assertEqual((c["wins"], c["ties"], c["losses"]), (1, 1, 1))
        self.assertAlmostEqual(c["delta_vs_b"], -7 / 3)
        self.assertEqual((c["tokens"], c["seconds"]), (0, 3.75))
        self.assertEqual(y["paired"], 0)
        for field in ("points", "mean_points", "tokens", "seconds", "delta_vs_b", "wins"):
            self.assertIsNone(y["arms"]["A"][field])

    def test_missing_control_can_reverse_the_direction_of_the_available_contrast(self):
        self.add_triple("x", 1, (5, 6, 7))
        self.add_triple("x", 2, (None, 9, 5))
        stats = self.report()["x"]
        self.assertEqual(stats["arms"]["C"]["delta_vs_b"], 1)
        self.assertEqual(stats["contrasts"]["C-B"], {
            "complete_delta": 1, "available": 2, "excluded_by_third": 1,
            "available_delta": -1.5, "planned_bounds": [-1.5, -1.5],
        })

    def test_bounds_keep_invalid_zero_and_do_not_impute_missing_observations(self):
        self.add_triple("x", 1, (3, "invalid", None))
        self.add_triple("x", 2, (0, None, 6))
        result = self.report()["x"]["contrasts"]["C-B"]
        self.assertEqual(result["available"], 0)
        self.assertIsNone(result["complete_delta"])
        self.assertIsNone(result["available_delta"])
        self.assertEqual(result["planned_bounds"], [-2, 8])

    def test_d4_differences_share_a_complete_denominator(self):
        self.add_triple("x", 1, (6, 4, 9))
        self.add_triple("x", 2, (9, None, 5))
        write_report(self.out, self.rows, paper_suite="D4")
        overall = json.loads((self.out / "summary.json").read_bytes())["overall"]
        contrasts = overall["contrasts"]
        self.assertEqual([contrasts[k]["complete_delta"] for k in ("A-B", "C-A", "C-B")], [2, 3, 5])
        self.assertEqual(contrasts["C-A"]["available_delta"], -0.5)

    def test_invalid_submissions_count_toward_delivery_but_not_page_quality(self):
        for repeat in range(1, 6):
            self.add_triple("x", repeat, (0, "invalid", "invalid"))
        stats = self.report()["x"]
        self.assertEqual(stats["contrasts"]["C-B"]["available"], 5)
        self.assertEqual(stats["arms"]["C"]["ties"], 5)
        self.assertEqual(stats["arms"]["A"]["rated_mean"], 0)
        self.assertIsNone(stats["arms"]["B"]["rated_mean"])
        self.assertEqual(stats["page_quality"]["C-B"], {
            "paired": 0, "delta": None, "wins": None, "ties": None, "losses": None,
        })
        self.assertIn("双方可评 0 组，无法估计", (self.out / "report.html").read_text())

    def test_lite_page_comparisons_keep_real_zeroes_and_do_not_require_third_arm(self):
        self.add_triple("x", 1, (None, 0, 0))
        self.add_triple("x", 2, (2, "invalid", 7))
        self.add_triple("y", 1, (1, 4, 0))
        write_report(self.out, self.rows, paper_suite="D4-lite")
        data = json.loads((self.out / "summary.json").read_bytes())
        quality = data["overall"]["page_quality"]
        self.assertEqual(quality["C-B"], {"paired": 2, "delta": -2, "wins": 0, "ties": 1, "losses": 1})
        self.assertEqual(quality["A-B"]["delta"], -3)
        self.assertEqual(quality["C-A"]["delta"], 2)
        self.assertEqual(data["cases"]["album"]["page_quality"], quality)
        self.assertEqual(data["models"]["x"]["page_quality"]["C-B"]["ties"], 1)

    def test_dispatch_costs_include_invalid_and_failed_but_skip_unissued(self):
        for repeat, points in enumerate((5, "invalid", None, None), 1):
            self.add_triple("x", repeat, (points, None, None))
        for row, state, tokens, seconds in zip(self.rows[::3], ("answered", "answered", "error", "unissued"),
                                              (100, 250, None, None), (3, 7, 12, None), strict=True):
            row.update(dispatch=state, tokens=tokens, seconds=seconds)
        for row in self.rows[1::3] + self.rows[2::3]:
            row.update(dispatch="pending", tokens=None, seconds=None)
        write_report(self.out, self.rows, paused=["<暂停>"])
        data = json.loads((self.out / "summary.json").read_bytes())
        self.assertEqual(data["scorer"], trial.SCORER)
        self.assertEqual(data["paused"], ["<暂停>"])
        page = (self.out / "report.html").read_text()
        self.assertIn(f"评分器 {trial.SCORER}", page)
        self.assertIn("&lt;暂停&gt;", page)
        self.assertNotIn("暂停", (self.out / "blind.html").read_text())
        arm = data["overall"]["arms"]["A"]
        self.assertEqual(arm["delivery_rate"], .25)
        self.assertEqual(arm["dispatch"]["answered"], 2)
        self.assertEqual(arm["dispatch"]["unissued"], 1)
        self.assertEqual(arm["dispatch"]["error"], 1)
        self.assertEqual(arm["cost"]["issued"], 3)
        self.assertEqual(arm["cost"]["error_seconds"], 12)
        self.assertEqual(arm["cost"]["seconds"]["per_rated"], 22)
        self.assertIsNone(arm["cost"]["tokens"]["per_rated"])
        self.assertEqual(arm["cost"]["tokens"]["known_total"], 350)
        self.assertEqual(arm["cost"]["tokens"]["known"], 2)
        self.assertFalse(arm["cost"]["tokens"]["complete"])
        self.assertEqual(data["overall"]["arms"]["B"]["dispatch"]["pending"], 4)
        with (self.out / "scores.csv").open(newline="") as file:
            self.assertEqual([row["dispatch"] for row in csv.DictReader(file)][::3],
                             ["answered", "answered", "error", "unissued"])

    def test_incomplete_telemetry_suppresses_only_affected_total(self):
        self.add_triple("x", 1, ("invalid", 0, 0))
        self.rows[0]["tokens"] = None
        for arm in self.report()["x"]["arms"].values():
            self.assertIsNone(arm["tokens"])
            self.assertEqual((arm["seconds"], arm["points"]), (1.25, 0))

    def test_safe_exports_and_local_screenshots(self):
        self.add_triple("=x<svg>", 1, (8, 10, None))
        self.rows[-1].update(reason="  +<script>", tokens=None)
        path = f"shots/{self.rows[0]['id']}-wide.png"
        self.rows[0]["screenshots"] = [path]
        self.report()
        with (self.out / "scores.csv").open(encoding="utf-8", newline="") as file:
            first, second, last = csv.DictReader(file)
        self.assertEqual((first["model"], first["narrow"], first["wide"]), ("'=x<svg>", "", path))
        self.assertEqual((second["paired"], second["tokens"]), ("False", "0"))
        self.assertEqual((last["points"], last["reason"], last["tokens"]), ("", "'  +<script>", ""))
        page = (self.out / "report.html").read_text(encoding="utf-8")
        for expected in (f'src="{path}"', f'href="{path}"', "检查 9", "&lt;svg&gt;", "&lt;script&gt;"):
            self.assertIn(expected, page)
        self.assertNotIn("<script>", page)
        self.rows[0]["screenshots"] = ["../unsafe.png"]
        with self.assertRaisesRegex(ValueError, "截图"):
            self.report()

    def test_requires_one_row_per_arm(self):
        self.add_triple("x", 1, (1, 2, 3))
        self.rows.append(dict(self.rows[-1], id="f" * 16))
        with self.assertRaisesRegex(ValueError, "重复"):
            self.report()
        del self.rows[-2:]
        with self.assertRaisesRegex(ValueError, "缺卷"):
            self.report()

    def test_blind_gallery_reveals_only_case_id_and_images(self):
        self.add_triple("model-x", 8, (1, 2, None), case="tasks")
        self.add_triple("model-y", 3, (9, "invalid", 10))
        path = f"shots/{self.rows[0]['id']}-narrow.png"
        self.rows[0].update(reason="private", screenshots=[path])
        self.rows.reverse()
        self.report()
        page = (self.out / "blind.html").read_text(encoding="utf-8")
        ids = [f"{n:016x}" for n in (3, 4, 5, 0, 1, 2)]
        self.assertEqual(re.findall("<code>(.*?)</code>", page), ids)
        self.assertEqual(re.findall('href="(.*?)"', page), [path])
        self.assertIn("待办浮窗", page)
        self.assertIn(f'src="{path}"', page)
        for private in ("model-", "private", "A 组", "B 组", "C 组", "检查", "无效", "缺测", "轮", "/ 10"):
            self.assertNotIn(private, page)

    def test_aggregate_counts_only_paired_rows_and_reports_private_diagnostics(self):
        self.add_triple("x", 1, (7, 10, 4))
        self.add_triple("y", 1, (8, 9, 10))
        self.add_triple("x", 1, (10, 10, None), case="stock")
        self.rows[2]["diagnostics"] = ["<hidden> 控件无法操作"]
        self.report()
        data = json.loads((self.out / "summary.json").read_bytes())
        self.assertEqual(data["overall"]["paired"], 2)
        self.assertEqual(data["cases"]["stock"]["paired"], 0)
        self.assertEqual(data["cases"]["album"]["arms"]["C"]["below_six"], 1)
        self.assertEqual(data["overall"]["arms"]["C"]["perfect"], 1)
        self.assertEqual(data["overall"]["arms"]["B"]["points"], 19)
        self.assertIn("&lt;hidden&gt;", (self.out / "report.html").read_text())
        self.assertNotIn("控件无法操作", (self.out / "blind.html").read_text())
        with (self.out / "scores.csv").open(encoding="utf-8", newline="") as file:
            self.assertEqual(json.loads(list(csv.DictReader(file))[2]["diagnostics"]), self.rows[2]["diagnostics"])
