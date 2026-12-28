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
        self.assertEqual(len(list((self.out / "shots").glob("*.png"))), 30)
        self.assertEqual(self.read("summary.json")["models"][bench.DEMO]["paired"], 5)

    def test_preview_and_cap_before_browser_storage_or_generation(self):
        with contextlib.redirect_stdout(io.StringIO()) as log:
            self.assertEqual(bench.main(self.run_args + ["--dry-run"]), 0)
        for expected in ("one, two", "itinerary", "medium", "30 次"):
            self.assertIn(expected, log.getvalue())
        with self.assertRaisesRegex(ValueError, "上限"):
            bench.main(self.run_args + ["--max-requests", "29"])
        self.assertFalse(self.out.exists())
        self.browser.assert_not_called()
        self.request.assert_not_called()
        self.assertEqual(bench.main(self.run_args + ["--tasks", "stock", "--max-requests", "6"]), 0)
        self.assertEqual(self.read("plan.json")["config"]["effort"], "medium")
        self.assertEqual(self.request.call_count, 6)

    def test_reference_keeps_d2_controls_byte_identical(self):
        snapshot = json.loads((bench.HERE / "d2-reference.json").read_bytes())
        for case in bench.CASES:
            for arm in "AB":
                self.assertEqual(bench.digest(bench.prompt(case, arm)), snapshot["papers"][case][arm])
            self.assertNotEqual(bench.digest(bench.prompt(case, "C")), snapshot["papers"][case]["C"])

    def test_d4_changes_only_a_and_replays_as_d4(self):
        from trial import DESIGN, excerpt
        reference = self.read_reference()
        entry = (excerpt(DESIGN / "SKILL.md") + "\n\n").encode()
        for case in bench.CASES:
            for arm in "ABC":
                original = bench.prompt(case, arm)
                self.assertEqual(bench.digest(original), reference["papers"][case][arm])
                if arm != "A":
                    self.assertEqual(bench.prompt(case, arm, "D4"), original)
            new_a = bench.prompt(case, "A", "D4")
            self.assertEqual(new_a.count(entry), 1)
            self.assertEqual(new_a.replace(entry, b""), bench.prompt(case, "B"))
        self.assertEqual(bench.main(self.run_args + ["--suite", "D4", "--tasks", "tasks"]), 0)
        plan = self.read("plan.json")
        self.assertEqual(plan["suite"], "D4")
        material = plan["materials"]["tasks"]
        self.assertEqual(material["entry_bytes"], len(entry))
        self.assertEqual(material["guide_bytes"] + len(entry), material["extra_bytes"])
        self.request.reset_mock()
        self.assertEqual(bench.main(self.resume_args), 0)
        self.request.assert_not_called()
        self.assertEqual(self.read("summary.json")["paper_suite"], "D4")
        self.assertIn("通用设计入口", (self.out / "report.html").read_text())
        self.assertNotIn("通用设计入口", (self.out / "blind.html").read_text())
        self.assertEqual(bench.main(["visual", str(self.out)]), 0)
        self.assertEqual(self.read("visual-summary.json")["paper_suite"], "D4")
        self.assertIn("通用设计入口", (self.out / "visual-report.html").read_text())
        plan["suite"] = "D3"
        bench.publish(self.out / "plan.json", plan)
        with self.assertRaisesRegex(ValueError, "已改变"):
            bench.main(self.resume_args)
        self.request.assert_not_called()

    def read_reference(self):
        return json.loads((bench.HERE / "d3-reference.json").read_bytes())

    def test_frozen_d3_recheck_preserves_ids_and_cannot_be_resumed(self):
        bench.main(["demo", "--tasks", "album", "--out", str(self.out)])
        plan = self.read("plan.json")
        del plan["scorer"]
        plan["sources"] = self.read_reference()["sources"]
        bench.publish(self.out / "plan.json", plan)
        target = self.out.parent / "review"
        self.assertEqual(bench.main(["recheck", str(self.out), "--out", str(target)]), 0)
        self.assertEqual(json.loads((target / "plan.json").read_bytes())["suite"], "D3-recheck")
        self.assertTrue(json.loads((target / "summary.json").read_bytes())["recheck"])
        self.assertEqual((target / "scores.csv").read_bytes(), (self.out / "scores.csv").read_bytes())
        with self.assertRaisesRegex(ValueError, "原提交"):
            bench.main([*self.resume_args[:-1], str(target)])
        self.request.assert_not_called()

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
        self.assertEqual(bench.main(self.resume_args + ["--dry-run"]), 0)
        with self.assertRaisesRegex(ValueError, "上限"):
            bench.main(self.resume_args + ["--max-requests", "4"])
        self.assertEqual(self.request.call_count, 1)
        self.assertEqual(bench.main(self.resume_args + ["--max-requests", "5"]), 1)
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

    def test_visual_and_pack_commands_are_offline_and_keep_the_blind_copy_clean(self):
        from zipfile import ZipFile

        self.assertEqual(bench.main(["demo", "--out", str(self.out), "--tasks", "itinerary"]), 0)
        self.assertEqual(len(self.read("plan.json")["trials"]), 3)
        with (self.out / "visual.csv").open(encoding="utf-8", newline="") as file:
            header, *marks = csv.reader(file)
        with (self.out / "visual.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(header)
            for row in marks:
                writer.writerow([*row[:3], "1", "1", "2", "2", "2", "private reviewer"])
        self.browser.reset_mock()
        self.assertEqual(bench.main(["visual", str(self.out)]), 0)
        # A stale or accidentally replaced blind page must not expose the scored report.
        (self.out / "blind.html").write_bytes((self.out / "report.html").read_bytes())
        self.assertEqual(bench.main(["pack", str(self.out)]), 0)
        self.browser.assert_not_called()
        self.request.assert_not_called()
        self.catalog.assert_not_called()
        self.assertEqual(self.read("visual-summary.json")["models"][bench.DEMO]["paired"], 1)
        expected = sorted("shots/" + f.name for f in (self.out / "shots").glob("*.png"))
        with ZipFile(self.out / "blind.zip") as bundle:
            self.assertEqual(bundle.namelist(), ["blind.html", "visual.csv", *expected])
            for name in bundle.namelist():
                self.assertNotIn(b"private reviewer", bundle.read(name))
                self.assertNotIn(bench.DEMO.encode(), bundle.read(name))
            self.assertEqual(len({entry.date_time for entry in bundle.infolist()}), 1)
        with ZipFile(self.out / "results.zip") as bundle:
            self.assertEqual(bundle.namelist(), ["report.html", "scores.csv", "summary.json", *expected])

    def test_legacy_batch_cannot_auto_dispatch(self):
        self.out.mkdir()
        (self.out / "plan.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "原提交"):
            bench.main(self.resume_args)
        self.request.assert_not_called()
        self.catalog.assert_not_called()

    def test_offline_recheck_isolated_verified_and_never_dispatchable(self):
        # Make a synthetic earlier batch with known papers and receipts, no private data.
        self.assertEqual(bench.main(["demo", "--tasks", "stock", "--out", str(self.out)]), 0)
        plan = self.read("plan.json")
        del plan["scorer"]
        plan["suite"] = "D2"
        bench.publish(self.out / "plan.json", plan)
        old = {p: p.read_bytes() for p in self.out.rglob("*") if p.is_file()}
        target = self.out.parent / "review"
        args = ["recheck", str(self.out), "--out", str(target)]
        self.browser.reset_mock()
        with self.assertRaisesRegex(ValueError, "已改变"):
            bench.main(args)
        with self.assertRaisesRegex(ValueError, "原目录"):
            bench.main([*args[:-1], str(self.out / "nested")])
        self.browser.assert_not_called()
        self.assertFalse(target.exists())

        snapshot = dict(sources=plan["sources"], materials=plan["materials"],
                        papers={"stock": {r["arm"]: r["sha256"] for r in plan["trials"]}})
        bench.publish(self.out.parent / "d2-reference.json", snapshot)
        with patch.dict(bench.REFERENCES, {"D2": self.out.parent / "d2-reference.json"}), patch.object(bench, "preflight", return_value="fixture"):
            self.assertEqual(bench.main(args), 0)
            self.assertEqual({p: p.read_bytes() for p in self.out.rglob("*") if p.is_file()}, old)
            summary = json.loads((target / "summary.json").read_bytes())
            self.assertEqual((summary["paper_suite"], summary["suite"]), ("D2", "D3"))
            self.assertEqual(len(list((target / "shots").iterdir())), 6)
            self.assertFalse((target / "answers").exists())
            with self.assertRaisesRegex(ValueError, "原目录"):
                bench.main(args)
            with self.assertRaisesRegex(ValueError, "原提交"):
                bench.main([*self.resume_args[:-1], str(target)])
            next((self.out / "answers").glob("*.txt")).write_text("changed")
            with self.assertRaisesRegex(ValueError, "原答"):
                bench.main([*args[:-1], str(self.out.parent / "other")])
        self.request.assert_not_called()
        self.catalog.assert_not_called()

    def test_output_diagnostics_do_not_disclose_the_answer(self):
        from render_page import format_issue

        for raw, label in [("", "空答卷"), ("私有", "缺少 HTML 起始"), ("<html>私有", "缺少 HTML 结束"),
                           ("<html>私有</html><html></html>", "多个 HTML"), ("私有<html></html>", "附加内容")]:
            with self.subTest(raw=raw):
                self.assertIsNone(document(raw))
                self.assertNotIn("私有", format_issue(raw))
                self.assertIn(label, format_issue(raw))

    def test_visual_marks_and_published_reports_protect_the_original_screenshots(self):
        self.assertEqual(bench.main(self.run_args + ["--tasks", "album"]), 0)
        sheet = self.out / "visual.csv"
        with sheet.open(encoding="utf-8", newline="") as file:
            header, *rows = csv.reader(file)
        rows[0][3:] = ["2"] * 5 + ["旧图证据"]
        with sheet.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(header)
            writer.writerows(rows)
        self.browser.reset_mock()
        self.request.reset_mock()
        with self.assertRaisesRegex(ValueError, "视觉评分"):
            bench.main(self.resume_args)
        self.assertEqual(bench.main(["visual", str(self.out)]), 0)
        sheet.rename(self.out / "saved.csv")
        with self.assertRaisesRegex(ValueError, "视觉评分"):
            bench.main(["score", str(self.out)])
        self.browser.assert_not_called()
        self.request.assert_not_called()
