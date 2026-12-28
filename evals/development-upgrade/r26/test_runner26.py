"""Exercise dispatch, replay, accounting and pairing through synthetic receipts."""
from contextlib import redirect_stdout, redirect_stderr
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import materials26 as m
import host23
import hosts
import r26
import receipts26
import report26
from paper import digest, encode
from r24 import RESULTS
from records23 import load, unknown
from test_runner25 import answer as old_answer, config, from_csv, replied
from trials26 import trial


def answer(task):
    if task in m.NEW:
        return encode(dict(ready=True, answer=m.NEW[task].REFERENCE[task[5:]]))
    return old_answer(task)


def matrix(**options):
    return m.build(dict(config(tasks=m.SUITES["all"]), **{"quick": False, **options}))


class Trials(TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "batch"
        self.log = self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))
        self.args = ["run", "--host", "ollama", "--all", "--out", str(self.out)]
        self.catalog = self.enterContext(patch("r26.select", return_value=(["m1"], {})))

    def test_frozen_retests_and_restricted_menu(self):
        plan, book, papers = matrix()
        self.assertEqual(len(m.RETEST), 54)
        self.assertEqual(len(m.NEW), 24)
        self.assertEqual(len(set(book.text.values())), 78)
        for task in m.RETEST:
            self.assertEqual(book.text[task], m.prior.question(task))
        for row in plan["trials"]:
            paper = papers[row["id"]]
            task = row["task"]
            self.assertIsNone(row["reuse_of"])
            self.assertIn(book.text[task], paper.text)
            self.assertNotRegex(paper.text, r"R2[0-6]|hidden\.|\b(next-|plus-|new-)\w+\d+\b")
            self.assertEqual(paper.tools, bool(book.offered(row)))
            self.assertLessEqual(len(book.offered(row)), 2)
            self.assertTrue(set(paper.pages).isdisjoint(book.offered(row)))
            if row["arm"] == "A":
                self.assertFalse(paper.tools or paper.guide_bytes)
            elif row["mode"] == "fixed":
                self.assertEqual(set(paper.pages), set(m.expected(task)))
            if "simple" in task:
                self.assertFalse(paper.pages or paper.tools)
            if paper.tools:
                denied = next(k for k in m.MENU if k not in book.offered(row))
                with self.assertRaises(ValueError):
                    trial(book, row, paper, lambda *_: (unknown("ok", "{}"), [denied]))

    def test_impact_removes_entry_pages_and_retry(self):
        plan, book, papers = matrix(study="impact", tasks=m.IMPACT)
        self.assertEqual(len(papers), 96)
        for row in plan["trials"]:
            arm = row["arm"]
            paper = papers[row["id"]]
            self.assertEqual(set(paper.entries), set(m.SKILLS) - {m.REMOVED.get(arm)})
            denied = {k for k, owner in m.OWNER.items() if owner == m.REMOVED.get(arm)}
            self.assertTrue(denied.isdisjoint(book.offered(row)))
            retry = book.followup(row, paper, list(book.offered(row)), paper.text)
            self.assertTrue(denied.isdisjoint(retry.pages))
            self.assertEqual("recheck" in retry.pages, arm != "D")
            self.assertFalse(retry.tools)

    def test_strict_matrix_retry_seal_replay_and_tamper(self):
        titles = {m.question(t).splitlines()[0]: t for t in m.SUITES["all"]}
        self.assertEqual(len(titles), 78)

        def fake(cfg, model, prompt, pages=None):
            task, = [t for h, t in titles.items() if h in prompt]
            bad = task == "next-proof1" and "上次答卷" not in prompt
            response = replied("{" if bad else answer(task))
            if pages is None:
                return response
            return (*response, [k for k in m.expected(task) if k in pages], [])

        with patch("host23.request", side_effect=fake) as plain, patch("receipts26.request", side_effect=fake) as tool:
            self.assertEqual(r26.main(self.args + ["--suite", "all", "--both", "--reader", "tool",
                                                   "--strict", "--retry"]), 0)
        self.assertEqual(plain.call_count + tool.call_count, 474)
        rows = from_csv(self.out, "summary")
        self.assertEqual(len(rows), 468)
        self.assertTrue(all(r["complete"] == "1" for r in rows))
        self.assertEqual(sum(int(r["retry"]) for r in rows), 6)
        for r in from_csv(self.out, "comparison"):
            if r["dimension"] == "all":
                self.assertEqual(int(r["pairs"]), len(m.SUITES[r["suite"]]))
        root = load(self.out / "manifest.json")["root"]
        self.assertEqual(r26.main(["pack", str(self.out), "--expect-root", root]), 0)
        restored = self.out.parent / "restored"
        with ZipFile(self.out.with_suffix(".zip")) as archive:
            archive.extractall(restored)
        self.assertEqual(r26.main(["score", str(restored), "--expect-root", root]), 0)
        for name in RESULTS:
            self.assertEqual((self.out / name).read_bytes(), (restored / name).read_bytes())
        next((restored / "papers").glob("*.md")).write_text("changed", encoding="utf-8")
        with self.assertRaises(ValueError):
            r26.main(["score", str(restored)])

    def test_quick_never_crosses_arms_repeats_models_or_tools(self):
        plan, book, papers = matrix(quick=True, models=["m1", "m2"], repeats=2)
        by_id = {r["id"]: r for r in plan["trials"]}
        for row in plan["trials"]:
            if row["reuse_of"]:
                ref = by_id[row["reuse_of"]]
                for key in ("arm", "model", "repeat", "task", "paper"):
                    self.assertEqual(row[key], ref[key])
                self.assertEqual(papers[row["id"]].text, papers[ref["id"]].text)
                self.assertEqual(book.offered(row), book.offered(ref))
                self.assertEqual((ref["mode"], row["mode"]), ("fixed", "demand"))
        self.assertEqual(r26.main(["prepare", "--suite", "all", "--both", "--quick",
                                   "--out", str(self.out)]), 0)
        plan, _, _ = m.verify(self.out)
        self.assertEqual(len(from_csv(self.out, "queue")), 238)
        for r in plan["trials"]:
            if not r["reuse_of"]:
                (self.out / "answers" / (r["id"] + ".json")).write_text(answer(r["task"]), encoding="utf-8")
        self.assertEqual(r26.main(["score", str(self.out)]), 0)
        self.assertEqual(len(from_csv(self.out, "summary")), 238)
        changes = [r for r in from_csv(self.out, "comparison") if r["dimension"] == "all"]
        self.assertEqual(sum(int(r["pairs"]) for r in changes if r["left"] == "fixed-A" and
                             r["right"] == "demand-A"), 0)
        self.assertEqual(sum(int(r["pairs"]) for r in changes if r["left"] == "fixed-B" and
                             r["right"] == "demand-B"), 2)

    def test_probe_positive_and_no_read(self):
        self.assertEqual(len(m.PROBES), 48)
        self.assertEqual(sum(not keys for _, keys in m.PROBES.values()), 24)

        def fake(cfg, model, prompt, pages):
            self.assertEqual(set(pages), set(m.MENU))
            if "必须一次读取" in prompt:
                return "", {}, "error", host23.diagnostics(error="item_or_tool"), [], []
            return (*replied('{"ready":true,"answer":{}}'), [], [])

        with patch("receipts26.request", side_effect=fake):
            self.assertEqual(r26.main(self.args + ["--study", "probe"]), 1)
        rows = from_csv(self.out, "summary")
        self.assertEqual(len(rows), 96)
        self.assertEqual(sum(r["read_state"] == "unverified" for r in rows), 24)
        self.assertEqual(sum(int(r["complete"]) for r in rows), 48)

    def test_missing_denominators_and_no_retry(self):
        plan, book, papers = matrix(tasks=["read2"], study="probe", mode="demand", retry=False)
        row = plan["trials"][0]
        def attempt(status):
            return trial(book, row, papers[row["id"]], lambda *_: (unknown(status, "{}"), []))
        skipped, missing, error = attempt("ok"), attempt("missing"), attempt("error")
        result = report26.metrics([skipped, missing, error], False)
        self.assertEqual([result[k] for k in ("offered", "read", "skipped", "unverified")], [2, 0, 1, 1])
        self.assertIsNone(result["retry_rate"])
        plan, book, papers = matrix(tasks=["plus-review1"])
        row = plan["trials"][0]
        result = report26.metrics([attempt("ok"), attempt("missing")], True)
        self.assertEqual((result["retry_rate"], result["planned_retry_rate"]), (1, .5))

    def test_failed_continuation_preserves_observations_on_replay(self):
        def fake(model, messages, limit, tool=None):
            if len(messages) == 1:
                call = dict(function=dict(name="read_guides", arguments=dict(pages=["limits"])))
                return dict(role="assistant", content="", tool_calls=[call]), hosts.counts(
                    dict(input_tokens=50, output_tokens=20)), "ok"
            self.assertEqual((len(messages), limit, tool), (3, 2028, None))
            if self.turn == 1:
                self.turn += 1
                raise host23.Rejected("local_incomplete")
            return dict(role="assistant", content='{"ready":true,"answer":{}}'), hosts.counts({}), "ok"

        self.turn = 1
        with patch("host23.verify_ollama_weight"), patch("host23.ollama_chat", side_effect=fake):
            self.assertEqual(r26.main(self.args + ["--study", "probe", "--tasks", "read2"]), 1)
        self.assertEqual(r26.main(["score", str(self.out)]), 1)
        for row in from_csv(self.out, "summary"):
            self.assertEqual((row["tokens"], row["partial_tokens"]), ("", "70"))

    def test_false_partial_receipts_do_not_change_cost(self):
        plan, book, papers = matrix(tasks=["read2"], study="probe", mode="demand", retry=False)
        row = plan["trials"][0]
        paper = papers[row["id"]]
        record = dict(trial=row["id"], model=row["model"], phase="first", plan=plan["fingerprint"],
                      paper=paper.metadata(), raw="", status="error", usage={}, ns=1, reads=[],
                      diag=host23.diagnostics(error="host_error"))
        first = hosts.counts(dict(input_tokens=47, output_tokens=8))
        for data in (0, {}, [], [first, first], [dict(first, output_tokens=2049)]):
            record["partial_usage"] = data
            saved = dict(record=record, sha256=digest(encode(record).encode()))
            with self.assertRaises(ValueError):
                receipts26.parse(saved, plan, row, "first", paper)

    def test_budget_and_resume_are_bounded(self):
        with patch("host23.request") as host:
            self.assertEqual(r26.main(["budget", "--host", "ollama", "--all", "--quick", "--both"]), 0)
            host.assert_not_called()
        args = self.args + ["--both", "--quick", "--tasks", "plus-money3"]
        with patch("host23.request", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            r26.main(args)
        self.assertEqual(r26.main(["progress", str(self.out)]), 0)
        with patch("host23.request", return_value=replied(answer("plus-money3"))) as request:
            self.assertEqual(r26.main(["resume", "--host", "ollama", "--out", str(self.out)]), 1)
            self.assertEqual(request.call_count, 4)
        self.assertEqual(sum(r["status"] == "missing" for r in from_csv(self.out, "summary")), 1)
