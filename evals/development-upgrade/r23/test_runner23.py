"""Offline R23 acceptance. No client or model service is required."""
from contextlib import redirect_stdout, redirect_stderr
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import r23
import host23
from materials23 import MENU, ROUTES, SUITES, TOPIC_PAGE, prepare, selection, verify
from paper import ROOT, decode, encode, save
from records23 import load
from test_grading23 import REFERENCES, submit
from booklet import topic

USAGE = dict(input_tokens=42, cached_input_tokens=18, output_tokens=9, reasoning_output_tokens=3)


def reply(text, usage=USAGE, status="ok"):
    return text, usage, status, host23.diagnostics(error="host_error" if status == "error" else None)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.out = self.home / "study"
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))

    def rows(self, name):
        with (self.out / (name + ".csv")).open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def submit_all(self, plan):
        for row in plan["trials"]:
            (self.out / "answers" / (row["id"] + ".json")).write_text(
                submit(REFERENCES[row["task"]]), encoding="utf-8")

    def roundtrip(self):
        root = load(self.out / "manifest.json")["root"]
        original = (self.out / "REPORT.md").read_bytes()
        (self.out / "unrelated.txt").write_text("private", encoding="utf-8")
        self.assertEqual(r23.main(["pack", str(self.out), "--expect-root", root]), 0)
        restored = self.home / "restored"
        with ZipFile(self.home / "study.zip") as archive:
            self.assertNotIn("unrelated.txt", archive.namelist())
            archive.extractall(restored)
        self.assertEqual(r23.main(["score", str(restored), "--expect-root", root]), 0)
        self.assertEqual((restored / "REPORT.md").read_bytes(), original)
        with self.assertRaises(FileExistsError):
            r23.score(self.out, pack=True)

    def test_blind_materials_and_full_manual_replay(self):
        plan = prepare(self.out, ["m1", "m2"], SUITES["full"], 3)
        self.assertEqual(len(plan["trials"]), 432)
        self.assertEqual(len(self.rows("queue")), 432)
        self.assertEqual(verify(self.out)[0], plan)
        for t in SUITES["full"]:
            items = [r for r in plan["trials"] if r["task"] == t and r["model"] == "m1"]
            self.assertEqual(len({(r["arm"], r["position"]) for r in items}), 9)
            for row in items[:3]:
                paper = (self.out / "papers" / (row["id"] + ".md")).read_text(encoding="utf-8")
                self.assertNotRegex(paper, r"R2[123]|hidden\.|[ABC] 组|\b" + t + r"\b")
                self.assertNotIn("```json", paper)
                self.assertIn("ready", paper)
        with self.assertRaisesRegex(ValueError, "manual answers"):
            r23.score(self.out)
        self.assertFalse((self.out / "manifest.json").exists())
        self.submit_all(plan)
        self.assertEqual(r23.score(self.out), 0)
        self.assertTrue(all(r["complete"] == "72" and not r["tokens"] for r in self.rows("totals")))
        self.roundtrip()

    def test_dynamic_reads_only_selected_pages_and_counts_each_call_once(self):
        plan = prepare(self.out, ["x"], ["async4"], host="command", dynamic=True, retry=True)
        sent = []
        correct = submit(REFERENCES["async4"])

        def respond(config, model, text):
            sent.append(text)
            if "为当前工作选择资料" in text:
                self.assertNotIn("# Recover from", text)
                return reply(encode(dict(pages=["handoff", "limits"])))
            return reply(correct if "上次答卷" in text else "{")

        with patch("host23.request", side_effect=respond):
            self.assertEqual(r23.dispatch(self.out, *verify(self.out), 1), 0)
        self.assertEqual(len(sent), 8)
        rows = {r["arm"]: r for r in self.rows("summary")}
        self.assertEqual([rows[a]["tokens"] for a in "ABC"], ["102", "153", "153"])
        self.assertEqual([rows[a]["first_issue"] for a in "ABC"], ["json"] * 3)
        for arm in "ABC":
            row = rows[arm]
            self.assertEqual((row["complete"], row["recovered"], row["effective"]), ("1", "1", "1"))
            data = decode(row["sent"])
            if arm == "A":
                self.assertNotIn("select", data)
                self.assertFalse(data["first"]["files"])
                continue
            self.assertEqual((row["extra_pages"], row["omitted_pages"]), ("2", "1"))
            self.assertEqual(len(data["select"]["files"]), 2)
            self.assertEqual([Path(p).stem for p in data["first"]["files"][-2:]], ["invariants", "integration"])
            self.assertEqual(len(data["retry"]["files"]), 4 + (arm == "C"))
            for name in data["first"]["files"][-2:]:
                self.assertTrue(any((ROOT / name).read_text(encoding="utf-8").strip() in t for t in sent))
        self.assertEqual(plan["study"], "dynamic")
        self.roundtrip()

    def test_recheck_selected_early_is_not_duplicated(self):
        prepare(self.out, ["x"], ["money1"], host="command", dynamic=True, retry=True)
        with patch("host23.request", side_effect=lambda c, m, p: reply(
                '{"pages":["recheck"]}' if "为当前工作选择资料" in p else "{}")):
            self.assertEqual(r23.dispatch(self.out, *verify(self.out), 1), 1)
        for row in self.rows("summary"):
            files = decode(row["sent"])["retry"]["files"]
            self.assertEqual(sum(f.endswith("recheck.md") for f in files), int(row["arm"] != "A"))

    def test_selection_rejects_bad_shapes_without_guessing(self):
        for raw in ('{"pages":["state","state"]}', '{"pages":"state"}', '{"pages":["../file"]}',
                    '{"pages":[{}]}', '{"pages":[],"extra":true}', '{"pages":[],"pages":[]}', '[]'):
            self.assertEqual(selection("route1", raw, "ok")[0].status, "invalid")
        prepare(self.out, ["x"], ["review1"], host="command", dynamic=True, retry=True)
        with patch("host23.request", side_effect=lambda c, m, p: reply(
                'oops' if "为当前工作选择资料" in p else submit(REFERENCES["review1"]))) as mock:
            self.assertEqual(r23.dispatch(self.out, *verify(self.out), 1), 1)
        self.assertEqual(mock.call_count, 3)
        self.assertTrue(all(r["first_sent"] == "False" and r["retry"] == "0"
                            and r["status"] == "invalid" and not r["omitted_pages"]
                            for r in self.rows("summary") if r["arm"] != "A"))

    def test_routing_has_separate_plan_valid_and_common_denominators(self):
        plan = prepare(self.out, ["x"], SUITES["routing"])
        self.assertEqual({len(p) for _, p in ROUTES.values()}, {0, 1, 2, 3})
        for row in plan["trials"]:
            pages = ROUTES[row["task"]][1] if row["arm"] == "A" else list(MENU)
            value = "bad" if row["task"] == "route1" and row["arm"] == "C" else encode(dict(pages=pages))
            (self.out / "answers" / (row["id"] + ".json")).write_text(value, encoding="utf-8")
        self.assertEqual(r23.score(self.out), 1)
        common = {r["arm"]: r for r in self.rows("selection") if not r["model"] and r["scope"] == "common"}
        self.assertEqual([common[a]["valid"] for a in "ABC"], ["12", "12", "11"])
        self.assertEqual([common[a]["n"] for a in "ABC"], ["11"] * 3)
        self.assertEqual([common[a]["all_pages"] for a in "ABC"], ["0", "11", "11"])
        self.assertEqual(common["A"]["select_exact"], "11")
        self.assertEqual(common["B"]["extra_pages"], common["C"]["extra_pages"])
        self.assertEqual(common["C"]["omitted_pages"], "0")
        self.assertEqual(common["C"]["hit_pages"], "14")

    def test_tampering_and_source_changes(self):
        prepare(self.out, ["x"], ["proof1"], host="command")
        with patch("host23.request", return_value=reply(submit(REFERENCES["proof1"]))):
            self.assertEqual(r23.dispatch(self.out, *verify(self.out), 1), 0)
        with self.assertRaisesRegex(ValueError, "root mismatch"):
            r23.score(self.out, "0" * 64)
        path = next((self.out / "receipts").glob("*.json"))
        original = path.read_bytes()
        for field in ("usage", "ns", "raw", "diag", "status"):
            data = load(path)
            if field == "usage":
                data["record"]["usage"]["input_tokens"] += 1000
            else:
                data["record"][field] = None
            save(path, data)
            with self.assertRaisesRegex(ValueError, "sealed inputs changed"):
                r23.score(self.out)
            path.write_bytes(original)
        (self.out / "manifest.json").unlink()
        data = load(path)
        data["record"]["usage"]["input_tokens"] += 1000
        save(path, data)
        with self.assertRaisesRegex(ValueError, "changed receipt"):
            r23.replay(self.out, *verify(self.out))
        self.assertFalse((self.out / "manifest.json").exists())
        paper = next((self.out / "papers").glob("*.md"))
        paper.write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "changed paper"):
            verify(self.out)

    def test_resume_never_reissues_an_interrupted_trial(self):
        plan = prepare(self.out, ["x"], ["async1"], host="command", environment={}, dynamic=True)
        correct = submit(REFERENCES["async1"])
        with patch("host23.request", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                r23.dispatch(self.out, *verify(self.out), 1)
        self.assertEqual(len(list((self.out / "issued").iterdir())), 1)
        argv = ["resume", "--host", "command", "--out", str(self.out)]
        with patch("r23.select", return_value=(["x"], {})), patch("host23.request", side_effect=lambda c, m, p: reply(
                '{"pages":[]}' if "为当前工作选择资料" in p else correct)):
            self.assertEqual(r23.main(argv), 1)
            with self.assertRaisesRegex(ValueError, "sealed"):
                r23.main(argv)
        self.assertEqual(self.rows("paired")[0]["excluded"], "1")
        self.assertEqual(len(plan["trials"]), 3)
        missing, = [r for r in self.rows("summary") if r["status"] == "missing"]
        self.assertEqual((missing["calls"], decode(missing["sent"])), ("0", {}))

    def test_errors_excluded_and_truncations_retained_without_retry(self):
        prepare(self.out, ["x"], ["review1", "review2"], host="command", retry=True)
        responses = [reply("", {}, "error")] + [reply("", {}, "truncated")] * 5
        with patch("host23.request", side_effect=responses) as mock:
            self.assertEqual(r23.dispatch(self.out, *verify(self.out), 1), 1)
        self.assertEqual(mock.call_count, 6)
        self.assertEqual(self.rows("paired")[0]["paired"], "1")
        self.assertTrue(all(not r["tokens"] for r in self.rows("totals")))

    def test_invalid_budget_or_routing_combo_before_host(self):
        for opts in (["--suite", "routing", "--retry"], ["--suite", "routing", "--select-pages"],
                     ["--max-output", "4096"]):
            with self.assertRaises(SystemExit), patch("r23.select") as select:
                r23.main(["run", "--host", "command", "--all", "--out", str(self.out)] + opts)
            select.assert_not_called()

    def test_partial_selection_failure_has_distinct_denominators(self):
        plan = prepare(self.out, ["x"], ["db4", "review1"], host="command", retry=True, dynamic=True)
        positions = [r for r in plan["trials"] if r["arm"] != "A"]
        current = iter(positions)

        def respond(config, model, text):
            if "为当前工作选择资料" in text:
                row = next(current)
                if row["task"] == "db4":
                    self.assertIn("同一个事务", text)
                    if row["arm"] == "C":
                        return reply("oops")
                return reply(encode(dict(pages=[TOPIC_PAGE[topic(row["task"])]])))
            return reply("bad syntax")

        with patch("host23.request", side_effect=respond):
            self.assertEqual(r23.dispatch(self.out, *verify(self.out), 1), 1)
        candidate = next(r for r in self.rows("totals") if r["arm"] == "C")
        self.assertEqual(candidate["retry_rate"], "0.5")
        self.assertEqual(candidate["dev_retry_rate"], "1.0")
        self.assertEqual(candidate["first_tokens"], "51")
        self.assertEqual(candidate["tokens"], "204")
        self.assertEqual(candidate["false_positives"], "")
        self.assertEqual(candidate["false_release"], "")

    def test_dispatch_lock_prevents_overlapping_resume_and_early_seal(self):
        from records23 import dispatch_lock
        prepare(self.out, ["x"], ["review1"], host="command")
        with dispatch_lock(self.out):
            with self.assertRaisesRegex(ValueError, "active dispatcher"), patch("host23.request") as request:
                r23.dispatch(self.out, *verify(self.out), 1)
            request.assert_not_called()
            self.assertFalse((self.out / "manifest.json").exists())
        with patch("host23.request", return_value=reply(submit(REFERENCES["review1"]))):
            self.assertEqual(r23.dispatch(self.out, *verify(self.out), 1), 0)
        with self.assertRaisesRegex(ValueError, "root mismatch"):
            r23.score(self.out, "")

    def test_missing_measurements_are_unknown_and_never_advertised_as_free(self):
        prepare(self.out, ["x"], ["review1"], host="command", dynamic=True)
        with patch("host23.request", side_effect=lambda c, m, p: (
                reply('{"pages":[]}', {}) if "为当前工作选择资料" in p else reply(submit(REFERENCES["review1"])))):
            self.assertEqual(r23.dispatch(self.out, *verify(self.out), 1), 0)
        for row in self.rows("totals"):
            self.assertEqual(bool(row["tokens_per_success"]), row["arm"] == "A")
            self.assertEqual(row["first_tokens"], "51")

    def test_actual_runner_command_path_and_offline_score(self):
        import os
        if os.name == "nt":
            self.skipTest("POSIX executable adapter")
        program = self.home / "mock-cli"
        program.write_text("#!/usr/bin/env python3\nimport sys\nassert 'pages' in sys.stdin.read()\n"
                           "print('{\"pages\":[]}')\n", encoding="utf-8")
        program.chmod(0o700)
        self.assertEqual(r23.main(["run", "--host", "command", "--program", str(program),
                                   "--models", "m1", "m2", "--jobs", "2", "--suite", "routing",
                                   "--out", str(self.out)]), 0)
        program.unlink()
        self.assertEqual(r23.score(self.out), 0)
        self.assertEqual(len(self.rows("summary")), 72)
        self.assertTrue(all(r["complete"] == "2" and not r["tokens"] for r in self.rows("totals")))

    def test_compare_matches_six_observations_and_rejects_mixed_budgets(self):
        fixed = self.home / "fixed"
        other = self.home / "other"
        for path, dynamic, budget in ((fixed, False, 2048), (self.out, True, 2048), (other, True, 4096)):
            prepare(path, ["x"], ["proof1", "proof2"], host="ollama", dynamic=dynamic, max_output=budget)

            def answer(config, model, text):
                if dynamic and "电子票离线闸机" in text:
                    return reply("", {}, "error")
                if "为当前工作选择资料" in text:
                    return reply('{"pages":["decision"]}')
                task = "proof1" if "车站双屏播报" in text else "proof2"
                return reply(submit(REFERENCES[task]))

            with patch("host23.request", side_effect=answer):
                r23.dispatch(path, *verify(path), 1)
        with patch("host23.request") as request:
            with self.assertRaisesRegex(ValueError, "budgets"):
                r23.compare_runs(fixed, other)
            self.assertEqual(r23.main(["compare", str(fixed), str(self.out)]), 0)
            request.assert_not_called()
        for row in self.rows("comparison"):
            self.assertEqual(row["pairs"], "1")
            self.assertEqual(row["ties"], "1")
            self.assertEqual(row["fixed_tokens"], "51")
            self.assertEqual(row["dynamic_dev_retry_rate"], "")
            self.assertEqual(row["dynamic_tokens"], "51" if row["arm"] == "A" else "102")
