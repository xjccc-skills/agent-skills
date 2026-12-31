"""Preserve D5 papers, isolate D6 material and replay verified private batches offline."""
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bench
from test_bench import fake_browser
import trial


def read(path):
    return json.loads(path.read_bytes())


class Papers(unittest.TestCase):
    def test_pre_d6_materials_and_all_automatic_papers_are_frozen(self):
        archive = read(trial.HERE / "d5-reference.json")
        for suite, ref in archive["suites"].items():
            config = dict(host="demo", models=["fixture"], browser="chrome", tasks=trial.select_cases(suite),
                          effort=None, repeats=1, timeout=60)
            plan = bench.build_plan(config, "0" * 32, suite=suite)
            self.assertEqual(plan["materials"], ref["materials"])
            for row in plan["trials"]:
                self.assertEqual(row["sha256"], ref["papers"][row["case"]][row["arm"]])

    def test_only_c_loads_one_reference_and_b_is_unchanged(self):
        entry = trial.excerpt(trial.DESIGN / "SKILL.md", "## First pass").encode()
        for case, guide in trial.ALL_CASES.items():
            path = trial.DESIGN / "references" / (guide + ".md")
            tip = trial.excerpt(path, "## First pass").encode()
            for current, old in (("D6", "D5"), ("D6-full", "D5-full")):
                with patch("trial.excerpt", wraps=trial.excerpt) as read_section:
                    b = bench.prompt(case, "B", current)
                    read_section.assert_not_called()
                    a = bench.prompt(case, "A", current)
                    self.assertEqual(read_section.call_count, 1)
                    c = bench.prompt(case, "C", current)
                    self.assertEqual([item.args[0] for item in read_section.call_args_list],
                                     [trial.DESIGN / "SKILL.md", trial.DESIGN / "SKILL.md", path])
                self.assertEqual(b, bench.prompt(case, "B", old))
                self.assertEqual(a.replace(entry + b"\n\n", b""), b)
                self.assertEqual(c.replace(tip + b"\n\n", b""), a)
                old_a = bench.prompt(case, "A", old)
                self.assertLess(len(a), len(old_a))
                self.assertLess(len(c) - len(a), len(bench.prompt(case, "C", old)) - len(old_a))

    def test_d6_auto_preview_counts_models_without_dispatch(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        catalog = {f"candidate{i}": None for i in range(11)}
        self.enterContext(patch("model_hosts.catalog", return_value=("v", catalog)))
        request = self.enterContext(patch("model_hosts.request"))
        for suite in trial.D6_SUITES:
            args = ["run", "--host", "codex", "--all", "--effort", "auto", "--suite", suite,
                    "--out", str(root / suite), "--dry-run"]
            for flags, n in [([], 660), (["--set", "original"], 165), (["--set", "new"], 495),
                             (["--exclude", "candidate0"], 600)]:
                with contextlib.redirect_stdout(io.StringIO()) as log:
                    self.assertEqual(bench.main(args + flags), 0)
                    self.assertIn(f"本次计划 {n} 次", log.getvalue())
        request.assert_not_called()
        self.assertEqual(list(root.iterdir()), [])


class Offline(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.root / "original"
        self.out = self.root / "new"
        self.args = ["recheck", str(self.source), "--out", str(self.out)]
        self.log = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.browser = self.enterContext(patch("bench.render", side_effect=fake_browser))
        for module in ("model_hosts", "vision_hosts"):
            for fn in ("catalog", "request"):
                self.enterContext(patch(f"{module}.{fn}", side_effect=AssertionError("host contacted")))

    def archive(self, suite):
        self.assertEqual(bench.main(["demo", "--suite", suite, "--tasks", "stock", "routes",
                                     "--out", str(self.source)]), 0)
        plan = read(self.source / "plan.json")
        plan.update(scorer="D5.1", sources=read(bench.HERE / "d5-reference.json")["sources"])
        summary = dict(read(self.source / "summary.json"), scorer=plan["scorer"])
        digest = bench.visual_review._digest
        manifest = dict(read(self.source / "visual-evidence.json"), scorer=plan["scorer"],
                        summary_sha256=digest(summary), plan_sha256=digest(plan))
        for name, record in (("plan", plan), ("summary", summary), ("visual-evidence", manifest)):
            bench.publish(self.source / f"{name}.json", record)
        self.browser.reset_mock()
        return plan

    def test_replay_preserves_identity_and_does_not_touch_original(self):
        plan = self.archive("D5")
        before = {p: p.read_bytes() for p in self.source.rglob("*") if p.is_file()}
        args = self.args + ["--expect-answers", "6", "--jobs", "2"]
        self.assertEqual(bench.main(args + ["--dry-run"]), 0)
        self.assertIn("可重绘 6/6", self.log.getvalue())
        self.browser.assert_not_called()
        self.assertFalse(self.out.exists())
        self.assertEqual(bench.main(args), 0)
        self.assertEqual(before, {p: p.read_bytes() for p in self.source.rglob("*") if p.is_file()})
        result = read(self.out / "plan.json")
        self.assertEqual((result["suite"], result["source_scorer"], result["scorer"]),
                         ("D5-recheck", "D5.1", trial.SCORER))
        self.assertEqual(result["trials"], plan["trials"])
        changes = read(self.out / "summary.json")["changes"]
        self.assertEqual(changes["source_scorer"], "D5.1")
        self.assertTrue(all(arm["unchanged"] == 2 for arm in changes["arms"].values()))
        self.assertIn(f"D5.1 → {trial.SCORER}", (self.out / "report.html").read_text(encoding="utf-8"))
        with (self.out / "changes.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual({r["id"] for r in rows}, {r["id"] for r in plan["trials"]})
        self.assertTrue(all(r["D5.1"] == r[trial.SCORER] == "10" and r["delta"] == "0" for r in rows))
        self.assertEqual(len(list((self.out / "shots").glob("*.png"))), 12)
        with self.assertRaises(ValueError):
            bench.main(args)

    def test_full_requires_complete_verified_answers_before_launch(self):
        with self.assertRaisesRegex(ValueError, "结果包"):
            bench.main(self.args)
        plan = self.archive("D5-full")
        with self.assertRaisesRegex(ValueError, "660"):
            bench.main(self.args + ["--expect-answers", "660"])
        answer = self.source / "answers" / (plan["trials"][0]["id"] + ".txt")
        copy = answer.rename(self.root / "copy")
        with self.assertRaisesRegex(ValueError, "5/6"):
            bench.main(self.args + ["--expect-answers", "6"])
        answer.symlink_to(copy)
        with self.assertRaisesRegex(ValueError, "符号链接"):
            bench.main(self.args)
        answer.unlink()
        answer.write_bytes(copy.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "不匹配"):
            bench.main(self.args)
        self.browser.assert_not_called()
        self.assertFalse(self.out.exists())
