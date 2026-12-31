"""Check pause and recovery at real dispatch boundaries with fake browser and model clients."""
from collections import Counter
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

import bench
import judge
from test_bench import fake_browser
from test_judge import OK, png
from page_checks import VIEWPORTS


class Dispatch(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / "batch"
        self.log = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.browser = self.enterContext(patch("bench.render", side_effect=fake_browser))
        self.enterContext(patch("model_hosts.catalog", return_value=("mock", {"m1": None, "m2": None})))
        self.valid = ("<html>answer</html>", {"input_tokens": 2, "output_tokens": 3}, "ok")
        self.ask = self.enterContext(patch("model_hosts.request", return_value=self.valid))
        self.run = ["run", "--suite", "D4-lite", "--host", "codex", "--all", "--out", str(self.out)]
        self.resume = ["resume", "--host", "codex", "--out", str(self.out)]

    def rows(self):
        with (self.out / "scores.csv").open(encoding="utf-8") as stream:
            return list(csv.DictReader(stream))

    def summary(self):
        return json.loads((self.out / "summary.json").read_bytes())

    def test_two_errors_pause_every_model_and_preserve_time_on_offline_score(self):
        self.ask.side_effect = TimeoutError("sensitive-source-data")
        self.assertEqual(bench.main(self.run), 1)
        self.assertEqual(self.ask.call_count, 2)
        self.assertEqual(Counter(r["dispatch"] for r in self.rows()), {"error": 2, "unissued": 28})
        self.assertTrue(all(r["seconds"] for r in self.rows() if r["dispatch"] == "error"))
        self.assertNotIn("sensitive-source-data", (self.out / "report.html").read_text())
        self.assertEqual(self.summary()["overall"]["page_quality"]["C-B"]["paired"], 0)
        self.assertTrue(self.summary()["paused"])
        self.assertEqual(bench.main(["score", str(self.out)]), 1)
        self.assertTrue(self.summary()["paused"])
        self.assertEqual(bench.main(self.resume + ["--dry-run"]), 0)
        self.assertIn("28 次生成请求", self.log.getvalue())
        self.assertEqual(self.ask.call_count, 2)
        self.ask.side_effect = None
        self.assertEqual(bench.main(self.resume + ["--max-requests", "28"]), 1)
        self.assertEqual(self.ask.call_count, 30)
        self.assertFalse(self.summary()["paused"])
        self.assertEqual(Counter(r["dispatch"] for r in self.rows()), {"error": 2, "answered": 28})

    def test_incomplete_batch_fails_before_any_new_claim(self):
        self.ask.side_effect = TimeoutError()
        self.assertEqual(bench.main(self.run), 1)
        for name in ("answers", "issued", "receipts", "shots", "papers"):
            folder = self.out / name
            moved = folder.rename(self.out / "saved")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "批次目录"):
                bench.main(self.resume + ["--dry-run"])
            folder.symlink_to(moved, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "批次目录"):
                bench.main(self.resume)
            folder.unlink()
            moved.rename(folder)
        self.assertEqual(self.ask.call_count, 2)
        self.assertEqual(len(list((self.out / "issued").iterdir())), 2)

    def test_interruption_keeps_pending_distinct_from_unissued(self):
        self.ask.side_effect = [self.valid, KeyboardInterrupt()]
        with self.assertRaises(KeyboardInterrupt):
            bench.main(self.run)
        self.assertEqual(bench.main(["score", str(self.out)]), 1)
        self.assertEqual(Counter(r["dispatch"] for r in self.rows()),
                         {"answered": 1, "pending": 1, "unissued": 28})
        key = next(r["id"] for r in self.rows() if r["dispatch"] == "pending")
        (self.out / "issued" / key).unlink()
        with self.assertRaisesRegex(ValueError, "签发标记"):
            bench.main(self.resume)
        self.assertEqual(self.ask.call_count, 2)

    def test_invalid_html_truncation_and_offline_violation_pause_only_this_model(self):
        def browser(channel, case, html, out=None, key=None):
            if "offline-invalid" in html:
                return {"version": "fixture", "invalid": "违反离线页面约束"}
            return fake_browser(channel, case, html, out, key)

        self.browser.side_effect = browser
        self.ask.side_effect = [("not html", {}, "ok"), ("", {}, "truncated"),
                                ("<html>offline-invalid</html>", {}, "ok"), *([self.valid] * 15)]
        self.assertEqual(bench.main(self.run), 1)
        self.assertEqual(Counter(c.args[1] for c in self.ask.call_args_list), {"m1": 3, "m2": 15})
        self.assertEqual(self.browser.call_count, 17)  # preflight + one invalid + 15 good
        self.assertIn("m1", self.summary()["paused"][0])
        self.assertEqual(Counter(r["status"] for r in self.rows()), {"invalid": 3, "missing": 12, "rated": 15})
        self.ask.side_effect = None
        self.assertEqual(bench.main(self.resume), 1)
        self.assertEqual(self.ask.call_count, 30)
        self.assertEqual(sum(r["status"] == "rated" for r in self.rows()), 27)

    def test_workers_finish_in_flight_without_further_claims(self):
        both_started = Barrier(2)
        def fail(*_):
            both_started.wait(timeout=5)
            raise TimeoutError()
        self.ask.side_effect = fail
        self.assertEqual(bench.main(self.run + ["--jobs", "2", "--pause-errors", "1"]), 1)
        self.assertEqual(self.ask.call_count, 2)
        self.assertEqual(len(list((self.out / "receipts").iterdir())), 2)
        self.assertEqual(len(self.summary()["paused"]), 1)

    def test_success_resets_consecutive_failures_and_custom_limit_applies(self):
        self.ask.side_effect = [TimeoutError(), self.valid, TimeoutError(), self.valid,
                                ("invalid", {}, "ok"), ("invalid", {}, "ok")]
        single = [*self.run[:5], "--models", "m1", "--out", str(self.out)]
        self.assertEqual(bench.main(single + ["--pause-invalid", "2"]), 1)
        self.assertEqual(self.ask.call_count, 6)
        self.assertEqual(len(self.summary()["paused"]), 1)
        self.assertIn("无效", self.summary()["paused"][0])

    def test_lite_boundaries_and_effort_do_not_depend_on_model_names(self):
        self.assertEqual(bench.main(self.run + ["--dry-run", "--effort", "auto"]), 0)
        self.assertIn("每卷比 D4 少", self.log.getvalue())
        self.ask.assert_not_called()
        self.assertEqual(bench.main(self.run + ["--effort", "auto"]), 0)
        plan = json.loads((self.out / "plan.json").read_bytes())
        self.assertEqual(plan["config"]["effort"], "auto")
        self.assertEqual(plan["suite"], "D4-lite")
        self.assertEqual(self.summary()["paper_suite"], "D4-lite")
        self.assertEqual(set(self.summary()["overall"]["page_quality"]), {"C-B", "A-B", "C-A"})
        frozen = bench.build_plan(plan["config"], plan["seed"], suite="D4")
        self.assertFalse({r["id"] for r in frozen["trials"]} & {r["id"] for r in plan["trials"]})
        for task, metrics in plan["materials"].items():
            for arm in "ABC":
                self.assertEqual(metrics["saved_bytes_per_paper"],
                                 len(bench.prompt(task, arm, "D4")) - len(bench.prompt(task, arm, "D4-lite")))

    def test_judge_pause_report_dry_resume_and_missing_marker(self):
        def rendered(channel, case, html, out=None, key=None):
            result = fake_browser(channel, case, html, out, key)
            for path, size in zip(result["screenshots"], VIEWPORTS[case]):
                (out / path).write_bytes(png(*size))
            return result

        self.browser.side_effect = rendered
        self.assertEqual(bench.main(self.run + ["--tasks", "tasks"]), 0)
        args = ["run", str(self.out), "--all"]
        folder = self.out / "judges"
        with patch("vision_hosts.catalog", return_value=("mock", {"judge": "a" * 64})), \
             patch("vision_hosts.request", side_effect=TimeoutError()) as request:
            self.assertEqual(judge.main(args), 1)
            self.assertEqual(request.call_count, 2)
            summary = json.loads((folder / "judge-summary.json").read_bytes())
            self.assertEqual(summary["unissued"], 4)
            self.assertTrue(summary["paused"])
            self.assertEqual(summary["config"]["source_suite"], "D4-lite")
            moved = (folder / "receipts").rename(folder / "saved")
            with self.assertRaisesRegex(ValueError, "批次目录"):
                judge.main(args + ["--resume"])
            self.assertEqual(request.call_count, 2)
            moved.rename(folder / "receipts")
            self.assertEqual(judge.main(args + ["--resume", "--dry-run"]), 0)
            self.assertIn("尚未签发 4", self.log.getvalue())
            request.side_effect, request.return_value = None, OK
            self.assertEqual(judge.main(args + ["--resume"]), 1)
            self.assertEqual(request.call_count, 6)
            self.assertEqual(len(list((folder / "issued").iterdir())), 6)
            marker = next((folder / "issued").iterdir())
            (folder / "receipts" / (marker.name + ".json")).unlink()
            marker.unlink()
            with self.assertRaisesRegex(ValueError, "签发标记"):
                judge.main(args + ["--resume"])
            self.assertEqual(request.call_count, 6)
