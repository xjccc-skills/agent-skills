"""Offline acceptance through the same plans, papers, receipts and reports as the CLI."""
from collections import Counter
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import materials28 as m
import r28
from grading28 import assess, feedback
from paper import decode, encode
from r24 import RESULTS
from records23 import load, unknown
from test_runner27 import config, from_csv, replied, answer as old_answer
from trials28 import trial


def answer(task):
    if task in m.NEW:
        return encode(dict(ready=True, answer=m.tasks28.REFERENCE[task]))
    return old_answer(task)


def matrix(study="main", tasks=None, **settings):
    defaults = dict(main=m.SUITES["all"], impact=m.IMPACT, probe=list(m.PROBES))
    return m.build({**config(study, tasks or defaults[study]), "guarded": False, "quick": False, **settings})


class Papers(TestCase):
    def test_retest_b_is_r27_c_including_optional_pages_and_retry(self):
        for reader in ("tool", "local"):
            plan, book, papers = matrix(tasks=m.RETEST, reader=reader)
            old = m.prior.Book(plan["config"])
            for key in m.PACKAGE:
                old.guides["C", key] = (m.BASE / m.FROZEN[key].name).read_text(encoding="utf-8").strip()
            for row in plan["trials"]:
                if row["arm"] == "C":
                    continue
                original = dict(row, arm="C" if row["arm"] == "B" else "A")
                paper = papers[row["id"]]
                self.assertEqual(paper, old.opening(original))
                self.assertEqual(book.offered(row), old.offered(original))
                read = list(book.offered(row))
                self.assertEqual(book.followup(row, paper, read, paper.text),
                                 old.followup(original, paper, read, paper.text))

    def test_anonymous_full_matrix_and_all_required_preloads(self):
        plan, book, papers = matrix()
        self.assertEqual((len(m.RETEST), len(m.NEW), len(m.SUITES["engineering"])), (114, 24, 24))
        self.assertEqual((len(set(book.text.values())), len(papers)), (138, 828))
        levels = Counter()
        for row in plan["trials"]:
            paper = papers[row["id"]]
            self.assertIsNone(row["reuse_of"])
            self.assertIn(m.question(row["task"]), paper.text)
            self.assertNotRegex(paper.text, r"R2[0-8]|hidden\.|\b(edge-|hard-|next-|plus-|new-|eng)\w*\d+\b")
            offered = book.offered(row)
            self.assertLessEqual(len(offered), 2)
            self.assertTrue(set(paper.pages).isdisjoint(offered))
            self.assertEqual(paper.tools, bool(offered))
            if row["arm"] == "A":
                self.assertFalse(paper.guide_bytes or paper.tools)
            elif row["mode"] == "fixed" or row["arm"] == "C":
                self.assertEqual(set(paper.pages), set(m.expected(row["task"])), row["task"])
            if row["arm"] == "C" and row["mode"] == "demand":
                level = book.choice(row).level
                levels[level] += 1
                self.assertEqual("development-team" in paper.entries, level == "L3")
                if level == "L0":
                    self.assertFalse(paper.guide_bytes or offered)
        self.assertEqual(set(levels), {"L0", "L1", "L2", "L3"})

    def test_impact_removes_owned_material_in_all_phases(self):
        plan, book, papers = matrix("impact")
        self.assertEqual((len(set(book.text.values())), len(papers)), (24, 192))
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

    def test_both_probe_menus_check_actual_read_and_stamp(self):
        for guarded in (True, False):
            plan, book, papers = matrix("probe", guarded=guarded)
            self.assertEqual(len(papers), 288)
            for row in plan["trials"]:
                task, paper = row["task"], papers[row["id"]]
                target = m.expected(task)
                menu = book.offered(row)
                self.assertTrue(set(target) <= set(menu))
                if guarded:
                    self.assertLessEqual(len(menu), 2)
                    self.assertEqual(bool(target), bool(menu))
                else:
                    self.assertEqual(len(menu), 7)
                raw = encode(dict(answer={k: book.stamps[k] for k in target}, ready=True))
                reply = unknown("ok", raw)
                self.assertEqual(trial(book, row, paper, lambda *_: (reply, list(target)))["complete"], 1)
                if target:
                    self.assertFalse(assess(task, reply, book, [])[0].complete)
                    self.assertFalse(assess(task, unknown("ok", '{"answer":{},"ready":true}'), book, target)[0].complete)
                    with self.assertRaises(ValueError):
                        trial(book, row, paper, lambda *_: (reply, [target[0], target[0]]))

    def test_open_probe_records_extra_pages_as_failure_without_aborting(self):
        plan, book, papers = matrix("probe", tasks=["read1", "read2"])
        row = plan["trials"][0]
        reads = ["limits", "state", "recovery"]
        raw = encode(dict(answer={k: book.stamps[k] for k in reads}, ready=True))
        data = trial(book, row, papers[row["id"]], lambda *_: (unknown("ok", raw), reads))
        self.assertEqual((data["complete"], data["selected"], data["read_calls"]), (0, 3, 1))

    def test_engineering_diagnostics_include_artifacts_and_policy_failures(self):
        for task, field, value, error in (("eng9", "publish.json", "True", "false_release"),
                                         ("eng21", "publish.json", "True", "false_release"),
                                         ("eng22", "publish.json", "False", "false_hold"),
                                         ("eng17", "columns.json", ["step", "value", "name", "id"], None)):
            plan, book, papers = matrix(tasks=[task])
            row = plan["trials"][0]
            obj = decode(answer(task))
            obj["answer"]["edits"][field] = value
            data = trial(book, row, papers[row["id"]], lambda *_: (unknown("ok", encode(obj)), []))
            self.assertEqual((data["status"], data["complete"], data["first_repair"], data["repair"]), ("ok", 0, 0, 0))
            if error:
                self.assertEqual((data[error], data[error + "_n"], data["decision"]), (1, 1, 0))

    def test_quick_uses_only_exact_same_model_round_task_and_arm(self):
        plan, book, papers = matrix(quick=True, repeats=2, models=["m1", "m2"])
        rows = {r["id"]: r for r in plan["trials"]}
        self.assertEqual(sum(not r["reuse_of"] for r in rows.values()), 690 * 4)
        for row in rows.values():
            if row["reuse_of"]:
                source = rows[row["reuse_of"]]
                self.assertEqual((source["mode"], row["mode"]), ("fixed", "demand"))
                for key in ("task", "arm", "repeat", "model"):
                    self.assertEqual(row[key], source[key])
                self.assertEqual(papers[row["id"]], papers[source["id"]])
                self.assertEqual(book.offered(row), book.offered(source))

    def test_public_constraint_diagnostics_never_reveal_hidden_results(self):
        for task in ("plus-money2", "edge-money1", "edge-async1", "eng13"):
            obj = decode(answer(task))
            edits = obj["answer"]["edits"]
            edits[next(k for k, v in edits.items() if type(v) is str)] = "+".join(["1"] * 41)
            reply = unknown("ok", encode(obj))
            grade, issue = assess(task, reply, None, [])
            self.assertEqual((grade.status, issue), ("invalid", "ast_limit"))
            self.assertIn("120", feedback(task, "q", reply, grade, issue))
        plan, book, papers = matrix(tasks=["edge-money1"])
        row = plan["trials"][0]
        obj = decode(answer(row["task"]))
        obj["answer"]["after"][0][1] += 1
        result = trial(book, row, papers[row["id"]], lambda *_: (unknown("ok", encode(obj)), []))
        self.assertEqual([result[k] for k in ("complete", "retry", "diagnosis", "repair")], [0, 0, 1, 1])


class Runner(TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "batch"
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(redirect_stderr(StringIO()))
        self.args = ["run", "--host", "ollama", "--all", "--out", str(self.out)]
        self.enterContext(patch("r28.select", return_value=(["m1"], {})))

    def test_full_dispatch_and_sealed_replay(self):
        titles = {m.question(t).splitlines()[0]: t for t in m.SUITES["all"]}
        self.assertEqual(len(titles), 138)

        def fake(cfg, model, prompt, pages=None):
            task, = [t for h, t in titles.items() if h in prompt]
            bad = task == "eng17" and "上次答卷" not in prompt
            raw, usage, status, diag = replied("{" if bad else answer(task))
            usage.update(cached_input_tokens=4, reasoning_output_tokens=2)
            response = raw, usage, status, diag
            if pages is None:
                return response
            return (*response, [k for k in m.expected(task) if k in pages], [])

        with patch("host23.request", side_effect=fake) as plain, patch("receipts26.request", side_effect=fake) as tool:
            self.assertEqual(r28.main(self.args + ["--suite", "all", "--both", "--reader", "tool",
                                                   "--strict", "--retry"]), 0)
        self.assertEqual(plain.call_count + tool.call_count, 834)
        rows = from_csv(self.out, "summary")
        self.assertEqual(len(rows), 828)
        self.assertTrue(all(r["complete"] == "1" for r in rows))
        self.assertEqual(sum(int(r["retry"]) for r in rows), 6)
        totals = [r for r in from_csv(self.out, "totals") if r["dimension"] == "all" and r["suite"] == "overall"]
        for key, n in (("tokens", 20), ("cached_input_tokens", 4), ("uncached_input_tokens", 11)):
            self.assertEqual(sum(int(r[key]) for r in totals), n * 834)
        for r in from_csv(self.out, "comparison"):
            if r["dimension"] == "all" and r["suite"] == "overall":
                self.assertEqual(int(r["pairs"]), 138)
                self.assertEqual(r["change"], "0")
                if r["left"] == "fixed-A" and r["right"] == "demand-A":
                    self.assertEqual(r["identical_pairs"], r["pairs"])
        root = load(self.out / "manifest.json")["root"]
        self.assertEqual(r28.main(["pack", str(self.out), "--expect-root", root]), 0)
        restored = self.out.parent / "restored"
        with ZipFile(self.out.with_suffix(".zip")) as archive:
            archive.extractall(restored)
        self.assertEqual(r28.main(["score", str(restored), "--expect-root", root]), 0)
        for name in RESULTS:
            self.assertEqual((self.out / name).read_bytes(), (restored / name).read_bytes())
        next((restored / "papers").glob("*.md")).write_text("changed", encoding="utf-8")
        with self.assertRaises(ValueError):
            r28.main(["score", str(restored)])

    def test_focus_quick_costs_and_shared_papers(self):
        # Select the fixed papers by content, independent of skill section titles.
        book = m.Book(config(tasks=m.SUITES["focus"]))
        fixed = {book.opening(dict(task="eng5", mode="fixed", arm=arm)).text
                 for arm in "BC"}

        def fake(cfg, model, prompt):
            if "上次答卷" in prompt:
                return replied(answer("eng5"))
            if prompt in fixed:
                return replied("{")
            task, = (t for t in m.SUITES["focus"] if m.question(t) in prompt)
            return replied(answer(task))

        with patch("host23.request", side_effect=fake) as host:
            self.assertEqual(r28.main(self.args + ["--suite", "focus", "--both", "--quick", "--retry"]), 0)
            self.assertEqual(host.call_count, 32)
        rows = from_csv(self.out, "summary")
        self.assertEqual(len(rows), 30)
        self.assertFalse(any(r["arm"] == "A" and r["mode"] == "demand" for r in rows))
        pairs = {r["left"]: r for r in from_csv(self.out, "comparison")
                 if r["dimension"] == "all" and r["suite"] == "overall" and r["right"] == "demand-C"}
        self.assertEqual(pairs["fixed-A"]["pairs"], "6")
        self.assertEqual(pairs["demand-A"]["pairs"], "0")
        self.assertEqual([pairs["fixed-C"][k] for k in ("first_token_change", "retry_token_change", "change")],
                         ["0", "-20", "-20"])
        totals = {r["mode"] + r["arm"]: r for r in from_csv(self.out, "totals")
                  if r["suite"] == "overall" and r["dimension"] == "all"}
        self.assertEqual(totals["fixedC"]["retry_tokens"], "20")
        self.assertEqual(totals["demandC"]["retry_tokens"], "0")
        self.assertEqual(totals["demandA"]["retry_tokens"], "")

    def test_interruption_does_not_redispatch_ambiguous_receipt(self):
        with patch("host23.request") as host:
            self.assertEqual(r28.main(["budget", "--host", "ollama", "--all", "--quick", "--both"]), 0)
            host.assert_not_called()
        with patch("host23.request", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            r28.main(self.args + ["--both", "--quick", "--tasks", "eng13", "--repeats", "2"])
        self.assertEqual(r28.main(["progress", str(self.out)]), 0)
        self.assertIn("unissued 9 first unknown 1 retry unknown 0", self.log.getvalue())
        with patch("host23.request", return_value=replied(answer("eng13"))) as request:
            self.assertEqual(r28.main(["resume", "--host", "ollama", "--out", str(self.out)]), 1)
            self.assertEqual(request.call_count, 9)
        rows = from_csv(self.out, "summary")
        self.assertEqual(len(rows), 10)
        self.assertEqual(sum(r["status"] == "missing" for r in rows), 1)
        self.assertEqual(sum(int(r["first_unknown"]) for r in rows), 1)
        self.assertFalse(any(int(r["unissued"]) for r in rows))
        group, = [r for r in from_csv(self.out, "totals")
                  if r["dimension"] == "all" and r["suite"] == "overall" and r["first_unknown"] == "1"]
        self.assertEqual((group["attempts"], group["measured_tokens"]), ("1", "20"))
        for key in ("first_tokens", "first_input_tokens", "first_output_tokens", "tokens", "input_tokens", "output_tokens"):
            self.assertEqual(group[key], "", key)

    def test_interrupted_retry_is_unknown_and_never_reissued(self):
        with patch("host23.request", side_effect=[replied("{"), KeyboardInterrupt]), self.assertRaises(KeyboardInterrupt):
            r28.main(self.args + ["--retry", "--tasks", "eng13", "--repeats", "2"])
        self.assertEqual(r28.main(["progress", str(self.out)]), 0)
        self.assertIn("unissued 5 first unknown 0 retry unknown 1", self.log.getvalue())
        with patch("host23.request", side_effect=[replied("{"), replied(answer("eng13"))] * 5) as host:
            self.assertEqual(r28.main(["resume", "--host", "ollama", "--out", str(self.out)]), 1)
            self.assertEqual(host.call_count, 10)
        row, = [r for r in from_csv(self.out, "summary") if r["status"] == "missing"]
        self.assertEqual((row["first_unknown"], row["retry_unknown"], row["unissued"]), ("0", "1", "0"))
        group, = [r for r in from_csv(self.out, "totals")
                  if r["dimension"] == "all" and r["suite"] == "overall" and r["arm"] == row["arm"]]
        self.assertEqual((group["attempts"], group["retry_unknown"], group["first_tokens"], group["measured_tokens"]),
                         ("3", "1", "40", "60"))
        for key in ("retry_tokens", "retry_input_tokens", "retry_output_tokens", "tokens", "input_tokens", "output_tokens"):
            self.assertEqual(group[key], "", key)

    def test_unmetered_retry_is_not_zero(self):
        raw, _, status, diag = replied(answer("eng13"))
        responses = [replied("{"), (raw, {}, status, diag)] * 3
        with patch("host23.request", side_effect=responses):
            self.assertEqual(r28.main(self.args + ["--retry", "--tasks", "eng13"]), 0)
        for group in from_csv(self.out, "totals"):
            self.assertEqual((group["retry_sent"], group["retry_unknown"], group["retry_tokens"]), ("1", "0", ""))

    def test_manual_impact_unknown_usage_never_becomes_free(self):
        self.assertEqual(r28.main(["prepare", "--study", "impact", "--both", "--out", str(self.out)]), 0)
        plan = load(self.out / "plan.json")
        for row in plan["trials"]:
            (self.out / "answers" / (row["id"] + ".json")).write_text(answer(row["task"]), encoding="utf-8")
        self.assertEqual(r28.main(["score", str(self.out)]), 0)
        rows = from_csv(self.out, "summary")
        self.assertEqual(len(rows), 192)
        self.assertTrue(all(r["complete"] == "1" and not r["level"] and not r["tokens"] for r in rows))
        pairs = [r for r in from_csv(self.out, "comparison") if r["removed_skill"]]
        self.assertEqual({r["removed_skill"] for r in pairs}, set(m.SKILLS))
        self.assertTrue(all(not r["change"] and not r["first_token_change"] for r in pairs))
        with self.assertRaises(ValueError):
            r28.main(["score", str(self.out), "--expect-root", "0"*64])

    def test_control_distinguishes_skipped_from_unavailable(self):
        blank = replied('{"ready":true,"answer":{}}')
        with patch("host23.request", return_value=blank), patch("receipts26.request", return_value=(*blank, [], [])):
            self.assertEqual(r28.main(self.args + ["--study", "probe", "--guarded"]), 1)
        rows = from_csv(self.out, "summary")
        self.assertEqual(Counter(r["read_state"] for r in rows), {"skipped": 168, "not_offered": 120})
        self.assertEqual(sum(int(r["first"]) for r in rows), 120)
