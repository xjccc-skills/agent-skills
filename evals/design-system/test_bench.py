"""Exercise the host-to-report flow without inference or an installed browser."""
import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bench
from render_page import document


def fake_browser(channel, case, html, out=None, key=None):
    checks = {f"要求{i}": True for i in range(10)}
    shots = []
    if out:
        for size in ("narrow", "wide"):
            path = f"shots/{key}-{size}.png"
            (out / path).write_bytes(b"placeholder")
            shots.append(path)
    return {"version": "fixture", "checks": checks, "screenshots": shots}


class Batch(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.out = Path(temporary.name) / "batch"
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.browser = self.enterContext(patch.object(bench, "render", side_effect=fake_browser))
        self.request = self.enterContext(patch.object(bench.model_hosts, "request"))
        self.request.return_value = ("<html>答卷</html>", dict(input_tokens=0, output_tokens=4), "ok")
        self.catalog = self.enterContext(patch.object(bench.model_hosts, "catalog"))
        self.catalog.return_value = ("version", {"one": None, "two": None})
        self.run_args = ["run", "--host", "codex", "--all", "--out", str(self.out)]
        self.resume_args = ["resume", "--host", "codex", "--out", str(self.out)]

    def read(self, name):
        return json.loads((self.out / name).read_bytes())

    def test_list_and_demo_never_infer(self):
        self.assertEqual(bench.main(["list", "--host", "codex"]), 0)
        self.assertEqual(bench.main(["demo", "--out", str(self.out)]), 0)
        self.request.assert_not_called()
        self.assertEqual(len(list((self.out / "shots").glob("*.png"))), 24)
        self.assertEqual(self.read("summary.json")["models"][bench.DEMO]["paired"], 4)

    def test_all_models_six_orders_anonymous_and_offline_replay(self):
        self.assertEqual(bench.main(self.run_args + ["--repeats", "6", "--tasks", "album", "--jobs", "2"]), 0)
        self.assertEqual(self.request.call_count, 36)
        plan = self.read("plan.json")
        for model in ("one", "two"):
            rows = [row for row in plan["trials"] if row["model"] == model]
            prompts = [call.args[2] for call in self.request.call_args_list if call.args[1] == model]
            orders = ["".join(row["arm"] for row in rows if row["repeat"] == n) for n in range(1, 7)]
            self.assertCountEqual(orders, bench.ORDERS)
            for row, payload in zip(rows, prompts, strict=True):
                self.assertEqual(payload.encode(), bench.prompt("album", row["arm"]))
                self.assertNotIn(row["id"], payload)
            totals = self.read("summary.json")["models"][model]["arms"]
            self.assertEqual([a["tokens"] for a in totals.values()], [24, 24, 24])
        self.request.reset_mock()
        self.catalog.reset_mock()
        self.assertEqual(bench.main(["score", str(self.out)]), 0)
        self.request.assert_not_called()
        self.catalog.assert_not_called()

    def test_three_outcomes_and_failure_redaction(self):
        self.request.side_effect = [self.request.return_value, ("<html></html>", {}, "truncated"),
                                    TimeoutError("private transcript")]
        self.assertEqual(bench.main(self.run_args[:3] + ["--models", "one", "--tasks", "inbox",
                                                       "--out", str(self.out)]), 1)
        with (self.out / "scores.csv").open(encoding="utf-8") as stream:
            results = list(csv.DictReader(stream))
        self.assertEqual({r["status"]: r["points"] for r in results},
                         {"rated": "10", "invalid": "0", "missing": ""})
        self.assertEqual(self.read("summary.json")["models"]["one"]["paired"], 0)
        for path in self.out.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"private transcript", path.read_bytes())
        self.assertEqual(bench.main(self.resume_args), 1)
        self.assertEqual(self.request.call_count, 3)

    def test_interrupt_keeps_claim_and_resume_only_sends_unissued(self):
        self.request.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            bench.main(self.run_args + ["--tasks", "tasks"])
        self.assertEqual(len(list((self.out / "issued").iterdir())), 1)
        self.request.side_effect = None
        self.assertEqual(bench.main(self.resume_args), 1)
        self.assertEqual(self.request.call_count, 6)
        self.assertEqual(len(list((self.out / "answers").iterdir())), 5)

    def test_changed_paper_config_or_answer_stops_before_more_requests(self):
        self.request.side_effect = [self.request.return_value, KeyboardInterrupt]
        with self.assertRaises(KeyboardInterrupt):
            bench.main(self.run_args)
        plan = self.read("plan.json")
        plan["config"]["effort"] = "high"
        edits = [(self.out / "plan.json", json.dumps(plan).encode()),
                 (next((self.out / "papers").glob("*.md")), b"changed"),
                 (next((self.out / "answers").glob("*.txt")), b"changed")]
        for path, replacement in edits:
            saved = path.read_bytes()
            path.write_bytes(replacement)
            with self.subTest(path=path), self.assertRaises(ValueError):
                bench.main(self.resume_args)
            path.write_bytes(saved)
        self.assertEqual(self.request.call_count, 2)

    def test_invalid_options_and_broken_browser_do_not_dispatch(self):
        for extra in (["--repeats", "0"], ["--jobs", "-1"], ["--tasks", "album", "album"]):
            with self.assertRaises(ValueError):
                bench.main(self.run_args + extra)
        self.browser.side_effect = RuntimeError("Chrome")
        with self.assertRaises(RuntimeError):
            bench.main(self.run_args)
        self.assertFalse(self.out.exists())
        self.request.assert_not_called()

    def test_command_requires_same_executable_on_resume(self):
        adapter = self.out.parent / "test-adapter"
        adapter.write_text("#!/bin/sh\nexit 1\n")
        adapter.chmod(0o700)
        opts = ["--host", "command", "--out", str(self.out)]
        program = ["--program", str(adapter)]
        bench.main(["run", *opts, *program, "--models", "m1", "--tasks", "stock"])
        with self.assertRaises(ValueError):
            bench.main(["resume", *opts])
        adapter.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            bench.main(["resume", *opts, *program])
        self.assertEqual(self.request.call_count, 3)

    def test_document_is_not_repaired_or_picked_from_multiple_answers(self):
        html = "<!DOCTYPE html><html lang='zh-CN'><body>测试</body></html>"
        self.assertEqual(document(f"```html\n{html}\n```"), html)
        for raw in ("", "<html>未完成", "说明" + html, html + html):
            self.assertIsNone(document(raw))
