"""Offline acceptance of all studies, answer boundaries, pairing and sealed replay."""
from collections import Counter
from contextlib import redirect_stdout, redirect_stderr
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import r25
import host23
import materials25 as m
import report25
from records23 import Reply, load, unknown
from paper import encode
from test_runner24 import answer as original_answer, replied
from trials25 import assess, trial


def answer(task):
    if task in m.NEW:
        return encode(dict(ready=True, answer=m.NEW[task].REFERENCE[task[5:]]))
    return original_answer(task)


def config(study="main", tasks=None, repeats=1):
    probe = study == "probe"
    return dict(host="ollama", mode="demand" if probe else "both", study=study, reader="tool",
                environment=dict(version="stub"), revision=dict(head=None, dirty=None, status_sha256=None),
                models=["m1"], seed="0123456789abcdef", repeats=repeats, max_output=2048, effort=None,
                retry=not probe, tasks=tasks or (list(m.PROBES) if probe else m.SUITES["all"]))


def from_csv(out, name):
    with (out / (name + ".csv")).open(encoding="utf-8", newline="") as data:
        return list(csv.DictReader(data))


class StudyTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "run"
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))

    def test_frozen_local_snapshot_original_30_and_all_papers(self):
        plan, book, papers = m.build(config())
        self.assertEqual(len(plan["trials"]), 324)
        self.assertEqual(len(set(book.text.values())), 54)
        self.assertEqual(len(m.RETEST), 30)
        self.assertEqual(len(m.SUITES["sample"]), 12)
        self.assertEqual(len(m.NEW), 24)
        for task in m.RETEST:
            self.assertEqual(book.text[task], m.old.question(task))
        for t in m.SUITES["all"]:
            self.assertTrue(assess(t, unknown("ok", answer(t)), book, [])[0].complete)
        for r in plan["trials"]:
            p = papers[r["id"]]
            self.assertIn(book.text[r["task"]], p.text)
            self.assertNotRegex(p.text, r"R2[12345]|hidden\.|\b(plus-|new-)\w+\d+\b")
            if r["arm"] == "A":
                self.assertFalse(p.guide_bytes or p.tools)
            elif r["mode"] == "fixed":
                self.assertEqual(set(p.pages), set(m.expected(r["task"])))
            else:
                self.assertTrue(p.tools)
                self.assertFalse(p.pages)
        for arm, entry_total, original, full in [
            ("B", 5574, (29190, 21320), (270476, 191880)),
            ("C", 4537, (24642, 17315), (229202, 155835)),
        ]:
            self.assertEqual(len("\n\n".join(book.guides[arm, s] for s in m.SKILLS).encode()), entry_total)
            for tasks, totals in ((m.old.OLD, original), (m.SUITES["all"], full)):
                for mode, total in zip(("fixed", "demand"), totals, strict=True):
                    self.assertEqual(sum(book.opening(dict(task=t, mode=mode, arm=arm)).guide_bytes
                                         for t in tasks), total)

    def test_leave_one_out_removes_entry_tools_preload_and_retry(self):
        plan, book, papers = m.build(config("impact", m.IMPACT, 4))
        self.assertEqual(len(papers), 192)
        cells = Counter()
        for row in plan["trials"]:
            p = papers[row["id"]]
            arm = row["arm"]
            cells[row["task"], arm, row["mode"], row["position"]] += 1
            self.assertEqual(set(p.entries), set(m.SKILLS) - {m.REMOVED.get(arm)})
            self.assertEqual(set(book.available(arm)), {k for k in m.MENU if m.OWNER[k] != m.REMOVED.get(arm)})
            retry = book.followup(row, p, [], p.text)
            self.assertEqual("recheck" in retry.pages, arm != "D")
            if arm != "C":
                for key in m.PACKAGE:
                    if m.OWNER[key] == m.REMOVED[arm]:
                        self.assertNotIn(book.guides["C", key], retry.text)
                        self.assertNotIn(key, p.pages)
        self.assertEqual(set(cells.values()), {1})

    def test_probe_requires_exact_receipt_and_content(self):
        plan, book, papers = m.build(config("probe"))
        self.assertEqual(len(papers), 24)
        for row in plan["trials"]:
            task = row["task"]
            wanted = list(m.expected(task))
            p = papers[row["id"]]
            self.assertTrue(p.tools)
            self.assertEqual(book.available("N"), book.available("P"))
            self.assertTrue(all(v not in p.text for v in book.stamps.values()))
            good = unknown("ok", encode(dict(ready=True, answer={k: book.stamps[k] for k in wanted})))
            self.assertTrue(assess(task, good, book, wanted)[0].complete)
            if wanted:
                self.assertFalse(assess(task, good, book, [])[0].complete)
                self.assertFalse(assess(task, unknown("ok", '{"ready":true,"answer":{}}'), book, wanted)[0].complete)
            else:
                self.assertFalse(assess(task, good, book, ["state"])[0].complete)

    def test_probe_unverified_and_failed_controls_are_visible(self):
        def fake(cfg, model, prompt, pages):
            if "必须一次读取" in prompt:
                return "", {}, "error", host23.diagnostics(error="item_or_tool"), []
            return (*replied('{"ready":true,"answer":{}}'), [])
        with patch("r25.select", return_value=(["m1"], {})), patch("ollama24.request", side_effect=fake):
            self.assertEqual(r25.main(["run", "--study", "probe", "--all", "--host", "ollama",
                                       "--out", str(self.out)]), 1)
        rows = from_csv(self.out, "summary")
        self.assertEqual(sum(r["read_state"] == "unverified" for r in rows), 11)
        self.assertEqual(sum(r["complete"] == "1" for r in rows), 2)
        self.assertIn("完整配对 1/12", (self.out / "REPORT.md").read_text(encoding="utf-8"))
        self.assertEqual(r25.main(["score", str(self.out)]), 1)

    def test_main_cli_retry_pack_replay_and_seal(self):
        title = {m.question(t).splitlines()[0]: t for t in m.SUITES["all"]}
        self.assertEqual(len(title), 54)

        def fake(cfg, model, prompt, pages=None):
            task, = [t for h, t in title.items() if h in prompt]
            result = replied("{" if task == "plus-db1" and "上次答卷" not in prompt else answer(task))
            return result if pages is None else (*result, list(m.expected(task)))

        with patch("r25.select", return_value=(["m1"], {})), patch("host23.request", side_effect=fake), \
                patch("ollama24.request", side_effect=fake):
            self.assertEqual(r25.main(["run", "--host", "ollama", "--all", "--suite", "all", "--both",
                                       "--retry", "--out", str(self.out)]), 0)
        rows = from_csv(self.out, "summary")
        self.assertEqual(sum(int(r["complete"]) for r in rows), 324)
        self.assertEqual(sum(int(r["retry"]) for r in rows), 6)
        self.assertEqual(sum(int(r["tokens"]) for r in rows), 330 * 20)
        self.assertEqual(sum(int(r["read_calls"]) for r in rows), 100)
        self.assertEqual({r["suite"] for r in rows}, {"original", "previous", "full"})
        for r in from_csv(self.out, "comparison"):
            if r["dimension"] == "all":
                self.assertEqual(int(r["pairs"]), len(m.SUITES[r["suite"]]))
        root = load(self.out / "manifest.json")["root"]
        self.assertEqual(r25.main(["pack", str(self.out), "--expect-root", root]), 0)
        again = self.out.parent / "again"
        with ZipFile(self.out.with_suffix(".zip")) as z:
            z.extractall(again)
        self.assertEqual(r25.main(["score", str(again), "--expect-root", root]), 0)
        for name in ["REPORT.md", "summary.csv", "totals.csv", "comparison.csv", "breakdown.csv"]:
            self.assertEqual((again / name).read_bytes(), (self.out / name).read_bytes())
        next((again / "papers").glob("*.md")).write_text("changed", encoding="utf-8")
        with self.assertRaises(ValueError):
            r25.main(["score", str(again)])

    def test_resume_does_not_repeat_an_issued_request(self):
        args = ["run", "--host", "ollama", "--all", "--tasks", "plus-review1", "--both", "--out", str(self.out)]
        with patch("r25.select", return_value=(["m1"], {})), \
                patch("host23.request", side_effect=KeyboardInterrupt), \
                patch("ollama24.request", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            r25.main(args)
        self.assertEqual(len(list((self.out / "issued").iterdir())), 1)
        reply = replied(answer("plus-review1"))
        with patch("r25.select", return_value=(["m1"], {})), patch("host23.request", return_value=reply) as normal, \
                patch("ollama24.request", return_value=(*reply, [])) as tools:
            self.assertEqual(r25.main(["resume", "--host", "ollama", "--out", str(self.out)]), 1)
        self.assertEqual(normal.call_count + tools.call_count, 5)
        self.assertTrue(all(r["pairs"] == "0" for r in from_csv(self.out, "comparison")))

    def test_invalid_settings_fail_before_discovery(self):
        with patch("r25.select") as catalog:
            for args in (["--study", "probe", "--retry"], ["--study", "probe", "--tasks", "read1"], ["--tasks", "read1"],
                         ["--study", "probe", "--reader", "local"], ["--study", "impact", "--tasks", "read3"]):
                with self.assertRaises(SystemExit):
                    r25.main(["run", "--all", "--host", "codex", "--out", str(self.out), *args])
            catalog.assert_not_called()

    def test_known_usage_on_failed_retries_is_not_lost(self):
        plan, book, papers = m.build(config(tasks=["plus-proof1"]))
        row = plan["trials"][0]
        def ask(row, phase, material):
            if phase == "first":
                return Reply("{", "ok", dict(unknown("ok").usage, input_tokens=200, output_tokens=50), 1, {}), []
            return unknown("error"), []
        result = trial(book, row, papers[row["id"]], ask)
        totals = report25.metrics([result], True)
        self.assertIsNone(totals["tokens"])
        self.assertEqual((totals["measured_tokens"], totals["measured"], totals["attempts"]), (250, 1, 2))

    def test_missing_cells_and_malformed_answers(self):
        plan, book, _ = m.build(config(tasks=["plus-proof1"]))
        with self.assertRaises(ValueError):
            list(report25.matched(plan["trials"][:-1], ("fixed", "demand"), "ABC"))
        for text in ('{"ready":1}', '{"ready":true,"answer":{},"answer":{}}', "{" * 33000, "[]"):
            self.assertEqual(assess("plus-proof1", unknown("ok", text), book, [])[0].status, "invalid")
