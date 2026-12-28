"""Version boundaries, D5 task selection, material isolation and offline replay."""
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bench
import judge
import new_cases
from test_bench import fake_browser
from test_judge import OK, png
import trial
from page_checks import VIEWPORTS


def load(path):
    return json.loads(path.read_bytes())


class Papers(unittest.TestCase):
    def test_previous_auto_papers_are_unchanged(self):
        old = load(trial.HERE / "d4-reference.json")
        for suite, ref in old["suites"].items():
            for case in trial.CASES:
                for arm in trial.ARMS:
                    self.assertEqual(bench.digest(bench.prompt(case, arm, suite)), ref["papers"][case][arm])

    def test_only_selected_materials_reach_the_paper(self):
        entry = trial.excerpt(trial.DESIGN / "SKILL.md", "## First pass").encode()
        guides = {name: trial.excerpt(trial.DESIGN / "references" / (name + ".md"), "## First pass").encode()
                  for name in set(trial.ALL_CASES.values())}
        self.assertEqual(len(guides), 9)
        for case, guide in trial.ALL_CASES.items():
            light = {a: bench.prompt(case, a, "D5") for a in "ABC"}
            full = {a: bench.prompt(case, a, "D5-full") for a in "ABC"}
            self.assertEqual({len(full[a]) - len(light[a]) for a in "ABC"}, {trial.role_savings(case)})
            self.assertGreater(trial.role_savings(case), 3000)
            for arm, text in light.items():
                self.assertEqual(entry in text, arm in "AC")
                self.assertEqual([g for g, snippet in guides.items() if snippet in text], [guide] if arm == "C" else [])
                self.assertNotIn(b"name: ui-reviewer", text)
                self.assertNotIn(b"## First pass", text)
            for data in (light, full):
                self.assertEqual(data["A"].replace(entry + b"\n\n", b""), data["B"])
                self.assertEqual(data["C"].replace(guides[guide] + b"\n\n", b""), data["A"])
            if case in trial.CASES:
                self.assertEqual(light["B"], bench.prompt(case, "B", "D4-lite"))
                self.assertEqual(full["B"], bench.prompt(case, "B", "D4"))

    def test_new_manual_sets_are_bound_to_version_and_selection(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for selection, expected in [("original", 5), ("new", 15), ("all", 20)]:
            batch = root / selection
            trial.prepare(batch, "D5", selection)
            self.assertEqual(len(list((batch / "papers").glob("*.md"))), expected * 3)
            path = batch / "reviews.csv"
            with path.open(newline="", encoding="utf-8") as stream:
                header, *rows = csv.reader(stream)
            with path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(header)
                writer.writerows([*row[:2], "rated", *([1] * 5), "合成"] for row in rows)
            self.assertEqual(trial.score(batch, "D5")["paired"], expected)
            (batch / "set.txt").write_text("new" if selection == "all" else "all")
            with self.assertRaises(ValueError):
                trial.score(batch)
        with self.assertRaises(ValueError):
            trial.prepare(root / "old", "D4", "new")


class Batch(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.out = self.root / "source"
        self.target = self.root / "recheck"
        self.log = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.browser = self.enterContext(patch("bench.render", side_effect=fake_browser))
        self.ask = self.enterContext(patch("model_hosts.request", side_effect=AssertionError("no inference")))
        self.enterContext(patch("model_hosts.catalog", return_value=("v", {"one": None, "two": None})))
        self.run = ["run", "--out", str(self.out), "--host", "codex", "--all", "--effort", "auto"]
        self.replay = ["recheck", str(self.out), "--out", str(self.target)]

    def test_all_and_subset_request_counts_before_spending(self):
        for flags, count in [([], 120), (["--set", "new"], 90), (["--set", "original"], 30),
                             (["--exclude", "one"], 60), (["--tasks", "album", "signup"], 12)]:
            args = self.run + ["--suite", "D5"] + flags
            self.assertEqual(bench.main(args + ["--dry-run"]), 0)
            self.assertIn(f"本次计划 {count} 次", self.log.getvalue())
            with self.assertRaisesRegex(ValueError, "上限"):
                bench.main(args + ["--max-requests", str(count - 1)])
        for flags in (["--tasks", "booking"], ["--set", "new"], ["--exclude", "unknown"],
                      ["--exclude", "one", "two"]):
            with self.assertRaises(ValueError):
                bench.main(self.run + flags)
        self.browser.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_combined_report_keeps_new_and_old_denominators_separate(self):
        self.assertEqual(bench.main(["demo", "--suite", "D5-full", "--out", str(self.out)]), 0)
        summary = load(self.out / "summary.json")
        self.assertEqual(summary["overall"]["paired"], 20)
        self.assertEqual(summary["sets"]["new"]["planned"], 15)
        self.assertEqual(summary["sets"]["original"]["planned"], 5)
        self.assertEqual(set(summary["cases"]), set(trial.CASES) | set(new_cases.TITLES))
        self.assertEqual(summary["scorer"], "D5.1")
        self.assertEqual(set(summary["overall"]["page_quality"]), {"A-B", "C-B", "C-A"})
        self.assertEqual(bench.main(["score", str(self.out)]), 0)
        self.assertEqual(load(self.out / "summary.json"), summary)

    def frozen(self, suite, local=False):
        self.assertEqual(bench.main(["demo", "--suite", suite, "--tasks", "stock", "--out", str(self.out)]), 0)
        plan = load(self.out / "plan.json")
        archive = load(bench.HERE / "d4-reference.json")
        plan.update(scorer="D4.1", sources=archive["sources"])
        if local:
            plan["sources"]["model_hosts.py"] = archive["cli_0178_sha256"]
        bench.publish(self.out / "plan.json", plan)
        summary = load(self.out / "summary.json")
        summary.update(scorer="D4.1")
        bench.publish(self.out / "summary.json", summary)
        visual = bench.visual_review
        manifest = load(self.out / "visual-evidence.json")
        manifest.update(plan_sha256=visual._digest(plan), summary_sha256=visual._digest(summary), scorer="D4.1")
        bench.publish(self.out / "visual-evidence.json", manifest)
        self.browser.reset_mock()

    def test_local_d4_lite_offline_delta_and_new_visual_round(self):
        self.frozen("D4-lite", local=True)
        before = {f: f.read_bytes() for f in self.out.rglob("*") if f.is_file()}

        def revised(channel, case, html, out=None, key=None):
            result = fake_browser(channel, case, html, out, key)
            if out:
                result["checks"]["要求0"] = False
                for name, size in zip(result["screenshots"], VIEWPORTS[case], strict=True):
                    (out / name).write_bytes(png(*size))
            return result

        self.browser.side_effect = revised
        self.assertEqual(bench.main(self.replay), 0)
        self.assertEqual({f: f.read_bytes() for f in self.out.rglob("*") if f.is_file()}, before)
        plan = load(self.target / "plan.json")
        self.assertEqual(plan["trials"], load(self.out / "plan.json")["trials"])
        self.assertEqual(plan["source_scorer"], "D4.1")
        self.assertEqual(plan["scorer"], "D5.1")
        self.assertEqual(plan["suite"], "D4-lite-recheck")
        with (self.target / "changes.csv").open(encoding="utf-8", newline="") as stream:
            changes = list(csv.DictReader(stream))
        self.assertEqual(len(changes), 3)
        self.assertTrue(all(r["delta"] == "-1" and json.loads(r["changed_checks"]) == ["要求0"] for r in changes))
        self.assertEqual(bench.main(["pack", str(self.target)]), 0)
        with patch("vision_hosts.catalog", return_value=("demo", {"critic": "b" * 64})), \
                patch("vision_hosts.request", return_value=OK) as fake:
            self.assertEqual(judge.main(["run", str(self.target), "--all"]), 0)
            self.assertEqual(fake.call_count, 3)
        report = load(self.target / "judges/judge-summary.json")
        self.assertEqual(report["config"]["source_suite"], plan["suite"])
        self.assertEqual(set(report["overall"]["contrasts"]), {"A-B", "C-B", "C-A"})
        self.assertIn("D4-lite 原答离线复查", (self.target / "judges/judge-report.html").read_text())
        with self.assertRaises(ValueError):
            bench.main(["resume", "--out", str(self.target), "--host", "codex"])

    def test_incomplete_d4_copy_cannot_be_replayed_as_new_missing_data(self):
        self.frozen("D4")
        key = load(self.out / "plan.json")["trials"][0]["id"]
        for path in [self.out / "issued" / key, self.out / "answers" / f"{key}.txt",
                     self.out / "receipts" / f"{key}.json"]:
            saved = path.rename(self.root / "saved")
            with self.assertRaisesRegex(ValueError, "缺少"):
                bench.main(self.replay)
            saved.rename(path)
        self.browser.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_only_frozen_hashes_and_scores_are_accepted(self):
        self.frozen("D4")
        original = load(self.out / "plan.json")
        for change in [dict(suite="D4-lite"), dict(scorer="D5.1"),
                       dict(sources=dict(original["sources"], **{"model_hosts.py": "0" * 64}))]:
            bench.publish(self.out / "plan.json", dict(original, **change))
            with self.assertRaises(ValueError):
                bench.main(self.replay)
        bench.publish(self.out / "plan.json", original)
        path = self.out / "scores.csv"
        path.write_text(path.read_text().replace(",rated,10,", ",rated,9,", 1))
        with self.assertRaises(ValueError):
            bench.main(self.replay)
        self.browser.assert_not_called()
        self.assertFalse(self.target.exists())
        path.unlink()
        self.assertEqual(bench.main(self.replay), 0)
        self.assertFalse((self.target / "changes.csv").exists())
