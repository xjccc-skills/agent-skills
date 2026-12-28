"""Check the same paths used for both local dispatch and private replay."""
from collections import Counter
from contextlib import redirect_stdout, redirect_stderr
import io
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import materials27 as m
import r27
from grading27 import SCRIPT, assess, constraints, feedback
from paper import decode, encode
from records23 import load, unknown
from report27 import metrics, variability
from routing27 import select
from r24 import RESULTS
from test_runner26 import answer as historical, config, from_csv, replied
from trials27 import trial


def answer(task):
    if task in m.NEW:
        return encode(dict(ready=True, answer=m.challenges27.REFERENCE[task[5:]]))
    if task in m.ENGINEERING:
        return encode(dict(ready=True, answer=m.engineering27.REFERENCE[task]))
    return historical(task)


def matrix(study="main", tasks=None, **settings):
    if tasks is None:
        tasks = {"main": m.SUITES["all"], "impact": m.IMPACT, "probe": list(m.PROBES)}[study]
    return m.build({**config(study, tasks), "guarded": False, "quick": False, **settings})


class Materials(TestCase):
    def test_retest_identical_and_candidate_blind(self):
        plan, book, papers = matrix()
        self.assertEqual(len(set(book.text.values())), 114)
        self.assertEqual(len(papers), 684)
        self.assertEqual((len(m.RETEST), len(m.NEW), len(m.ENGINEERING)), (78, 24, 12))
        frozen = m.prior.Book(config(tasks=m.RETEST))
        for key in m.PACKAGE:
            frozen.guides["C", key] = (m.BASE / m.FROZEN[key].name).read_text(encoding="utf-8").strip()
        levels = Counter()
        for row in plan["trials"]:
            paper = papers[row["id"]]
            arm, task = row["arm"], row["task"]
            self.assertIsNone(row["reuse_of"])
            self.assertIn(m.question(task), paper.text)
            self.assertNotRegex(paper.text, r"R2[0-7]|hidden\.|\b(hard-|next-|plus-|new-)\w+\d+\b")
            if task in m.RETEST and arm in "AB":
                old = dict(row, arm="C" if arm == "B" else "A")
                self.assertEqual(paper, frozen.opening(old))
            offered = book.offered(row)
            self.assertLessEqual(len(offered), 2)
            self.assertTrue(set(paper.pages).isdisjoint(offered))
            if arm == "A":
                self.assertFalse(paper.guide_bytes or paper.tools)
            if arm == "C" and row["mode"] == "demand":
                level = select(book.text[task]).level
                levels[level] += 1
                self.assertEqual(set(paper.pages), set(m.expected(task)))
                self.assertEqual("development-team" in paper.entries, level == "L3")
                if level == "L0":
                    self.assertFalse(paper.guide_bytes or offered)
            if arm != "A" and row["mode"] == "fixed":
                self.assertEqual(set(paper.pages), set(m.expected(task)))
        self.assertEqual(set(levels), {"L0", "L1", "L2", "L3"})

    def test_visible_risks_override_background_and_low_cost_requests(self):
        self.assertEqual(select("只纠正日志中的错字，同时迁移旧数据。").pages, ("recovery",))
        self.assertEqual(select("只翻译文档，并修复异步队列并发重试。").pages, ("state",))
        self.assertEqual(select("只改标题\n```\n回滚重试").pages, ())
        self.assertEqual(select("请组建团队并行开发共享状态校验。").level, "L3")
        self.assertEqual(set(select("修改权限并迁移旧数据").pages), {"state", "recovery"})
        self.assertEqual(select("修改本地一行配置").level, "L1")
        self.assertEqual(select("审查此次改动").entries, ("clean-code",))

    def test_impact_keeps_every_other_entry_and_removes_owned_pages(self):
        plan, book, papers = matrix("impact")
        self.assertEqual(len(papers), 144)
        for row in plan["trials"]:
            paper = papers[row["id"]]
            arm = row["arm"]
            self.assertEqual(set(paper.entries), set(m.SKILLS) - {m.REMOVED.get(arm)})
            denied = {k for k, owner in m.OWNER.items() if owner == m.REMOVED.get(arm)}
            self.assertTrue(denied.isdisjoint(book.offered(row)))
            follow = book.followup(row, paper, list(book.offered(row)), paper.text)
            self.assertTrue(denied.isdisjoint(follow.pages))
            self.assertEqual("recheck" in follow.pages, arm != "D")
            self.assertFalse(follow.tools)

    def test_probe_control_and_guarded_exposure(self):
        self.assertEqual(Counter(len(v) for _, v in m.PROBES.values()), {0: 36, 1: 21, 2: 15})
        for guarded in (True, False):
            plan, book, papers = matrix("probe", guarded=guarded)
            self.assertEqual(len(papers), 144)
            for row in plan["trials"]:
                task, paper = row["task"], papers[row["id"]]
                target = m.expected(task)
                self.assertEqual(set(select(book.text[task]).pages), set(target))
                offer = book.offered(row)
                self.assertTrue(set(target) <= set(offer))
                if guarded:
                    self.assertLessEqual(len(offer), 2)
                    self.assertEqual(bool(offer), bool(target))
                else:
                    self.assertEqual(set(offer), set(m.MENU))
                self.assertFalse(any(code in paper.text for code in book.stamps.values()))
                raw = encode(dict(ready=True, answer={k: book.stamps[k] for k in target}))
                out = trial(book, row, paper, lambda *_: (unknown("ok", raw), list(target)))
                self.assertEqual((out["suite"], out["complete"]), ("probe", 1))
                if target:
                    self.assertFalse(assess(task, unknown("ok", raw), book, [])[0].complete)
                if not offer:
                    with self.assertRaises(ValueError):
                        trial(book, row, paper, lambda *_: (unknown("ok", raw), ["state"]))

    def test_quick_reuses_only_identical_pairs(self):
        for reader, count in (("local", 458), ("tool", 488)):
            plan, book, papers = matrix(quick=True, repeats=2, models=["m1", "m2"], reader=reader)
            index = {r["id"]: r for r in plan["trials"]}
            self.assertEqual(sum(not r["reuse_of"] for r in index.values()), count * 4)
            for row in index.values():
                if row["reuse_of"]:
                    source = index[row["reuse_of"]]
                    self.assertEqual((source["mode"], row["mode"]), ("fixed", "demand"))
                    for k in ("task", "arm", "repeat", "model"):
                        self.assertEqual(row[k], source[k])
                    self.assertEqual(papers[row["id"]], papers[source["id"]])
                    self.assertEqual(book.offered(row), book.offered(source))


class Compliance(TestCase):
    def test_static_check_and_disclosed_excess(self):
        expression = "+".join(["1"] * 41)
        proc = subprocess.run([sys.executable, "-B", str(SCRIPT), "--characters", "500", "--nodes", "120"],
                              input=expression, text=True, capture_output=True)
        self.assertEqual(proc.returncode, 1)
        actual = decode(proc.stdout)
        self.assertEqual(actual["issue"], "ast_limit")
        for task in ("hard-money1", "plus-money2", "eng1"):
            obj = decode(answer(task))
            edits = obj["answer"]["edits"]
            edits[next(k for k, v in edits.items() if type(v) is str)] = expression
            reply = unknown("ok", encode(obj))
            grade, issue = assess(task, reply, None, [])
            self.assertEqual((grade.status, issue), ("invalid", "ast_limit"))
            self.assertIn(str(actual["nodes"]), feedback(task, "题面", reply, grade, issue))
        self.assertEqual(constraints("new-money1", {"edits": {"q": "1"*501}})["issue"], "length_limit")
        self.assertEqual(assess("money2", unknown("invalid"), None, [])[0].status, "invalid")

    def test_hidden_failure_does_not_trigger_retry_or_mask_repair(self):
        plan, book, papers = matrix(tasks=["hard-money1"])
        row = plan["trials"][0]
        obj = decode(answer(row["task"]))
        obj["answer"]["after"][0][1] += 1
        result = trial(book, row, papers[row["id"]], lambda *_: (unknown("ok", encode(obj)), []))
        self.assertEqual([result[k] for k in ("complete", "retry", "diagnosis", "repair", "compliant")],
                         [0, 0, 1, 1, 1])
        self.assertEqual(list(variability([result, dict(result, first=1)]))[0][-1], 1)
        self.assertIsNone(metrics([result], True)["uncached_input_tokens"])


class Dispatch(TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "batch"
        self.log = self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))
        self.args = ["run", "--host", "ollama", "--all", "--out", str(self.out)]
        self.enterContext(patch("r27.select", return_value=(["m1"], {})))

    def test_full_matrix_receipts_costs_and_packing(self):
        titles = {m.question(t).splitlines()[0]: t for t in m.SUITES["all"]}
        self.assertEqual(len(titles), 114)

        def fake(cfg, model, prompt, pages=None):
            task, = [t for h, t in titles.items() if h in prompt]
            bad = task == "eng5" and "上次答卷" not in prompt
            text, usage, status, diag = replied("{" if bad else answer(task))
            usage.update(cached_input_tokens=4, reasoning_output_tokens=2)
            response = text, usage, status, diag
            if pages is None:
                return response
            return (*response, [k for k in m.expected(task) if k in pages], [])

        with patch("host23.request", side_effect=fake) as plain, patch("receipts26.request", side_effect=fake) as tool:
            self.assertEqual(r27.main(self.args + ["--suite", "all", "--both", "--reader", "tool",
                                                   "--strict", "--retry"]), 0)
        self.assertEqual(plain.call_count + tool.call_count, 690)
        rows = from_csv(self.out, "summary")
        self.assertEqual(len(rows), 684)
        self.assertTrue(all(r["complete"] == "1" for r in rows))
        self.assertEqual(sum(int(r["retry"]) for r in rows), 6)
        totals = [r for r in from_csv(self.out, "totals") if r["dimension"] == "all"]
        for key, n in (("tokens", 20), ("cached_input_tokens", 4), ("uncached_input_tokens", 11)):
            self.assertEqual(sum(int(r[key]) for r in totals), n * 690)
        for r in from_csv(self.out, "comparison"):
            if r["dimension"] == "all":
                self.assertEqual(int(r["pairs"]), len(m.SUITES[r["suite"]]))
                if r["left"] == "fixed-A" and r["right"] == "demand-A":
                    self.assertEqual(r["identical_pairs"], r["pairs"])
                    self.assertEqual(r["identical_token_change"], "0")
                    self.assertEqual(r["different_token_change"], "")
        root = load(self.out / "manifest.json")["root"]
        self.assertEqual(r27.main(["pack", str(self.out), "--expect-root", root]), 0)
        restored = self.out.parent / "restored"
        with ZipFile(self.out.with_suffix(".zip")) as archive:
            archive.extractall(restored)
        self.assertEqual(r27.main(["score", str(restored), "--expect-root", root]), 0)
        for name in RESULTS:
            self.assertEqual((self.out / name).read_bytes(), (restored / name).read_bytes())
        next((restored / "papers").glob("*.md")).write_text("changed", encoding="utf-8")
        with self.assertRaises(ValueError):
            r27.main(["score", str(restored)])

    def test_interruption_never_redispatches_uncertain_paper(self):
        with patch("host23.request") as host:
            self.assertEqual(r27.main(["budget", "--host", "ollama", "--all", "--quick", "--both"]), 0)
            host.assert_not_called()
        args = self.args + ["--both", "--quick", "--tasks", "eng1"]
        with patch("host23.request", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            r27.main(args)
        self.assertEqual(r27.main(["progress", str(self.out)]), 0)
        with patch("host23.request", return_value=replied(answer("eng1"))) as request:
            self.assertEqual(r27.main(["resume", "--host", "ollama", "--out", str(self.out)]), 1)
            self.assertEqual(request.call_count, 3)
        rows = from_csv(self.out, "summary")
        self.assertEqual(len(rows), 4)
        self.assertEqual(sum(r["status"] == "missing" for r in rows), 1)

    def test_manual_impact_and_private_score(self):
        self.assertEqual(r27.main(["prepare", "--study", "impact", "--both", "--out", str(self.out)]), 0)
        plan = load(self.out / "plan.json")
        for row in plan["trials"]:
            (self.out / "answers" / (row["id"] + ".json")).write_text(answer(row["task"]), encoding="utf-8")
        self.assertEqual(r27.main(["score", str(self.out)]), 0)
        rows = from_csv(self.out, "summary")
        self.assertEqual(len(rows), 144)
        self.assertTrue(all(r["complete"] == "1" and not r["level"] and not r["tokens"] for r in rows))
        with self.assertRaises(ValueError):
            r27.main(["score", str(self.out), "--expect-root", "0"*64])

    def test_guarded_control_reports_skipped_reads(self):
        blank = replied('{"ready":true,"answer":{}}')
        with patch("host23.request", return_value=blank), patch("receipts26.request", return_value=(*blank, [], [])):
            self.assertEqual(r27.main(self.args + ["--study", "probe", "--guarded"]), 1)
        rows = from_csv(self.out, "summary")
        self.assertEqual(Counter(r["read_state"] for r in rows), {"skipped": 72, "not_offered": 72})
        self.assertEqual(sum(int(r["first"]) for r in rows), 72)
