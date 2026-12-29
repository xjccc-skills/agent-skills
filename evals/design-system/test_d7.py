"""D7 prompt boundaries, balanced trials, historical replay and contribution reporting."""
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import bench
import compare_report
from test_bench import fake_browser
import trial
import visual_d7
import visual_review


def plan_for(suite, tasks, repeats=1):
    config = dict(host="demo", models=["one", "two"], browser="chrome", tasks=tasks,
                  effort=None, repeats=repeats, timeout=60)
    return bench.build_plan(config, "a" * 32, suite=suite)


class DesignPapers(unittest.TestCase):
    def test_d6_snapshot_and_all_pre_d7_papers_keep_their_identity(self):
        frozen = json.loads((trial.HERE / "d6-reference.json").read_bytes())
        self.assertEqual(frozen["commit"], "a6f25ca980b14d5f3f28fa6b95a18ede076c5bec")
        self.assertEqual(set(frozen["suites"]), set(trial.PAPER_SUITES) - set(trial.D7_SUITES))
        for suite, ref in frozen["suites"].items():
            plan = plan_for(suite, trial.select_cases(suite))
            self.assertEqual(plan["materials"], ref["materials"])
            for row in plan["trials"]:
                self.assertEqual(row["sha256"], ref["papers"][row["case"]][row["arm"]])
            plan.update(scorer="D6.1", sources=frozen["sources"])
            bench.check_frozen(plan)
            plan["trials"][0]["sha256"] = "a" * 64
            with self.assertRaises(ValueError):
                bench.check_frozen(plan)

    def test_only_one_factor_changes_on_each_step(self):
        entry = trial.excerpt(trial.DESIGN / "SKILL.md", "## First pass").encode()
        state = trial.excerpt(trial.DESIGN / "SKILL.md", "## Check a state change").encode()
        visual = trial.excerpt(trial.DESIGN / "SKILL.md", "## Check the first view").encode()
        for case in trial.CATALOG:
            def payload(suite):
                return tuple(bench.prompt(case, arm, suite) for arm in "BAC")

            b, a, c = payload(trial.D7)
            self.assertEqual(a.replace(entry + b"\n\n", b""), b)
            if case in trial.ALL_CASES:
                self.assertEqual((b, a), tuple(bench.prompt(case, arm, "D6") for arm in "BA"))
            guide = trial.routed_guide(case)
            if guide:
                tip = trial.excerpt(trial.DESIGN / "references" / f"{guide}.md", "## First pass").encode()
                self.assertEqual(c.replace(tip + b"\n\n", b""), a)
            else:
                self.assertEqual(a, c)
            for suite, baseline, first, second in ((trial.CHECK, a, state, visual),
                                                   (trial.REVIEW, c, visual, state)):
                base, one, both = payload(suite)
                self.assertEqual(base, baseline)
                self.assertEqual(one.replace(first + b"\n\n", b""), base)
                self.assertEqual(both.replace(second + b"\n\n", b""), one)
                self.assertNotIn(b"name: design-system", both)
                self.assertNotIn(b"## First pass", both)

    def test_unneeded_guides_are_not_read(self):
        with patch("trial.excerpt", wraps=trial.excerpt) as read:
            bench.prompt("cart", "B", trial.D7)
            read.assert_not_called()
            bench.prompt("cart", "C", trial.D7)
            self.assertEqual(read.call_count, 1)
            bench.prompt("receipt", "C", trial.D7)
            refs = [c.args[0].name for c in read.call_args_list if c.args[0].name != "SKILL.md"]
            self.assertEqual(refs, ["responsive-layout.md"])

    def test_default_excludes_holdouts_and_old_suites_reject_field_tasks(self):
        self.assertEqual(len(trial.papers("seed")), 15)
        for suite in trial.D7_SUITES:
            self.assertEqual(len(trial.select_cases(suite)), 24)
            self.assertEqual(len(trial.papers("seed", suite, "all")), 78)
            self.assertFalse(set(trial.HOLDOUT) & set(trial.select_cases(suite)))
            self.assertEqual(trial.select_cases(suite, "holdout"), ["director", "poster"])
            self.assertEqual(len(trial.select_cases(suite, "field")), 4)
            self.assertEqual(trial.select_cases(suite, "regression"), trial.select_cases("D6"))
        for suite in ("D3", "D5", "D6"):
            with self.assertRaises(ValueError):
                trial.select_cases(suite, "holdout")
            with self.assertRaises(ValueError):
                bench.prompt("poster", "A", suite)

    def test_every_arm_occupies_each_position_once_per_three_rounds(self):
        seen = set()
        for suite in trial.D7_SUITES:
            plan = plan_for(suite, ["receipt", "cart"], 6)
            ids = {r["id"] for r in plan["trials"]}
            self.assertEqual(len(ids), 72)
            self.assertFalse(seen & ids)
            seen.update(ids)
            for model in plan["config"]["models"]:
                for case in plan["config"]["tasks"]:
                    order = [r["arm"] for r in plan["trials"] if r["model"] == model and r["case"] == case]
                    for start in [0, 9]:
                        for pos in range(3):
                            self.assertEqual(sorted(order[start + pos:start + 9:3]), list("ABC"))

    def test_no_holdout_pollution_or_missing_page_imputation(self):
        g = {("x", "stock", 1): dict(A=10, B=8, C=10), ("x", "album", 1): dict(A=6, B=9, C=7),
             ("x", "poster", 1): dict(A=8, B=0, C=9), ("y", "album", 1): dict(A=7, B=5, C=None),
             ("x", "cart", 1): dict(A=9, B=7, C=6)}
        result, page = compare_report.contribution_report(trial.D7, g)
        effect = result["通用入口"]
        self.assertEqual(effect["original"]["paired"], 2)
        self.assertEqual(effect["original"]["delta"], -0.5)
        self.assertEqual(effect["original"]["leave_one_task_out"], [-3, 2])
        self.assertEqual(effect["holdout"]["delta"], 8)
        self.assertNotIn("new", result["触发专项"])
        self.assertEqual(result["同提示对照"]["new"]["delta"], -3)
        self.assertIn("逐题排除", page)
        self.assertEqual(compare_report.contribution_report("D6", g), ({}, ""))


class LocalD7(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(tempfile.TemporaryDirectory())) / "batch"
        self.log = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.browser = self.enterContext(patch("bench.render", side_effect=fake_browser))
        self.enterContext(patch("model_hosts.request", side_effect=AssertionError("network call")))

    def test_cli_explicit_requests_and_budget(self):
        self.enterContext(patch("model_hosts.catalog", return_value=("test", {str(i): None for i in range(8)})))
        for suite in trial.D7_SUITES:
            args = ["run", "--suite", suite, "--host", "codex", "--all", "--repeats", "3",
                    "--effort", "auto", "--out", str(self.out)]
            for selection, n in [([], 1728), (["--set", "field"], 288), (["--set", "holdout"], 144),
                                 (["--tasks", *trial.FIELD, *trial.HOLDOUT], 432), (["--set", "all"], 1872)]:
                self.log.truncate(0)
                self.log.seek(0)
                self.assertEqual(bench.main(args + selection + ["--dry-run"]), 0)
                self.assertIn(f"本次计划 {n} 次", self.log.getvalue())
                with self.assertRaisesRegex(ValueError, "上限"):
                    bench.main(args + selection + ["--max-requests", str(n - 1)])
        self.browser.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_offline_manual_blind_sheet_and_contributions(self):
        self.assertEqual(bench.main(["demo", "--suite", "D7", "--tasks", "receipt", "poster", "cart",
                                     "--out", str(self.out)]), 0)
        self.assertEqual(bench.main(["pack", str(self.out)]), 0)
        summary = json.loads((self.out / "summary.json").read_bytes())
        self.assertEqual(set(summary["sets"]), {"field", "holdout", "new"})
        self.assertEqual(summary["contribution"]["触发专项"]["field"]["paired"], 1)
        self.assertEqual(summary["contribution"]["同提示对照"]["new"]["paired"], 1)
        self.assertEqual(bench.read_plan(self.out)["materials"]["cart"]["parts"]["C"], ["entry"])
        with ZipFile(self.out / "blind.zip") as archive:
            self.assertNotIn("plan.json", archive.namelist())
            self.assertIn(visual_d7.RUBRIC.encode(), archive.read("blind.html"))
            self.assertNotIn(bench.DEMO.encode(), archive.read("blind.html"))
            self.assertNotIn(b"D7", archive.read("blind.html"))
        sheet = self.out / "visual.csv"
        with sheet.open() as f:
            head, *rows = csv.reader(f)
        self.assertEqual(tuple(head[3:-1]), visual_d7.DIMENSIONS)
        with sheet.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(head)
            for row in rows:
                w.writerow([*row[:3], 1, 2, 2, 2, 2, "画面中的数值已核对"])
        self.assertEqual(bench.main(["visual", str(self.out)]), 0)
        with self.assertRaises(ValueError):
            visual_review.check_rerender(self.out)
        data = json.loads((self.out / "visual-summary.json").read_bytes())
        self.assertEqual(data["models"][bench.DEMO]["paired"], 3)
        self.assertEqual(data["sets"]["holdout"]["paired"], 1)
        self.assertEqual(data["contribution"]["通用入口"]["field"]["paired"], 1)
        self.assertEqual(data["contribution"]["同提示对照"]["new"]["paired"], 1)
        self.assertEqual(data["models"][bench.DEMO]["arms"]["A"]["mean_dimensions"]["内容自洽"], 1)

    def test_precision_on_partial_generation_costs(self):
        rows = [dict(status="rated", points=10, input_tokens=3, output_tokens=0, tokens=3, seconds=2),
                dict(status="missing", dispatch="error", points=None, input_tokens=2,
                     output_tokens=None, tokens=None, seconds=8)]
        costs = compare_report._delivery(rows)["cost"]
        self.assertEqual(costs["input_tokens"]["per_rated"], 5)
        self.assertEqual(costs["output_tokens"]["known_total"], 0)
        self.assertIsNone(costs["tokens"]["per_rated"])
        self.assertEqual(costs["seconds"]["known_total"], 10)

    def test_partial_replay_validation_is_distinct_from_complete_coverage(self):
        fake = dict(config=dict(models=["a"], browser="chrome", browser_version="test"),
                    trials=[{}, {}, {}], suite="D6")
        target = self.out.with_name("target")
        records = [({"status": "ok"}, b"<html>page</html>"), ({"status": "error"}, b""), None]
        self.enterContext(patch("bench.read_plan", return_value=fake))
        self.enterContext(patch("bench.read_record", side_effect=records * 3))
        cmd = ["recheck", str(self.out), "--out", str(target), "--dry-run"]
        self.assertEqual(bench.main(cmd + ["--expect-coverage", "1/3"]), 0)
        with self.assertRaisesRegex(ValueError, "实际 1/3"):
            bench.main(cmd + ["--expect-coverage", "2/3"])
        with self.assertRaisesRegex(ValueError, "预期完整原答"):
            bench.main(cmd + ["--expect-answers", "1"])
        self.browser.assert_not_called()
        self.assertFalse(target.exists())

    def test_manual_default_round_trip(self):
        trial.prepare(self.out, "D7-review")
        with self.assertRaisesRegex(ValueError, "状态、分数或证据不完整"):
            trial.score(self.out)
        sheet = self.out / "reviews.csv"
        with sheet.open(newline="") as f:
            header, *rows = csv.reader(f)
        with sheet.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            for row in rows:
                writer.writerow([*row[:2], "rated", 1, 2, 2, 2, 2, "合成回填验证"])
        self.assertEqual(trial.score(self.out)["paired"], 24)
        self.assertEqual((self.out / "set.txt").read_text(), "development")
