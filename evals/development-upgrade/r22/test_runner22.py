"""No model calls. Exercise complete matrices, recovery, scoring and disclosure boundaries."""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import booklet
import judge
import r22
from booklet import SUITES, TASKS, decode, digest, encode, prepare, save, verify
from judge import grade, parts, score

REFERENCE = {task: answer for module in (judge.review22, judge.state22, judge.handoff22, judge.selection)
             for task, answer in module.REFERENCE.items()}


def answer(task, **changes):
    return encode(dict(answer={**REFERENCE[task], **changes}, ready=True))


class Matrix(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.out = Path(folder) / "run"
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))

    def rows(self, name):
        with (self.out / (name + ".csv")).open(encoding="utf-8", newline="") as file:
            return list(csv.DictReader(file))

    def test_catalog_and_same_work_across_arms(self):
        self.assertEqual(set(TASKS), {p.stem for p in (booklet.HERE / "cases").glob("*.md")})
        self.assertEqual(len(TASKS), 24)
        self.assertEqual(len(SUITES["routing"]), 12)
        self.assertEqual(set(judge.GRADERS), set(TASKS + SUITES["routing"]))
        keys = Counter()
        for task in judge.GRADERS:
            base, _ = booklet.material(task, "A")
            self.assertNotIn("SKILL.md", base)
            self.assertNotIn("name: development-", base)
            for arm in "ABC":
                paper, meta = booklet.material(task, arm)
                self.assertNotRegex(paper, r"R2[012]|hidden\.|[ABC] 组|\b" + task + r"\b")
                guide = "\n\n".join((booklet.ROOT / p).read_text(encoding="utf-8").strip() for p in meta["files"])
                self.assertEqual(paper, base.replace(booklet.INTRO, booklet.INTRO + ("\n\n" + guide if guide else "")))
                self.assertEqual(meta["guide_bytes"], len(guide.encode()))
                self.assertNotIn("recheck.md", [Path(p).name for p in meta["files"]])
            b = booklet.guides(task, "B")
            c = booklet.guides(task, "C")
            self.assertEqual([p.stem for p in b], [p.parent.name if p.name == "SKILL.md" else p.stem for p in c])
            self.assertTrue(all(path.parent == booklet.SNAPSHOT for path in b))
            self.assertEqual(len(c), 3 if task.startswith("route") else 4 if task.startswith("repo") else
                             2 if task.startswith(("proof", "review")) else 3)
            result = grade(task, answer(task))
            self.assertTrue(result.complete, task)
            self.assertTrue(all(type(v) is bool for v in result.checks.values()))
            if task in TASKS:
                keys.update(k.split(".")[0] for k in result.checks)
        self.assertEqual(keys, {"public": 72, "hidden": 149})

    def test_snapshot_matches_archived_files(self):
        meta = decode((booklet.SNAPSHOT.parent / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["commit"], booklet.BASE)
        for p in booklet.SNAPSHOT.glob("*.md"):
            self.assertEqual(digest(p.read_bytes()), meta["files"]["guides/" + p.name])

    def test_full_manual_score_and_rotation(self):
        plan = prepare(self.out, ["one", "two"], TASKS, 3)
        self.assertEqual(verify(self.out), plan)
        self.assertEqual(len(self.rows("queue")), 432)
        for row in plan["trials"]:
            (self.out / "answers" / (row["id"] + ".json")).write_text(answer(row["task"]), encoding="utf-8")
        for m in plan["config"]["models"]:
            for t in TASKS:
                rows = [r for r in plan["trials"] if r["model"] == m and r["task"] == t]
                self.assertEqual(len({(r["arm"], r["position"]) for r in rows}), 9)
        self.assertEqual(score(self.out), 0)
        self.assertTrue(all(r["complete"] == "72" and not r["tokens"] for r in self.rows("totals")))
        self.assertTrue(all(r["paired"] == "72" for r in self.rows("paired")))
        self.assertIn("144 个完整三元组", (self.out / "REPORT.md").read_text(encoding="utf-8"))
        a = next(r for r in self.rows("components") if r["arm"] == "A" and r["dimension"] == "all")
        self.assertEqual([a[k] for k in ("repair_n", "decision_n", "diagnosis_n", "detection_n")],
                         ["96", "18", "144", "30"])

    def test_diagnosis_and_repair_are_independent(self):
        wrong = deepcopy(REFERENCE["db1"]["before"])
        wrong[0] += 1
        result = grade("db1", answer("db1", before=wrong))
        self.assertFalse(result.complete)
        self.assertEqual((parts(result)["repair"], parts(result)["diagnosis"]), (1, 0))
        task = next(t for t in TASKS if t.startswith("review") and REFERENCE[t]["findings"])
        findings = deepcopy(REFERENCE[task]["findings"])
        next(iter(findings.values()))[1] += 1
        bad = grade(task, answer(task, findings=findings))
        self.assertEqual((parts(bad)["detection"], parts(bad)["evidence"]), (1, 0))
        self.assertIsNone(judge.followup(dict(arm="C", task=task), "x", "", bad, "unused")[0])

    def test_only_candidate_repairs_load_recheck_after_public_failure(self):
        raw = answer("db1", before=[])
        result = grade("db1", raw)
        recheck = judge.RECHECK.read_text(encoding="utf-8")
        for arm in "ABC":
            prompt, extra = judge.followup(dict(arm=arm, task="db1"), "x", raw, result, recheck)
            self.assertIn("public.diagnosis", prompt)
            self.assertNotIn("hidden.", prompt)
            self.assertEqual(bool(extra), arm == "C")
            self.assertEqual("# Recover from a failed check" in prompt, arm == "C")
        self.assertEqual(judge.followup(dict(arm="C", task="db1"), "x", "", grade("db1", answer("db1")), recheck),
                         (None, None))

    def test_blind_selection_does_not_reveal_answers_or_mix_studies(self):
        tasks = SUITES["routing"]
        for t in tasks:
            self.assertTrue(grade(t, answer(t)).complete)
            self.assertEqual(grade(t, answer(t, pages=["state", "state"])).status, "invalid")
        with self.assertRaises(ValueError):
            prepare(self.out, ["m"], ["route1", "money1"], 1)
        with self.assertRaises(ValueError):
            prepare(self.out, ["m"], tasks, 1, host="codex", retry=True)
        plan = prepare(self.out, ["m"], tasks, 1)
        for row in plan["trials"]:
            task = row["task"]
            data = answer(task, pages=["limits"]) if row["arm"] == "C" else answer(task)
            (self.out / "answers" / (row["id"] + ".json")).write_text(data, encoding="utf-8")
        self.assertEqual(score(self.out), 0)
        c = next(r for r in self.rows("components") if r["arm"] == "C" and r["dimension"] == "all")
        self.assertGreater(int(c["omitted_pages"]), 0)
        self.assertGreater(int(c["extra_pages"]), 0)
        self.assertEqual(c["selection_n"], "12")
        self.assertEqual(c["diagnosis_n"], "0")
        self.assertEqual(self.rows("totals")[2]["public_only"], "0")

    def test_invalid_envelopes_and_false_readiness(self):
        for raw in ("not json", "NaN", '{"answer": {}, "ready": true, "ready": false}', '{"answer": [], "ready": 1}'):
            self.assertEqual(grade("db1", raw).status, "invalid")
        plan = prepare(self.out, ["m"], ["proof1", "proof3"], 1)
        for row in plan["trials"]:
            task = row["task"]
            if row["arm"] == "A" and task == "proof3":
                continue
            text = answer(task, release=not REFERENCE[task]["release"]) if row["arm"] == "C" else answer(task)
            (self.out / "answers" / (row["id"] + ".json")).write_text(text, encoding="utf-8")
        self.assertEqual(score(self.out), 1)
        self.assertEqual(self.rows("paired")[0]["paired"], "1")
        total = self.rows("totals")[2]
        self.assertEqual([total[k] for k in ("false_ready", "false_release", "false_hold")], ["2", "1", "1"])

    def test_automatic_retry_cost_and_no_resend(self):
        def request(config, model, prompt):
            text = answer("db2") if "上次答卷" in prompt else "invalid"
            return text, dict(input_tokens=100, output_tokens=5), "ok"

        with patch("hosts.catalog", return_value=("1", {"m": None, "n": None})), patch("hosts.request", request):
            self.assertEqual(r22.main(["run", "--out", str(self.out), "--host", "codex", "--tasks", "db2",
                                       "--all", "--jobs", "2", "--retry"]), 0)
        for row in self.rows("summary"):
            self.assertEqual((row["tokens"], row["first_tokens"], row["recovered"]), ("210", "105", "1"))
            self.assertEqual(bool(row["retry_guide"]), row["arm"] == "C")
        with patch("hosts.catalog", return_value=("1", {"n": None, "m": None})), patch("hosts.request") as client:
            self.assertEqual(r22.main(["resume", "--host", "codex", "--out", str(self.out)]), 0)
            client.assert_not_called()
        receipt = next((self.out / "receipts").glob("*.retry.json"))
        save(receipt, dict(decode(receipt.read_text(encoding="utf-8")), prompt="wrong"))
        with self.assertRaisesRegex(ValueError, "receipt mismatch"):
            score(self.out)

    def test_interrupted_attempt_kept_and_errors_excluded(self):
        plan = prepare(self.out, ["m"], ["proof1"], 1, host="codex")
        with patch("hosts.request", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            r22.dispatch(self.out, plan, 1)
        with patch("hosts.request", side_effect=[ValueError("private"), (answer("proof1"), {}, "ok")]) as request:
            self.assertEqual(r22.dispatch(self.out, plan, 1), 1)
            self.assertEqual(request.call_count, 2)
        self.assertEqual([r["status"] for r in self.rows("summary")], ["missing", "error", "ok"])
        self.assertEqual(self.rows("paired")[0]["paired"], "0")

    def test_source_and_queue_changes_block_offline_results(self):
        plan = prepare(self.out, ["m"], ["review1"], 1)
        for key in ("materials", "trials", "sources"):
            save(self.out / "plan.json", {**plan, key: {}})
            with self.assertRaises(ValueError):
                score(self.out)
        save(self.out / "plan.json", plan)
        for file in (self.out / "queue.csv", next((self.out / "papers").iterdir())):
            original = file.read_bytes()
            file.write_bytes(original + b"x")
            with self.assertRaises(ValueError):
                score(self.out)
            file.write_bytes(original)

    def test_interruption_does_not_drain_the_next_model(self):
        plan = prepare(self.out, ["m", "n"], ["db1", "review1"], 1, host="codex", retry=True)
        with patch("hosts.request", side_effect=KeyboardInterrupt) as mock, self.assertRaises(KeyboardInterrupt):
            r22.dispatch(self.out, plan, 1)
        self.assertEqual(mock.call_count, 1)
        self.assertEqual(len(list((self.out / "issued").iterdir())), 1)

    def test_recheck_pinned_before_first_dispatch(self):
        plan = prepare(self.out, ["m"], ["db1"], 1, host="codex", retry=True)
        plan["sources"][judge.RECHECK.relative_to(booklet.ROOT).as_posix()] = "changed"
        with patch("hosts.request") as mock, self.assertRaisesRegex(ValueError, "retry guide changed"):
            r22.dispatch(self.out, plan, 1)
        mock.assert_not_called()
