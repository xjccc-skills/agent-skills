"""Exercise the D3 judging CLI with synthetic screenshots, never an installed model."""
import contextlib
import io
import json
import os
from pathlib import Path
import struct
import tempfile
from threading import Barrier, Event
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import zlib

import bench
import judge
from compare_report import write_report
import trial
from page_checks import VIEWPORTS
from test_visual_review import fixture_plan
import visual_review


def png(width, height, ink=0):
    def chunk(name, content):
        return struct.pack(">I", len(content)) + name + content + struct.pack(">I", zlib.crc32(name + content))

    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    pixels = zlib.compress((b"\x00" + bytes([ink]) * width) * height)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")


OK = (json.dumps(dict(scores=[0, 1, 2, 0, 1], narrow="窄屏标题", wide="宽屏 <script>")), {}, "ok")


class Judging(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.batch = Path(tmp).resolve()
        self.out = self.batch / "judges"
        self.console = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.catalog = self.enterContext(patch("vision_hosts.catalog", return_value=(
            "mock", {"critic": "a" * 64, "author": "b" * 64})))
        self.request = self.enterContext(patch("vision_hosts.request", return_value=OK))
        self.args = ["run", str(self.batch), "--all"]
        (self.batch / "shots").mkdir()
        self.rows = []
        self.images = tuple(png(*size) for size in VIEWPORTS["tasks"])
        self.config = {"host": "demo"}
        self.add_group("Author")

    def add_group(self, model, complete=True):
        for arm in "BAC":
            key = f"{len(self.rows):016x}"
            ready = arm != "C" or complete
            shots = visual_review._images(key) if ready else []
            for path, data in zip(shots, self.images):
                (self.batch / path).write_bytes(data)
            self.rows.append(dict(id=key, model=model, arm=arm, case="tasks", repeat=1, screenshots=shots,
                                  status="rated" if ready else "missing", reason="私有诊断",
                                  checks={str(i): i < 8 for i in range(10)} if ready else {},
                                  points=8 if ready else None, tokens=None, seconds=None))
        self.publish()

    def publish(self, suite="D3"):
        plan = fixture_plan(self.rows, suite, self.config)
        (self.batch / "plan.json").write_text(json.dumps(plan))
        write_report(self.batch, self.rows, paper_suite=suite.removesuffix("-recheck"),
                     recheck=suite.endswith("-recheck"))
        visual_review.prepare(self.batch, self.rows)

    def test_preview_gates_and_empty_selection_do_not_infer_or_write(self):
        self.assertEqual(judge.main(["list"]), 0)
        self.assertEqual(judge.main(self.args + ["--host", "codex", "--dry-run"]), 0)
        self.assertIn("整批计划 3 次", self.console.getvalue())
        for extra in (["--host", "codex"], ["--max-requests", "2"], ["--timeout", "0"],
                      ["--jobs", "0"], ["--jobs", "8", "--max-requests", "2"],
                      ["--effort", "high"], ["--host", "codex", "--dry-run", "--effort", "hi!"]):
            with self.assertRaises(ValueError):
                judge.main(self.args + extra)
        for extra in (["--all", "--panel", "quick"], ["--models", "critic", "--panel", "full"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                judge.main(self.args[:-1] + extra)
        for models in (["author"], ["missing"], ["critic", "critic"]):
            with self.assertRaises(ValueError):
                judge.main(self.args[:-1] + ["--models", *models])
        self.request.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_preview_limits_distinct_weights_in_name_order(self):
        self.catalog.return_value = ("mock", {name: name[0] * 64 for name in ("e", "b", "alias", "a", "d", "c")})
        for option, label, n in [([], "standard", 4), (["--panel", "quick"], "quick", 3),
                                 (["--panel", "full"], "full", 5), (["--all"], "full", 5),
                                 (["--models", "e", "d"], "custom", 2)]:
            with self.subTest(option), contextlib.redirect_stdout(io.StringIO()) as log:
                self.assertEqual(judge.main(self.args[:-1] + option + ["--dry-run"]), 0)
                self.assertIn(f"{label} · 选定 {n} 位评委", log.getvalue())
                self.assertIn(f"整批计划 {n * 3} 次", log.getvalue())
                selected = [s.split()[0] for s in log.getvalue().splitlines() if s.endswith(" · 3 次")]
                self.assertEqual(selected, list("de" if label == "custom" else "abcde"[:n]))
        self.request.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_exclude_unavailable_judges_before_dispatch_and_keep_remaining_panel(self):
        self.catalog.return_value = ("mock", {"critic": "a" * 64, "other": "b" * 64})
        for args in (self.args + ["--exclude", "unknown"], self.args[:-1] + ["--exclude", "critic"]):
            with self.assertRaisesRegex(ValueError, "exclude"):
                judge.main(args)
        self.request.assert_not_called()
        self.assertEqual(judge.main(self.args + ["--exclude", "other"]), 0)
        self.assertEqual(judge.main(self.args + ["--resume"]), 0)
        self.assertEqual(self.request.call_count, 3)
        self.assertEqual(list(json.loads((self.out / "plan.json").read_bytes())["models"]), ["critic"])
        with self.assertRaises(ValueError):
            judge.main(self.args + ["--exclude", "critic", "--resume"])

    def test_codex_effort_and_actual_panel_are_locked_on_resume(self):
        self.catalog.return_value = ("mock", {"critic": None})
        args = self.args[:-1] + ["--host", "codex", "--allow-remote"]
        self.assertEqual(judge.main(args), 0)
        self.assertIn("去重后评委不足 4 位", self.console.getvalue())
        plan = json.loads((self.out / "plan.json").read_bytes())
        self.assertEqual((plan["suite"], plan["panel"], plan["effort"]), ("D3", "standard", "medium"))
        self.assertEqual(plan["models"], {"critic": None})
        self.assertTrue(all(c.kwargs["effort"] == "medium" for c in self.request.call_args_list))
        self.catalog.return_value[1]["added"] = None
        self.assertEqual(judge.main(args + ["--resume"]), 0)
        for extra in (["--panel", "quick"], ["--models", "added"], ["--timeout", "5"], ["--effort", "high"]):
            with self.assertRaises(ValueError):
                judge.main(args + ["--resume", *extra])
        self.assertEqual(self.request.call_count, 3)
        self.assertEqual(judge.main(args + ["--models", "added", "--effort", "high",
                                            "--out", str(self.batch / "other")]), 0)
        self.assertEqual(self.request.call_args.kwargs["effort"], "high")

    def test_legacy_screenshots_need_a_new_judging_directory(self):
        self.out.mkdir()
        old = self.out / "plan.json"
        old.write_text('{"host":"ollama","models":{}}', encoding="utf8")
        with self.assertRaisesRegex(ValueError, "D2"):
            judge.main(self.args + ["--resume"])
        self.request.assert_not_called()
        self.assertEqual(judge.main(self.args + ["--out", str(self.batch / "d3")]), 0)
        self.assertNotIn("suite", json.loads(old.read_bytes()))

    def test_invalid_interaction_stops_before_dispatch_and_resume_locks_points(self):
        self.rows[0]["points"] = 11
        write_report(self.batch, self.rows)
        with self.assertRaisesRegex(ValueError, "交互分"):
            judge.main(self.args)
        self.request.assert_not_called()
        self.assertFalse(self.out.exists())
        self.rows[0].update(points=5, checks={str(i): i < 5 for i in range(10)})
        self.publish()
        self.assertEqual(judge.main(self.args), 0)
        self.rows[0].update(points=6, checks={str(i): i < 6 for i in range(10)})
        write_report(self.batch, self.rows)
        with self.assertRaisesRegex(ValueError, "交互分"):
            judge.main(self.args + ["--resume"])
        self.assertEqual(self.request.call_count, 3)

    def test_changed_scores_cannot_be_judged_or_exported(self):
        self.publish("D4-lite")
        scores = self.batch / "scores.csv"
        original = scores.read_text(encoding="utf-8")
        for change in (original.replace(",rated,8,", ",rated,1,", 1),
                       original.replace(",rated,8,,", ",rated,8,100,", 1)):
            self.assertNotEqual(original, change)
            scores.write_text(change, encoding="utf-8")
            with self.assertRaises(ValueError):
                judge.main(self.args)
            with self.assertRaises(ValueError):
                visual_review.pack(self.batch)
        self.request.assert_not_called()
        header, *rows = original.splitlines()
        scores.write_text("\n".join([header, *reversed(rows)]), encoding="utf-8")
        self.assertEqual(judge.main(self.args + ["--dry-run"]), 0)

    def frozen_plan(self, suite, scorer=None):
        config = dict(host="demo", browser="chrome", repeats=1, tasks=["tasks"],
                      models=["Author"], timeout=30, effort=None)
        plan = bench.build_plan(config, "a" * 32, suite=suite, recheck=True, previous={"scorer": scorer})
        for row, trial in zip(self.rows, plan["trials"], strict=True):
            row.update(id=trial["id"], arm=trial["arm"], screenshots=visual_review._images(trial["id"]))
            for path, data in zip(row["screenshots"], self.images, strict=True):
                (self.batch / path).write_bytes(data)
        (self.batch / "plan.json").write_text(json.dumps(plan))
        return plan

    def test_frozen_d2_and_d3_require_full_source_and_matching_papers(self):
        source = self.batch / "plan.json"
        manifest = self.batch / "visual-evidence.json"
        for suite in ("D2", "D3"):
            plan = self.frozen_plan(suite)
            write_report(self.batch, self.rows)
            manifest.write_text(json.dumps(visual_review._snapshot(self.batch, self.rows)[0]))
            (self.batch / "summary.json").write_text(json.dumps({"suite": suite}))
            with contextlib.redirect_stderr(io.StringIO()) as log:
                self.assertEqual(judge.main(self.args + ["--dry-run"]), 0)
            self.assertIn("旧图版未绑定", log.getvalue())
            source.write_text(json.dumps(dict(plan, seed=None)))
            with self.assertRaisesRegex(ValueError, "旧批次计划"):
                judge.main(self.args)
            plan["trials"][0]["sha256"] = "0" * 64
            source.write_text(json.dumps(plan))
            with self.assertRaisesRegex(ValueError, "题面"):
                judge.main(self.args)
        self.request.assert_not_called()

    def record_d5_judges(self):
        self.frozen_plan("D5-full", "D5.1")
        write_report(self.batch, self.rows, paper_suite="D5-full")
        summary = self.batch / "summary.json"
        summary.write_text(json.dumps(dict(json.loads(summary.read_bytes()), scorer="D5.1")))
        visual_review.prepare(self.batch, self.rows)
        original_plan = judge._plan
        frozen = json.loads((judge.HERE / "d5-reference.json").read_bytes())

        def d5_plan(*args):
            plan = dict(original_plan(*args), scorer="D5.1", sources=frozen["judge_sources"])
            del plan["author_aliases"]
            return plan

        with patch("judge._plan", side_effect=d5_plan):
            self.assertEqual(judge.main(self.args), 0)
        self.request.reset_mock()
        self.catalog.reset_mock()

    def test_legacy_review_refuses_to_guess_unknown_aliases_from_missing_assignments(self):
        self.catalog.return_value = ("mock", {"Author": "a" * 64, "Alias": "a" * 64, "Peer": "b" * 64})
        self.record_d5_judges()
        plan = json.loads((self.out / "plan.json").read_bytes())
        self.assertEqual(plan["jobs"]["Alias"], [])
        self.assertNotIn("author_aliases", plan)
        target = Path(self.enterContext(tempfile.TemporaryDirectory())) / "report"
        with self.assertRaisesRegex(ValueError, "旧版派发计划无法复原"):
            judge.main(["review", str(self.batch), "--out", str(target)])
        self.assertFalse(target.exists())
        self.request.assert_not_called()
        self.catalog.assert_not_called()

    def test_offline_review_rebuilds_d5_full_from_frozen_receipts_without_inference(self):
        self.record_d5_judges()
        before = {p: p.read_bytes() for p in self.batch.rglob("*") if p.is_file()}
        target = Path(self.enterContext(tempfile.TemporaryDirectory())) / "report"
        args = ["review", str(self.batch), "--out", str(target)]
        self.assertEqual(judge.main(args), 0)
        if os.name == "posix":
            self.assertEqual(target.stat().st_mode & 0o777, 0o700)
        self.assertEqual(before, {p: p.read_bytes() for p in self.batch.rglob("*") if p.is_file()})
        with ZipFile(target / "judge-results.zip") as archive:
            page = archive.read("judge-report.html").decode()
            self.assertIn("交互评分器 D5.1", page)
            self.assertIn(f"视觉报告评分器 {trial.SCORER}", page)
            self.assertIn("离线复核 · 沿用 D5.1 评审回执", page)
            report = json.loads(archive.read("judge-summary.json"))
            self.assertTrue(report["config"]["offline_review"])
            self.assertEqual(report["scorer"], trial.SCORER)
            self.assertEqual(report["ratings"], json.loads(before[self.out / "judge-summary.json"])["ratings"])
            self.assertEqual(set(archive.namelist()), {"judge-report.html", "judge-summary.json"}
                             | {s for r in self.rows for s in r["screenshots"]})
        with self.assertRaises(ValueError):
            judge.main(args)
        self.request.assert_not_called()
        self.catalog.assert_not_called()

    def test_review_replays_same_weight_exclusions_for_unselected_authors(self):
        self.add_group("Second")
        self.catalog.return_value = ("mock", {"Author": "a" * 64, "Alias": "a" * 64,
                                               "Peer": "b" * 64, "Other": "c" * 64})
        target = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for host, options in (("command", ["--models", "Alias", "Peer"]),
                              ("codex", ["--all", "--exclude", "Author", "Other"])):
            self.config = {"host": host}
            self.publish("D6")
            source = self.batch / host
            run = self.args[:-1] + options + ["--out", str(source)]
            self.assertEqual(judge.main(run), 0)
            self.assertEqual(judge.main(run + ["--resume"]), 0)
            self.assertEqual(self.request.call_count, 9)
            self.request.reset_mock()
            self.catalog.reset_mock()
            path = source / "plan.json"
            plan = json.loads(path.read_bytes())
            self.assertEqual(plan["author_aliases"], {"Author": "a" * 64})
            self.assertEqual(plan["jobs"]["Alias"], sorted(row["id"] for row in self.rows[3:]))
            review = ["review", str(self.batch), "--judges", str(source), "--out", str(target / host)]
            for aliases in ({}, {"Second": "b" * 64}, {"Author": "a" * 64, "Other": "c" * 64}):
                path.write_text(json.dumps(dict(plan, author_aliases=aliases)))
                with self.assertRaisesRegex(ValueError, "派发计划"):
                    judge.main(review)
            path.write_text(json.dumps(plan))
            self.assertEqual(judge.main(review), 0)
            saved = json.loads((source / "judge-summary.json").read_bytes())
            rebuilt = json.loads((target / host / "judge-summary.json").read_bytes())
            self.assertEqual(rebuilt["ratings"], saved["ratings"])
            self.assertEqual(rebuilt["overall"]["paired"], 2)
            self.request.assert_not_called()
            self.catalog.assert_not_called()

    def test_review_of_interrupted_d6_preserves_pending_claims_and_missing_votes(self):
        self.publish("D6")
        self.request.side_effect = [OK, KeyboardInterrupt()]
        with self.assertRaises(KeyboardInterrupt):
            judge.main(self.args)
        self.request.reset_mock()
        self.catalog.reset_mock()
        target = Path(self.enterContext(tempfile.TemporaryDirectory())) / "report"
        args = ["review", str(self.batch), "--out", str(target)]
        self.assertEqual(judge.main(args), 1)
        data = json.loads((target / "judge-summary.json").read_bytes())
        self.assertEqual(data["overall"]["paired"], 0)
        self.assertEqual(data["unissued"], 1)
        self.assertEqual(data["review"]["interaction_gap"], [])
        self.assertCountEqual([r.get("error") for r in data["ratings"]["critic"].values()],
                              [None, "未签发", "已签发但未收到评分"])
        self.request.assert_not_called()
        self.catalog.assert_not_called()

    def test_review_refuses_changed_images_sources_identity_or_rating_before_publication(self):
        self.publish("D6-full")
        source = self.batch / "other"
        self.assertEqual(judge.main(self.args + ["--out", str(source)]), 0)
        self.request.reset_mock()
        self.catalog.reset_mock()
        target = Path(self.enterContext(tempfile.TemporaryDirectory())) / "report"
        args = ["review", str(self.batch), "--judges", str(source), "--out"]
        with self.assertRaises(ValueError):
            judge.main(args + [str(self.batch / "unsafe")])
        plan = source / "plan.json"
        receipt = next((source / "receipts").glob("*.json"))
        forged = json.loads(receipt.read_bytes())
        forged["rating"]["scores"] = [2] * 5
        shot = self.rows[0]["screenshots"][0]
        for path, data in [(source / shot, self.images[1]), (self.batch / shot, self.images[1]),
                           (plan, plan.read_bytes().replace(b"dom_checks.py", b"unknown.py")),
                           (receipt, b"{}"), (receipt, json.dumps(forged).encode())]:
            original = path.read_bytes()
            self.assertNotEqual(original, data)
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                judge.main(args + [str(target)])
            self.assertFalse(target.exists())
            path.write_bytes(original)
        self.assertEqual(judge.main(args + [str(target)]), 0)
        self.request.assert_not_called()
        self.catalog.assert_not_called()

    def test_d4_scoring_keeps_the_d3_judging_protocol(self):
        self.publish("D4")
        self.assertEqual(judge.main(self.args + ["--dry-run"]), 0)
        self.assertEqual(judge.main(self.args), 0)
        self.assertEqual(judge.main(self.args + ["--resume"]), 0)
        self.assertEqual(self.request.call_count, 3)
        report = json.loads((self.out / "judge-summary.json").read_bytes())
        self.assertEqual((report["config"]["suite"], report["config"]["source_suite"]), ("D3", "D4"))
        self.assertIn("D4 原始截图 · D3 评审协议", self.console.getvalue())
        page = (self.out / "judge-report.html").read_text()
        self.assertIn("D4 视觉盲评", page)
        self.assertIn("D4 原始截图", page)
        self.assertIn("通用设计入口", page)

    def test_d4_missing_plan_cannot_be_relabelled_by_a_d3_summary(self):
        summary = self.batch / "summary.json"
        previous = summary.read_bytes()
        self.publish("D4")
        (self.batch / "plan.json").unlink()
        summary.write_bytes(previous)
        for extra in (["--dry-run"], []):
            with self.assertRaisesRegex(ValueError, "plan.json"):
                judge.main(self.args + extra)
        self.request.assert_not_called()
        self.catalog.assert_not_called()

    def test_changed_prompt_or_configuration_with_the_same_images_stops_before_dispatch(self):
        self.publish("D4-lite")
        source = self.batch / "plan.json"
        changed = json.loads(source.read_bytes())
        changed["trials"][0]["sha256"] = "f" * 64
        for plan in (changed, fixture_plan(self.rows, "D4-lite", {"host": "codex"})):
            source.write_text(json.dumps(plan))
            with self.assertRaisesRegex(ValueError, "计划"):
                judge.main(self.args)
        self.request.assert_not_called()

    def test_mixed_d3_d4_metadata_stops_both_visual_reports(self):
        plan = fixture_plan(self.rows, "D4", self.config)
        (self.batch / "plan.json").write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError, "版本"):
            judge.main(self.args + ["--dry-run"])
        with self.assertRaisesRegex(ValueError, "版本"):
            visual_review.reveal(self.batch)
        self.request.assert_not_called()
        self.assertFalse((self.batch / "visual-report.html").exists())
        with self.assertRaisesRegex(ValueError, "版本"):
            visual_review.pack(self.batch)
        self.assertFalse((self.batch / "results.zip").exists())
        (self.batch / "summary.json").unlink()
        with self.assertRaisesRegex(ValueError, "summary.json"):
            judge.main(self.args + ["--dry-run"])

    def test_mismatched_plan_stops_before_preview_or_dispatch(self):
        source = self.batch / "plan.json"
        plan = fixture_plan(self.rows, config=self.config)
        trials = plan["trials"]
        for change in (dict(trials=trials[:-1]), dict(trials=trials + trials[:1]),
                       dict(trials=[dict(trials[0], arm="B"), *trials[1:]]),
                       dict(config={"host": "codex"})):
            source.write_text(json.dumps(dict(plan, suite="D3", **change)))
            for extra in (["--dry-run"], []):
                with self.assertRaisesRegex(ValueError, "批次计划"):
                    judge.main(self.args + extra)
        self.request.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_recheck_origin_and_panel_are_visible_only_in_report(self):
        for suite, title in (("D2-recheck", "D2 原答离线复查"), ("D3-recheck", "D3 原答离线复查")):
            self.publish(suite)
            out = self.batch / suite
            args = self.args + ["--out", str(out)]
            self.assertEqual(judge.main(args + ["--dry-run"]), 0)
            self.assertEqual(judge.main(args), 0)
            with ZipFile(out / "judge-results.zip") as archive:
                page = archive.read("judge-report.html").decode()
                self.assertIn(title, page)
                self.assertIn("评委档位 · full", page)
                self.assertNotIn("通用设计入口", page)
                config = json.loads(archive.read("judge-summary.json"))["config"]
                self.assertEqual(config["source_suite"], suite)
        self.assertTrue(all(c.args[3] == judge.PROMPT for c in self.request.call_args_list))

    def test_blind_request_snapshot_and_archive_are_independent(self):
        self.add_group("writer")
        self.add_group("unpaired", complete=False)
        files = ["scores.csv", "summary.json", "report.html", "visual.csv", "visual-evidence.json"]
        before = {name: (self.batch / name).read_bytes() for name in files}
        self.assertEqual(judge.main(self.args), 0)
        self.assertEqual(self.request.call_count, 9)
        self.assertEqual(sum(c.args[1] == "author" for c in self.request.call_args_list), 3)
        for call in self.request.call_args_list:
            host, model, digest, prompt, images, timeout = call.args
            self.assertEqual((host, digest, images, timeout), ("ollama", self.catalog.return_value[1][model],
                                                              self.images, 600))
            self.assertEqual(prompt, judge.PROMPT)
            for text in ["Author", "writer", "私有诊断", "A 组", "B 组", "C 组", self.rows[0]["id"]]:
                self.assertNotIn(text, prompt)
        self.assertEqual(before, {name: (self.batch / name).read_bytes() for name in files})
        with ZipFile(self.out / "judge-results.zip") as archive:
            names = {"judge-report.html", "judge-summary.json"} | {s for r in self.rows[:6] for s in r["screenshots"]}
            self.assertEqual(set(archive.namelist()), names)
            self.assertIn("&lt;script&gt;", archive.read("judge-report.html").decode())
            stats = json.loads(archive.read("judge-summary.json"))["overall"]
            self.assertEqual((stats["paired"], stats["planned"]), (2, 3))
            self.assertEqual(stats["arms"]["C"]["mean_points"], 4)
        photo = self.rows[0]["screenshots"][0]
        (self.batch / photo).write_bytes(b"changed")
        self.assertEqual((self.out / photo).read_bytes(), self.images[0])
        with self.assertRaisesRegex(ValueError, "已变化"):
            judge.main(self.args + ["--resume"])
        self.assertEqual(self.request.call_count, 9)

    def test_timeouts_and_invalid_json_are_missing_and_never_retried(self):
        secret = "sensitive-diagnostic-29873b"
        self.request.side_effect = [TimeoutError(secret), (secret, {}, "ok"), (OK[0], {}, "truncated")]
        self.assertEqual(judge.main(self.args), 1)
        self.assertEqual(judge.main(self.args + ["--resume"]), 1)
        self.assertEqual(self.request.call_count, 3)
        self.assertNotIn(secret, self.console.getvalue())
        for path in self.out.rglob("*.json"):
            self.assertNotIn(secret.encode(), path.read_bytes())
        result = json.loads((self.out / "judge-summary.json").read_bytes())
        self.assertIsNone(result["overall"]["arms"]["A"]["points"])
        receipts = [json.loads(p.read_bytes()) for p in (self.out / "receipts").glob("*.json")]
        self.assertCountEqual([r["outcome"] for r in receipts], ["missing", "invalid", "invalid"])
        self.assertTrue(all(r["started_unix_ms"] > 0 and r["elapsed_ms"] >= 0 for r in receipts))
        with ZipFile(self.out / "judge-results.zip") as archive:
            self.assertNotIn(b"started_unix_ms", archive.read("judge-summary.json"))
            self.assertNotIn(b"elapsed_ms", archive.read("judge-summary.json"))

    def test_strict_votes_need_two_observations_and_integer_marks(self):
        valid = json.loads(OK[0])
        bad = [dict(valid, scores=[n, 1, 2, 0, 0]) for n in (True, "2", 1.0, -1, 3)]
        bad += [dict(valid, extra=1), dict(valid, scores=[1]), dict(valid, narrow=" "), dict(valid, wide=None)]
        texts = [json.dumps(v) for v in bad] + [OK[0][:-1] + ', "wide":"again"}', "[]", "{}"]
        plan = {"host": "codex", "models": {"m": None}, "effort": "medium", "timeout": 60}
        for text in texts:
            self.request.return_value = (text, {}, "ok")
            self.assertIn("error", judge._evaluate(plan, "m", self.images))

    def test_parallel_receipts_are_unique_and_resume_never_reissues(self):
        barrier = Barrier(3, timeout=10)

        def synchronized(*args, **kwargs):
            barrier.wait()
            return OK

        self.request.side_effect = synchronized
        self.assertEqual(judge.main(self.args + ["--jobs", "3"]), 0)
        self.assertEqual(self.request.call_count, 3)
        self.assertEqual(len(list((self.out / "issued").iterdir())), 3)
        self.assertEqual(len(list((self.out / "receipts").iterdir())), 3)
        self.assertEqual(judge.main(self.args + ["--resume"]), 0)
        self.assertEqual(self.request.call_count, 3)

    def distinct_pages(self):
        images = []
        for index, row in enumerate(self.rows):
            narrow = png(*VIEWPORTS["tasks"][0], ink=index)
            (self.batch / row["screenshots"][0]).write_bytes(narrow)
            images.append(narrow)
        self.publish()
        return images

    def test_each_wave_uses_different_pages_and_rotates_judges(self):
        pages = self.distinct_pages()
        self.catalog.return_value = ("mock", {model: None for model in ("one", "two", "three")})
        barrier = Barrier(3, timeout=5)

        def synchronized(*args, **kwargs):
            barrier.wait()
            return OK

        self.request.side_effect = synchronized
        self.assertEqual(judge.main(self.args + ["--jobs", "3"]), 0)
        calls = [(c.args[1], c.args[4][0]) for c in self.request.call_args_list]
        self.assertEqual(len(set(calls)), 9)
        for start in (0, 3, 6):
            wave = calls[start:start + 3]
            self.assertCountEqual([image for _, image in wave], pages)
            self.assertCountEqual([model for model, _ in wave], self.catalog.return_value[1])

    def test_late_success_cannot_reopen_a_paused_judge(self):
        pages = self.distinct_pages()
        self.catalog.return_value = ("mock", {"one": None, "two": None})
        first_wave = Barrier(2, timeout=5)
        stored = Event()
        write = judge._write

        def on_receipt(path, payload):
            write(path, payload)
            if path.parent.name == "receipts" and payload["outcome"] == "invalid":
                stored.set()

        def vote(host, model, digest, prompt, images, timeout, **kwargs):
            if model == "one" and images[0] in (pages[0], pages[2]):
                first_wave.wait()
                if images[0] == pages[0]:
                    return "{}", {}, "ok"
                self.assertTrue(stored.wait(5))
            return OK

        self.request.side_effect = vote
        with patch("judge._write", side_effect=on_receipt):
            self.assertEqual(judge.main(self.args + ["--jobs", "3", "--pause-invalid", "1"]), 1)
        self.assertCountEqual([c.args[1] for c in self.request.call_args_list], ["one"] * 2 + ["two"] * 3)
        summary = json.loads((self.out / "judge-summary.json").read_bytes())
        self.assertEqual(summary["unissued"], 1)
        self.assertIn("one", summary["paused"][0])
        self.assertEqual(judge.main(self.args + ["--resume", "--dry-run"]), 0)
        self.assertEqual(self.request.call_count, 5)
        self.assertEqual(judge.main(self.args + ["--resume"]), 1)
        self.assertEqual(self.request.call_count, 6)
        self.assertEqual(len({(c.args[1], c.args[4][0]) for c in self.request.call_args_list}), 6)

    def test_parallel_error_stops_new_claims(self):
        self.add_group("second")
        barrier = Barrier(2, timeout=10)

        def failed(*args, **kwargs):
            barrier.wait()
            raise TimeoutError()

        self.request.side_effect = failed
        self.assertEqual(judge.main(self.args + ["--jobs", "2", "--pause-errors", "1"]), 1)
        self.assertEqual(self.request.call_count, 2)
        self.request.side_effect = None
        self.assertEqual(judge.main(self.args + ["--resume", "--jobs", "2"]), 1)
        self.assertEqual(self.request.call_count, 9)

    def test_resume_after_interruption_does_not_reissue_even_if_plan_is_reformatted(self):
        self.add_group("second")
        self.request.side_effect = [OK, KeyboardInterrupt()]
        with self.assertRaises(KeyboardInterrupt):
            judge.main(self.args)
        plan = self.out / "plan.json"
        plan.write_text(json.dumps(json.loads(plan.read_bytes()), sort_keys=True) + "\n", encoding="utf8")
        self.request.side_effect = None
        args = self.args[:-1] + ["--models", "critic", "author", "--resume"]
        self.assertEqual(judge.main(args), 1)
        self.assertEqual(judge.main(self.args + ["--resume"]), 1)
        self.assertEqual(self.request.call_count, 9)
        with self.assertRaises(ValueError):
            judge.main(self.args)
        self.assertEqual(self.request.call_count, 9)

    def test_changed_model_image_or_receipt_refuses_resume_before_dispatch(self):
        self.request.side_effect = [OK, KeyboardInterrupt()]
        with self.assertRaises(KeyboardInterrupt):
            judge.main(self.args)
        args = self.args + ["--resume"]
        with patch("vision_hosts.catalog", return_value=("other", self.catalog.return_value[1])):
            with self.assertRaises(ValueError):
                judge.main(args)
        photo = self.out / self.rows[0]["screenshots"][0]
        receipt = next(p for p in (self.out / "receipts").glob("*.json") if p.stat().st_size)
        for path, data in [(photo, self.images[1]), (receipt, b"{}")]:
            saved = path.read_bytes()
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                judge.main(args)
            path.write_bytes(saved)
        self.assertEqual(self.request.call_count, 2)

    def test_damaged_png_with_matching_dimensions_and_manifest_stops_before_dispatch(self):
        photo = self.batch / self.rows[0]["screenshots"][0]
        valid = photo.read_bytes()
        for bad in (valid[:24], valid[:-12], valid[:33] + valid[-12:],
                    valid[:45] + bytes([valid[45] ^ 1]) + valid[46:]):
            photo.write_bytes(bad)
            visual_review.prepare(self.batch, self.rows)
            for extra in (["--dry-run"], []):
                with self.assertRaisesRegex(ValueError, "PNG"):
                    judge.main(self.args + extra)
        self.request.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_malformed_or_redirected_input_is_rejected_before_inference(self):
        image = self.batch / self.rows[-1]["screenshots"][0]
        image.write_bytes(b"broken")
        visual_review.prepare(self.batch, self.rows)
        with self.assertRaisesRegex(ValueError, "PNG"):
            judge.main(self.args)
        self.assertFalse(self.out.exists())
        image.unlink()
        image.symlink_to(self.batch / "scores.csv")
        with self.assertRaisesRegex(ValueError, "符号链接"):
            judge.main(self.args)
        self.request.assert_not_called()

    def test_ollama_aliases_vote_only_once_and_do_not_judge_their_own_weights(self):
        self.config = dict(host="ollama", environment={"digests": {"Author": "a" * 64, "new": "c" * 64}})
        self.publish()
        self.catalog.return_value = ("mock", {"one": "a" * 64, "two": "a" * 64})
        with self.assertRaisesRegex(ValueError, "其他评委"):
            judge.main(self.args)
        self.request.assert_not_called()
        self.add_group("new")
        args = self.args[:-1] + ["--models", "one", "two"]
        self.assertEqual(judge.main(args), 0)
        self.assertEqual(judge.main(args + ["--resume"]), 0)
        self.assertEqual(self.request.call_count, 3)
        self.assertIn("同权重", self.console.getvalue())

    def test_lost_receipt_or_claim_never_triggers_a_second_request(self):
        self.assertEqual(judge.main(self.args), 0)
        receipt = next((self.out / "receipts").glob("*.json"))
        receipt.unlink()
        self.assertEqual(judge.main(self.args + ["--resume"]), 1)
        (self.out / "issued" / receipt.stem).unlink()
        with self.assertRaisesRegex(ValueError, "缺少签发标记"):
            judge.main(self.args + ["--resume"])
        self.assertEqual(self.request.call_count, 3)
