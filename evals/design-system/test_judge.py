"""Exercise the D3 judging CLI with synthetic screenshots, never an installed model."""
import contextlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import zlib

import judge
from compare_report import write_report
from page_checks import VIEWPORTS
import visual_review


def png(width, height):
    def chunk(name, content):
        return struct.pack(">I", len(content)) + name + content + struct.pack(">I", zlib.crc32(name + content))

    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    pixels = zlib.compress(bytes((width + 1) * height))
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
        self.add_group("Author")

    def add_group(self, model, complete=True):
        for arm in "BAC":
            key = f"{len(self.rows):016x}"
            ready = arm != "C" or complete
            shots = visual_review._images(key) if ready else []
            for path, data in zip(shots, self.images):
                (self.batch / path).write_bytes(data)
            self.rows.append(dict(id=key, model=model, arm=arm, case="tasks", repeat=1, screenshots=shots,
                                  status="rated" if ready else "missing", checks={}, reason="私有诊断",
                                  points=8 if ready else None, tokens=None, seconds=None))
        write_report(self.batch, self.rows)
        visual_review.prepare(self.batch, self.rows)

    def test_preview_gates_and_empty_selection_do_not_infer_or_write(self):
        self.assertEqual(judge.main(["list"]), 0)
        self.assertEqual(judge.main(self.args + ["--host", "codex", "--dry-run"]), 0)
        self.assertIn("整批计划 3 次", self.console.getvalue())
        for extra in (["--host", "codex"], ["--max-requests", "2"], ["--timeout", "0"],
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
        self.rows[0]["points"] = 5
        write_report(self.batch, self.rows)
        self.assertEqual(judge.main(self.args), 0)
        self.rows[0]["points"] = 6
        write_report(self.batch, self.rows)
        with self.assertRaisesRegex(ValueError, "交互分"):
            judge.main(self.args + ["--resume"])
        self.assertEqual(self.request.call_count, 3)

    def test_recheck_origin_and_panel_are_visible_only_in_report(self):
        (self.batch / "plan.json").write_text(json.dumps({"suite": "D2-recheck", "config": {"host": "demo"}}))
        self.assertEqual(judge.main(self.args), 0)
        with ZipFile(self.out / "judge-results.zip") as archive:
            page = archive.read("judge-report.html").decode()
            self.assertIn("D2 原答按 D3 复查", page)
            self.assertIn("评委档位 · full", page)
            config = json.loads(archive.read("judge-summary.json"))["config"]
            self.assertEqual(config["source_suite"], "D2-recheck")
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

    def test_strict_votes_need_two_observations_and_integer_marks(self):
        valid = json.loads(OK[0])
        bad = [dict(valid, scores=[n, 1, 2, 0, 0]) for n in (True, "2", 1.0, -1, 3)]
        bad += [dict(valid, extra=1), dict(valid, scores=[1]), dict(valid, narrow=" "), dict(valid, wide=None)]
        texts = [json.dumps(v) for v in bad] + [OK[0][:-1] + ', "wide":"again"}', "[]", "{}"]
        plan = {"host": "codex", "models": {"m": None}, "effort": "medium", "timeout": 60}
        for text in texts:
            self.request.return_value = (text, {}, "ok")
            self.assertIn("error", judge._evaluate(plan, "m", self.images))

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
        config = dict(host="ollama", environment={"digests": {"Author": "a" * 64, "new": "c" * 64}})
        (self.batch / "plan.json").write_text(json.dumps({"config": config}), encoding="utf8")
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
