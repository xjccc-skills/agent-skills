"""Offline acceptance of routing, scheduling, host isolation and matched accounting."""
import csv
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import protocol
import evaluate
import r21
from protocol import TASKS, decode, encode, prepare, save, verify
from evaluate import grade, score
from review_evidence import REFERENCE


def answer(task, **edits):
    return encode(dict(answer={**REFERENCE[task], **edits}, ready=True))


class Trials(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.out = Path(root) / "trial"
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))

    def rows(self, name):
        with (self.out / (name + ".csv")).open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def run_auto(self, task, host, *, models=("m1",), jobs=1):
        plan = prepare(self.out, list(models), [task], 1, host="codex", retry=True)
        with patch("hosts.request", side_effect=host) as mock:
            status = r21.dispatch(self.out, plan, jobs)
        return status, mock

    def test_papers_are_anonymous_and_identical_except_guidance(self):
        self.assertEqual(len(TASKS), 20)
        self.assertEqual(set(TASKS), evaluate.GRADERS.keys())
        self.assertEqual({f.stem for f in (protocol.HERE / "cases").glob("*.md")}, set(TASKS))
        for task in TASKS:
            blank, info = protocol.material(task, "A")
            self.assertEqual(info["files"], [])
            self.assertEqual(info["guide_bytes"], 0)
            self.assertNotIn("SKILL.md", blank)
            for arm in "ABC":
                text, meta = protocol.material(task, arm)
                self.assertNotRegex(text, r"R2[01]|hidden\.|[ABC] 组|\b" + task + r"\b")
                guide = "\n\n".join((protocol.ROOT / name).read_text(encoding="utf-8").strip() for name in meta["files"])
                self.assertEqual(text, blank.replace(protocol.INTRO, protocol.INTRO + ("\n\n" + guide if guide else "")))
                self.assertEqual(meta["guide_bytes"], len(guide.encode()))
            self.assertEqual(protocol.material(task, "B")[1]["guide_bytes"], 16372)
            self.assertLess(meta["guide_bytes"], 16372)
            self.assertEqual("name: development-team" in text, task == "repo1")
            self.assertEqual("name: clean-code" in text, not task.startswith("proof"))
            self.assertEqual("name: development-delivery" in text, not task.startswith("review"))
            for name in meta["files"]:
                file = protocol.ROOT / name
                if file.parent.name == "references":
                    entry = (file.parents[1] / "SKILL.md").read_text(encoding="utf-8")
                    self.assertIn(f"(references/{file.name})", entry)

    def test_balanced_order_and_two_models(self):
        plan = prepare(self.out, ["x", "y"], TASKS, 6)
        self.assertEqual(verify(self.out), plan)
        self.assertEqual(len(plan["trials"]), 720)
        self.assertEqual(len(self.rows("queue")), 720)
        for model in ("x", "y"):
            for task in TASKS:
                rows = [r for r in plan["trials"] if r["task"] == task and r["model"] == model]
                orders = ["".join(r["arm"] for r in rows if r["repeat"] == i) for i in range(1, 7)]
                self.assertCountEqual(orders, protocol.ORDERS)
                for pos in range(3):
                    self.assertCountEqual([a[pos] for a in orders[:3]], "ABC")

    def test_paper_queue_source_and_schedule_changes_fail(self):
        plan = prepare(self.out, ["m"], ["review1"], 1)
        for file in (self.out / "queue.csv", next((self.out / "papers").iterdir())):
            data = file.read_bytes()
            file.write_bytes(data + b"x")
            with self.assertRaises(ValueError):
                verify(self.out)
            file.write_bytes(data)
        for key in ("sources", "materials", "trials"):
            save(self.out / "plan.json", {**plan, key: {}})
            with self.assertRaises(ValueError):
                verify(self.out)

    def test_strict_envelope_and_no_hidden_feedback(self):
        for raw in ("{}", "NaN", '{"answer":{},"answer":{},"ready":true}', "x" * 32769,
                    '{"answer":[],"ready":true}', '{"answer":{},"ready":1}'):
            self.assertEqual(grade("review1", raw).status, "invalid")
        wrong = answer("review1", findings={})
        result = grade("review1", wrong)
        self.assertFalse(result.complete)
        self.assertIsNone(evaluate.correction("test", wrong, result))
        public = grade("review1", answer("review1", preview=0, findings={}))
        prompt = evaluate.correction("test", wrong, public)
        self.assertIn("public.preview", prompt)
        self.assertNotIn("hidden.", prompt)

    def test_manual_misses_false_alarms_and_release_errors(self):
        plan = prepare(self.out, ["m"], ["review1", "review4", "proof1", "proof3"], 1)
        edits = dict(review1=dict(findings={}), review4=dict(findings={"B": [1, 0, 1]}),
                     proof1=dict(release=True), proof3=dict(release=False))
        for row in plan["trials"]:
            task, arm = row["task"], row["arm"]
            if task == "proof3" and arm == "A":
                continue
            text = answer(task, **(edits[task] if arm == "C" else {}))
            (self.out / "answers" / (row["id"] + ".json")).write_text(text, encoding="utf-8")
        self.assertEqual(score(self.out), 1)
        c = self.rows("totals")[2]
        self.assertEqual([c[k] for k in ("false_ready", "review_misses", "false_positives",
                                         "false_release", "false_hold", "tokens")], ["4", "3", "1", "1", "1", ""])
        self.assertEqual(self.rows("paired")[0]["losses_vs_B"], "3")
        self.assertEqual(self.rows("breakdown")[2]["false_hold"], "0")
        self.assertEqual(self.rows("breakdown")[2]["seconds"], "")
        save(self.out / "answers/other.json", {})
        with self.assertRaises(ValueError):
            score(self.out)

    def test_retries_preserve_spend_and_reject_swapped_receipts(self):
        def host(cfg, model, text):
            raw = answer("proof1") if "上次答卷" in text else answer("proof1", count=0)
            return raw, dict(input_tokens=50, output_tokens=10), "ok"

        status, mock = self.run_auto("proof1", host, models=("client", "other"), jobs=2)
        self.assertEqual((status, mock.call_count), (0, 12))
        for row in self.rows("summary"):
            self.assertEqual([row[k] for k in ("first", "complete", "effective", "recovered",
                                               "first_tokens", "tokens")], ["0", "1", "1", "1", "60", "120"])
        self.assertEqual(self.rows("breakdown")[0]["tokens_per_success"], "120.0")
        receipt = next((self.out / "receipts").glob("*.retry.json"))
        info = decode(receipt.read_text(encoding="utf-8"))
        save(receipt, dict(info, prompt="wrong"))
        with self.assertRaisesRegex(ValueError, "receipt mismatch"):
            score(self.out)

    def test_gains_with_a_regression_are_not_effective(self):
        def host(cfg, model, text):
            raw = answer("proof1", release=True) if "上次答卷" in text else answer("proof1", count=0)
            return raw, {}, "ok"

        self.run_auto("proof1", host)
        for row in self.rows("totals"):
            self.assertEqual((row["regressed"], row["effective"], row["recovered"]), ("1", "0", "0"))

    def test_host_error_and_truncation_are_not_retried(self):
        responses = [ValueError("expected one completed turn"), ValueError("private log text"),
                     (answer("proof1"), {}, "truncated")]
        status, mock = self.run_auto("proof1", responses)
        self.assertEqual((status, mock.call_count), (1, 3))
        errors = [decode(p.read_text(encoding="utf-8"))["error"] for p in (self.out / "receipts").glob("*.json")]
        self.assertCountEqual(errors, ["turn_incomplete", "ValueError", None])
        self.assertEqual(self.rows("paired")[0]["excluded"], "1")
        self.assertEqual(self.rows("breakdown")[0]["planned"], "0")

    def test_resume_preserves_uncertain_work_and_requires_same_host(self):
        plan = prepare(self.out, ["m"], ["proof1"], 1, host="codex", environment={"version": "1"})
        with patch("hosts.request", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            r21.dispatch(self.out, plan, 1)
        cmd = ["resume", "--host", "codex", "--out", str(self.out)]
        with patch("hosts.cli", return_value="2"), self.assertRaisesRegex(ValueError, "host"):
            r21.main(cmd)
        with patch("hosts.cli", return_value="1"), patch("hosts.request", return_value=(answer("proof1"), {}, "ok")) as mock:
            self.assertEqual(r21.main(cmd), 1)
            self.assertEqual(r21.main(cmd), 1)
            self.assertEqual(mock.call_count, 2)
        self.assertEqual(self.rows("summary")[0]["status"], "missing")

    def test_default_pilot_and_explicit_choices(self):
        r21.main(["prepare", "--out", str(self.out)])
        self.assertEqual(len(self.rows("queue")), 18)
        with self.assertRaises(FileExistsError):
            prepare(self.out, ["new"], TASKS, 1)
        for models, tasks, repeats in ((["a", "a"], TASKS, 1), (["a"], ["review1"] * 2, 1), (["a"], TASKS, 0)):
            with self.assertRaises(ValueError):
                prepare(self.out, models, tasks, repeats)

    def test_invalid_correction_loses_previous_passes(self):
        def host(cfg, model, text):
            raw = "invalid" if "上次答卷" in text else answer("proof1", count=0)
            return raw, {}, "ok"

        status, _ = self.run_auto("proof1", host)
        self.assertEqual(status, 1)
        for row in self.rows("summary"):
            self.assertEqual((row["lost"], row["status"]), ("4", "invalid"))

    def test_interrupted_receipt_is_missing_not_reissued(self):
        plan = prepare(self.out, ["m"], ["proof3"], 1, host="codex")
        original = Path.replace

        def interrupt(path, dest):
            if path.parent.name == "receipts":
                raise KeyboardInterrupt
            return original(path, dest)

        with patch("hosts.request", return_value=(answer("proof3"), {}, "ok")) as mock:
            with patch.object(Path, "replace", interrupt), self.assertRaises(KeyboardInterrupt):
                r21.dispatch(self.out, plan, 1)
            self.assertEqual(len(list((self.out / "receipts").glob("*.json"))), 0)
            self.assertEqual(r21.dispatch(self.out, plan, 1), 1)
            self.assertEqual(mock.call_count, 3)
        self.assertEqual([r["status"] for r in self.rows("summary")], ["missing", "ok", "ok"])

    def test_non_executable_adapter_stops_before_dispatch(self):
        program = self.out.parent / "disabled"
        program.touch()
        with patch("os.access", return_value=False), self.assertRaises(SystemExit):
            r21.main(["run", "--host", "command", "--program", str(program), "--models", "m", "--out", str(self.out)])
        self.assertFalse(self.out.exists())
