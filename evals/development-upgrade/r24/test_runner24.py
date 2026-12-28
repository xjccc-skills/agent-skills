"""Offline acceptance through the same CLI, assignment, evidence and reporting path."""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import r24
import host23
from materials24 import HERE, SKILLS, NEW, OLD, SUITES, Book, category, expected, local_pages, question, schedule, verify
from paper import ROOT, decode, digest, encode, save
from records23 import load
from test_grading23 import REFERENCES
from trials24 import assess
from records23 import unknown


def answer(task):
    inner = REFERENCES[task] if task in OLD else NEW[task].REFERENCE[task.removeprefix("new-")]
    return encode(dict(ready=True, answer=inner))


def replied(text, tokens=15, status="ok"):
    usage = dict(input_tokens=tokens, output_tokens=5) if tokens else {}
    diag = host23.diagnostics(error="host_error" if status == "error" else None)
    return text, usage, status, diag


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.out = self.root / "study"
        self.log = self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))
        self.cmd = ["run", "--host", "ollama", "--all", "--both", "--out", str(self.out)]
        self.catalog = self.enterContext(patch("r24.select", return_value=(["m"], {})))

    def csv(self, name):
        with (self.out / (name + ".csv")).open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_clean_matrix_and_balanced_order(self):
        self.assertEqual(len(NEW), 24)
        self.assertEqual(set(OLD), {"async2", "review2", "money2", "db2", "repo2", "proof2"})
        self.assertEqual(len({question(t) for t in SUITES["all"]}), 30)
        self.assertEqual(r24.main(["prepare", "--suite", "all", "--both", "--repeats", "3",
                                   "--out", str(self.out)]), 0)
        plan, _, papers = verify(self.out)
        self.assertEqual(len(plan["trials"]), 540)
        self.assertEqual(len(self.csv("queue")), 540)
        for task in SUITES["all"]:
            chosen = [r for r in plan["trials"] if r["task"] == task]
            self.assertEqual(len({(r["mode"], r["position"], r["arm"]) for r in chosen}), 18)
            self.assertEqual({r["block"] for r in chosen if r["mode"] == "fixed"}, {1, 2})
            for r in chosen[:6]:
                paper = papers[r["id"]]
                self.assertNotRegex(paper.text, r"R2[1234]|hidden\.|[ABC] 组|\b" + task + r"\b")
                self.assertIn(question(task), paper.text)
                if r["arm"] == "A":
                    self.assertEqual(paper.guide_bytes, 0)
                elif r["mode"] == "fixed":
                    self.assertEqual(set(paper.pages), set(expected(task)))
            self.assertTrue(assess(task, unknown("ok", answer(task)))[0].complete)
        self.assertEqual(len(set(p.text for p in papers.values() if not p.entries)), 30)

    def test_balance_six_task_blocks_and_first_modes(self):
        for seed in range(12):
            config = dict(models=["m"], tasks=SUITES["all"], repeats=1, mode="both", seed=f"{seed:016x}")
            orders = {}
            for row in schedule(config):
                if row["block"] == 1:
                    key = (row["mode"], row["task"])
                    orders[key] = orders.get(key, "") + row["arm"]
            sequence = list(orders.values())
            for start in range(0, 30, 6):
                self.assertEqual(len(set(sequence[start:start + 6])), 6)
            counts = Counter((mode, order) for (mode, task), order in orders.items() if task in NEW)
            self.assertEqual(len(counts), 12)
            self.assertEqual(set(counts.values()), {2})

    def test_guide_totals_match_the_published_material_table(self):
        book = Book(dict(tasks=SUITES["all"], reader="local"))
        report = (HERE / "README.md").read_text(encoding="utf-8")
        for key, label in (("entries", "三入口合计"), ("retest", "固定原六题"), ("full", "固定新 24 题")):
            sizes = []
            for arm in "BC":
                if key == "entries":
                    total = len("\n\n".join(book.guides[arm, role] for role in SKILLS).encode())
                else:
                    total = sum(book.opening(dict(arm=arm, task=t, mode="fixed")).guide_bytes for t in SUITES[key])
                sizes.append(f"{total:,}")
            self.assertIn("| " + " | ".join([label, *sizes]) + " |", report)

    def test_local_route_uses_visible_work_only(self):
        self.assertEqual(local_pages("去掉两端空白。"), ())
        self.assertEqual(local_pages("只修拼写，暂不迁移数据库。"), ())
        self.assertEqual(set(local_pages("修复重复入账，同时确保余额不超限。")), {"state", "limits"})
        self.assertTrue(all(not local_pages(question(t)) for t in NEW if category(t) == "simple"))
        book = Book(dict(tasks=["new-repo1"], reader="tool"))
        paper = book.opening(dict(task="new-repo1", mode="demand", arm="C"))
        self.assertTrue(paper.tools)
        self.assertFalse(paper.pages)
        for text in book.available("C").values():
            self.assertNotIn(text, paper.text)
        self.assertIn("read_guides", paper.text)

    def test_two_modes_no_selector_call_and_offline_replay(self):
        opts = self.cmd + ["--tasks", "async2", "--retry"]
        with patch("host23.request", return_value=replied(answer("async2"))) as plain, \
             patch("ollama24.request", return_value=(*replied(answer("async2"), 25), ["state"])) as tool:
            self.assertEqual(r24.main(opts), 0)
        self.catalog.assert_called_once()
        self.assertEqual((plain.call_count, tool.call_count), (4, 2))
        fields = self.csv("summary")
        self.assertTrue(all(r["calls"] == "1" and r["complete"] == "1" for r in fields))
        self.assertEqual(sum(int(r["read_calls"]) for r in fields), 2)
        _, book, papers = verify(self.out)
        for r in fields:
            base = papers[r["id"]].guide_bytes
            if r["read_calls"] == "1":
                base += len(("[state]\n" + book.guides[r["arm"], "state"]).encode())
            self.assertEqual(int(r["first_guide_bytes"]), base)
        change, = [r for r in self.csv("comparison") if r["dimension"] == "all" and
                   r["left"] == "fixed-C" and r["right"] == "demand-C"]
        self.assertEqual((change["pairs"], change["change"]), ("1", "10"))
        root = load(self.out / "manifest.json")["root"]
        (self.out / "private.txt").write_text("exclude", encoding="utf-8")
        with patch("host23.request") as no_request, patch("ollama24.request") as no_tool:
            self.assertEqual(r24.main(["pack", str(self.out), "--expect-root", root]), 0)
            restored = self.root / "other"
            with ZipFile(self.out.with_suffix(".zip")) as z:
                self.assertNotIn("private.txt", z.namelist())
                z.extractall(restored)
            self.assertEqual(r24.score(restored, root), 0)
            for name in r24.RESULTS:
                self.assertEqual((self.out / name).read_bytes(), (restored / name).read_bytes())
            no_request.assert_not_called()
            no_tool.assert_not_called()
        with self.assertRaises(ValueError):
            r24.score(self.out, "wrong")
        path, = [p for p in (self.out / "receipts").iterdir() if load(p)["record"].get("reads")][:1]
        item = load(path)
        item["record"]["reads"][0]["key"] = "limits"
        item["sha256"] = digest(encode(item["record"]).encode())
        save(path, item)
        with self.assertRaisesRegex(ValueError, "guide digest"):
            r24.replay(self.out, *verify(self.out))
        with self.assertRaisesRegex(ValueError, "sealed"):
            r24.score(self.out)

    def test_codex_retries_and_controls_use_the_same_plain_command(self):
        from test_native24 import START, MESSAGE, END
        commands = []

        def respond(args, text, diag):
            commands.append(args)
            if "read_guides" in text:
                self.assertIn("mcp_servers.guides.required=true", args)
                index = next(i for i, arg in enumerate(args) if arg.startswith("mcp_servers.guides.args="))
                program = Path(decode(args[index].split("=", 1)[1])[-1])
                program.with_name("reads.jsonl").write_text("[]\n", encoding="utf-8")
            else:
                self.assertFalse(any(arg.startswith("mcp_servers.") for arg in args))
            raw = answer("proof2") if "上次答卷" in text else "{"
            event = dict(MESSAGE, item=dict(MESSAGE["item"], text=raw))
            return "\n".join(map(encode, [*START, event, END]))

        args = ["run", "--host", "codex", "--models", "m", "--both", "--tasks", "proof2",
                "--effort", "low", "--retry", "--out", str(self.out)]
        with patch("host23._codex_cli", side_effect=respond):
            self.assertEqual(r24.main(args), 0)
        self.assertEqual(len(commands), 12)
        plain = [args for args in commands if "mcp_servers.guides.required=true" not in args]
        self.assertEqual(len(plain), 10)
        self.assertTrue(all(args == plain[0] for args in plain))
        self.assertIn("features.shell_tool=false", plain[0])
        self.assertTrue(all(row["recovered"] == "1" and row["tokens"] == "42"
                            for row in self.csv("summary")))

    def test_retries_only_on_public_failure_and_deduplicate_recheck(self):
        def respond(cfg, model, prompt):
            if "上次答卷" in prompt:
                self.assertLessEqual(prompt.count("# Recover from a failed check"), 1)
                return replied(answer("proof2"))
            return replied("{")
        with patch("host23.request", side_effect=respond) as plain, \
             patch("ollama24.request", return_value=(*replied("{"), ["recheck"])) as tool:
            self.assertEqual(r24.main(self.cmd + ["--reader", "tool", "--retry", "--tasks", "proof2"]), 0)
        self.assertEqual((plain.call_count, tool.call_count), (10, 2))
        for r in self.csv("summary"):
            self.assertEqual((r["recovered"], r["retry"], r["tokens"]), ("1", "1", "40"))
            pages = decode(r["sent"])["retry"]["pages"]
            self.assertEqual(pages.count("recheck"), int(r["arm"] != "A"))

    def test_exclusions_zero_cost_and_failure_accounting(self):
        replies = [replied("", None, "error")] + [replied(answer("proof2"))] * 5
        with patch("host23.request", side_effect=replies):
            self.assertEqual(r24.main(self.cmd + ["--tasks", "proof2", "--reader", "local"]), 1)
        self.assertEqual(len(self.csv("summary")), 6)
        for row in self.csv("comparison"):
            self.assertEqual((row["pairs"], row["right_tokens"], row["change_rate"]), ("0", "", ""))

    def test_manual_invalid_held_out_and_missing_answer(self):
        r24.main(["prepare", "--both", "--tasks", "proof2", "--out", str(self.out)])
        with self.assertRaisesRegex(ValueError, "missing manual"):
            r24.score(self.out)
        for index, row in enumerate(self.csv("queue")):
            (self.out / row["answer"]).write_text("bad" if index == 0 else answer("proof2"), encoding="utf-8")
        self.assertEqual(r24.score(self.out), 1)
        self.assertEqual(sum(int(r["complete"]) for r in self.csv("summary")), 5)
        self.assertTrue(all(r["pairs"] == "1" and not r["change"] for r in self.csv("comparison")))
        with self.assertRaises(SystemExit):
            r24.main(self.cmd)

    def test_interrupted_resume_keeps_issued_and_refuses_catalog_change(self):
        with patch("host23.request", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            r24.main(self.cmd + ["--tasks", "review2", "--reader", "local"])
        args = ["resume", "--host", "ollama", "--out", str(self.out)]
        with patch("r24.select", return_value=(["new"], {})), self.assertRaises(ValueError):
            r24.main(args)
        with patch("host23.request", return_value=replied(answer("review2"))) as client:
            self.assertEqual(r24.main(args), 1)
            self.assertEqual(client.call_count, 5)
            with self.assertRaisesRegex(ValueError, "unsealed"):
                r24.main(args)
        self.assertEqual(sum(r["status"] == "missing" for r in self.csv("summary")), 1)

    def test_bad_config_and_changed_material(self):
        for extra in (["--on-demand"], ["--tasks", "money2", "money2"], ["--repeats", "0"]):
            with self.assertRaises((ValueError, SystemExit)):
                r24.main(self.cmd + extra)
        with self.assertRaises(SystemExit):
            r24.main(["prepare", "--out", str(ROOT / "disallowed")])
        r24.main(["prepare", "--out", str(self.out)])
        path = next((self.out / "papers").iterdir())
        path.write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "changed paper"):
            verify(self.out)
