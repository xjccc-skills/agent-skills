"""D7.1 source identity, unchanged failures and strictly offline three-batch replay."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import bench
import replay_d7
from test_bench import fake_browser
from test_d7 import plan_for
import trial
import visual_d7
import visual_review


def read(path):
    return json.loads(path.read_bytes())


def snapshot(directory):
    return {p: p.read_bytes() for p in directory.rglob("*") if p.is_file()}


class ReplayD7(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.target = self.root / "out"
        self.sources = [self.root / "original" / name for name in trial.D7_SUITES]
        self.args = [*map(str, self.sources), "--out", str(self.target), "--jobs", "2",
                     "--expect-coverage", "2/3", "3/3", "3/3"]
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.render = self.enterContext(patch("bench.render", side_effect=fake_browser))
        for module in ("model_hosts", "vision_hosts"):
            for fn in ("catalog", "request"):
                self.enterContext(patch(f"{module}.{fn}", side_effect=AssertionError("host contacted")))
        self.ref = read(trial.HERE / "d7-reference.json")

    def test_archived_sources_and_prompts(self):
        self.assertEqual(self.ref["commit"], "2bf770721e0ff45ab98953fe332e3c4c997c72a8")
        self.assertEqual(set(self.ref["suites"]), set(trial.PAPER_SUITES))
        for suite in trial.PAPER_SUITES:
            tasks = trial.select_cases(suite, "all" if suite in trial.EXTENDED else "original")
            plan = plan_for(suite, tasks)
            plan.update(scorer="D7.1", sources=dict(self.ref["sources"]))
            bench.check_frozen(plan)
            plan["sources"]["bench.py"] = "0" * 64
            with self.assertRaises(ValueError):
                bench.check_frozen(plan)

    def archive(self):
        config = dict(host="demo", models=["author"], browser="chrome", browser_version="fixture",
                      tasks=["floatlist"], effort=None, repeats=1, timeout=60)
        for path in self.sources:
            plan = bench.prepare(path, config, path.name)
            plan.update(scorer="D7.1", sources=self.ref["sources"])
            bench.publish(path / "plan.json", plan)
            for row in plan["trials"]:
                key = row["id"]
                failed = path.name == "D7" and row["arm"] == "B"
                data = b"" if failed else bench.fixture("floatlist").encode()
                (path / "issued" / key).touch()
                bench.publish(path / "answers" / f"{key}.txt", data)
                bench.publish(path / "receipts" / f"{key}.json", dict(
                    id=key, prompt=row["sha256"], answer=bench.digest(data), seconds=None,
                    status="error" if failed else "ok", usage={}, error="fixture" if failed else ""))
            with patch("compare_report.SCORER", "D7.1"):
                bench.score(path, plan)
        self.render.reset_mock()

    def test_preflight_replay_preserves_errors_and_returns_only_statistics(self):
        self.archive()
        (self.sources[1] / "shots").rename(self.sources[1] / "archived")
        before = snapshot(self.root / "original")
        self.assertEqual(replay_d7.main(self.args + ["--dry-run"]), 0)
        self.assertFalse(self.target.exists())
        self.render.assert_not_called()
        self.assertEqual(replay_d7.main(self.args), 0)
        self.assertEqual(snapshot(self.root / "original"), before)
        self.assertEqual(self.render.call_count, 8 + 3)  # plus one browser preflight per suite
        with ZipFile(self.target / "D7.1-Results.zip") as bundle:
            names = {f"{s}/{n}" for s in trial.D7_SUITES for n in ("scores.csv", "summary.json", "changes.csv")}
            self.assertEqual(set(bundle.namelist()), names | {"inventory.json"})
            data = json.loads(bundle.read("inventory.json"))
            self.assertEqual(data["files"], {p: bench.digest(bundle.read(p)) for p in names})
            self.assertEqual(len(data["batches"]["D7"]["original_errors"]), 1)
            self.assertEqual(data["batches"]["D7"]["changed_images"], [])
            self.assertTrue(data["batches"]["D7"]["original_images_checked"])
            self.assertFalse(data["batches"]["D7-check"]["original_images_checked"])
            for suite in trial.D7_SUITES:
                summary = json.loads(bundle.read(f"{suite}/summary.json"))
                self.assertEqual(summary["scorer"], trial.SCORER)
                self.assertEqual(summary["changes"]["source_scorer"], "D7.1")
                sheet = (self.target / suite / "visual.csv").read_text()
                self.assertIn(visual_d7.DIMENSIONS[0], sheet)
        visual_review.pack(self.target / "D7")
        with ZipFile(self.target / "D7/blind.zip") as blind:
            self.assertIn(visual_d7.RUBRIC, blind.read("blind.html").decode())
        with self.assertRaises(ValueError):
            replay_d7.main(self.args)

    def test_missing_image_records_or_mutated_png_stop_preflight(self):
        self.archive()
        path = self.sources[-1] / "visual-evidence.json"
        original = read(path)
        for records in (None, {}, dict.fromkeys(original["records"], "invalid")):
            bench.publish(path, dict(original, records=records))
            with self.assertRaisesRegex(ValueError, "图版清单"):
                replay_d7.main(self.args + ["--dry-run"])
        bench.publish(path, original)
        next((self.sources[-1] / "shots").glob("*.png")).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "截图"):
            replay_d7.main(self.args)
        self.render.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_changed_receipt_usage_blocks_all_replays(self):
        self.archive()
        path = next((self.sources[-1] / "receipts").glob("*.json"))
        bench.publish(path, dict(read(path), usage={"input_tokens": 1234588}))
        with self.assertRaisesRegex(ValueError, "用量"):
            replay_d7.main(self.args)
        self.render.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_last_batch_failure_blocks_all_rendering(self):
        self.archive()
        for name in ("dispatch.json", "summary.json", "visual-evidence.json"):
            evidence = self.sources[-1] / name
            saved = evidence.read_bytes()
            evidence.unlink()
            with self.assertRaises(ValueError):
                replay_d7.main(self.args)
            evidence.write_bytes(saved)
        next((self.sources[-1] / "answers").iterdir()).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "原答不匹配"):
            replay_d7.main(self.args)
        self.render.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_new_render_failure_cannot_be_treated_as_a_historical_error(self):
        self.archive()

        def timeout(channel, case, html, out=None, key=None):
            if key:
                return dict(version="fixture", error="timeout")
            return fake_browser(channel, case, html)

        self.render.side_effect = timeout
        with self.assertRaisesRegex(ValueError, "复算状态"):
            replay_d7.main(self.args)
        self.assertFalse((self.target / "D7.1-Results.zip").exists())
