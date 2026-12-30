"""Offline controls for tool attribution, grade continuity and the new diagnostics."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import bootstrap30
import diagnostics30
import grading23
import grading28
import guide_server24 as guides
import materials30
from hosts import counts
from materials28 import SUITES
from paper import decode, digest, encode
from records23 import load, unknown
from report26 import matched
import scoring30
from test_native24 import START, OPEN, CLOSE, END, MESSAGE
from test_runner28 import answer, matrix
from transport28 import PROVIDER


def local(keys=None, *, output=5, status="ok", count=1, text=""):
    calls = [dict(function=dict(name="read_guides", arguments={"pages": keys}))] * count
    message = dict(role="assistant", content=text, tool_calls=calls if keys is not None else [])
    return message, counts(dict(input_tokens=12, output_tokens=output)), status


class ToolTrials(TestCase):
    def setUp(self):
        self.enterContext(patch("adapter30.verify"))
        self.plan, self.book, self.papers = matrix("probe", ["read2"])
        self.row = next(r for r in self.plan["trials"] if r["arm"] == "N")
        self.control = next(r for r in self.plan["trials"] if r["arm"] == "P")
        self.good = encode(dict(ready=True, answer={"limits": self.book.stamps["limits"]}))

    def folder(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        for name in ("issued", "receipts", "answers"):
            (folder / name).mkdir()
        return folder

    def send(self, folder, row):
        (folder / "issued" / row["id"]).touch()

        def ask(item, phase, paper):
            result = scoring30.record(folder, self.plan, self.book, item, phase, paper)
            self.pause = scoring30.host_failed(result[0])
            return result

        data = scoring30.trial(self.book, row, self.papers[row["id"]], ask)
        replay = scoring30.replay(folder, self.plan, self.book, self.papers)
        saved = next(r for r in replay if r["id"] == row["id"])
        self.assertEqual({k: saved[k] for k in data}, data)
        return saved

    def attempt(self, *steps):
        with patch("host23.ollama_chat", side_effect=steps) as calls:
            data = self.send(self.folder(), self.row)
            self.assertEqual(calls.call_count, len(steps))
            return data

    def test_unexpected_edit_key_in_page_answers_is_a_replayable_failure(self):
        self.plan, self.book, self.papers = matrix("probe", ["read1", "read2"])
        for task in ("read1", "read2"):
            self.row = next(r for r in self.plan["trials"] if r["arm"] == "N" and r["task"] == task)
            result = self.attempt(local(text=encode(dict(ready=True, answer={"edits": {}}))))
            self.assertEqual((result["status"], result["complete"]), ("ok", 0))
            for phase in ("first_", ""):
                for metric in ("scope_missing", "scope_extra", "scope_redundant"):
                    self.assertIsNone(result[phase + metric])

    def test_model_protocol_failures_stay_in_pair_and_keep_usage(self):
        for message, reason in ((local([]), "empty_selection"), (local(["x"]), "outside_menu"),
                                (local(["state", "state"]), "duplicate_page"),
                                (local(["state"], count=2), "multiple_calls")):
            folder = self.folder()
            with patch("host23.ollama_chat", side_effect=[message, local(["limits"]), local(text=self.good)]):
                row = self.send(folder, self.row)
                self.assertFalse(self.pause)
                self.assertEqual((row["tool_event"], row["protocol_error"]), (reason, 1))
                self.assertEqual((row["status"], row["legacy_status"], row["tokens"]), ("invalid", "error", 17))
                control = self.send(folder, self.control)
                self.assertEqual(control["complete"], 1)
            rows = [row, control]
            self.assertEqual(len(list(matched(rows, ["demand"], "PN"))), 2)
            old = [dict(item, status=item["legacy_status"]) for item in rows]
            self.assertFalse(list(matched(old, ["demand"], "PN")))

    def test_partial_meter_on_protocol_error_has_no_invented_total(self):
        data = self.attempt(local([], output=None))
        self.assertEqual((data["status"], data["tokens"], data["partial_tokens"]), ("invalid", None, 12))
        data = self.attempt(local(["limits"]), local(["limits"], output=None))
        self.assertEqual((data["tool_event"], data["tokens"], data["partial_tokens"]),
                         ("continuation_call", None, 29))

    def test_legal_wrong_read_is_an_observed_failure(self):
        data = self.attempt(local(["state"]), local(text=self.good))
        self.assertEqual((data["status"], data["complete"], data["read_state"]), ("ok", 0, "read"))
        self.assertEqual((data["tool_requests"], data["pages_delivered"], data["tokens"]), (1, 1, 34))
        self.assertFalse(data["protocol_error"] or self.pause)

    def test_budget_and_partial_delivery_are_not_voluntary_skips(self):
        data = self.attempt(local(["limits"], output=2048))
        self.assertEqual((data["read_state"], data["arguments_valid"], data["pages_delivered"]),
                         ("budget_exhausted", 1, 0))
        self.assertEqual(self.attempt(local(status="truncated"))["read_state"], "truncated")
        self.assertEqual(self.attempt(local(text=self.good))["read_state"], "skipped")
        data = self.attempt(local(["limits"]), local(status="truncated"))
        self.assertEqual((data["read_state"], data["continuation_completed"]), ("continuation_truncated", 0))
        data = self.attempt(local(["limits"]), TimeoutError())
        self.assertTrue(self.pause)
        self.assertEqual((data["tool_event"], data["tokens"], data["partial_tokens"]),
                         ("continuation_failed", None, 17))
        self.assertIsNone(data["pages_delivered"])
        self.assertEqual(self.attempt(OSError())["failure_origin"], "host")
        self.assertTrue(self.pause)

    def test_contradictory_trace_is_rejected_on_replay(self):
        folder = self.folder()
        with patch("host23.ollama_chat", return_value=local(["limits"], output=2048)):
            self.send(folder, self.row)
        path, = (folder / "receipts").iterdir()
        data = load(path)["record"]
        data["tool"]["event"] = "skipped"
        path.write_text(encode(dict(record=data, sha256=digest(encode(data).encode()))), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "tool evidence"):
            scoring30.replay(folder, self.plan, self.book, self.papers)

    def test_codex_verified_read_and_incomplete_turn(self):
        self.plan["config"].update(host="codex", environment=dict(provider=PROVIDER, version="stub"))

        def cli(args, prompt, diag, cfg, model):
            command = next(a for a in args if a.startswith("mcp_servers.guides.args="))
            root = Path(decode(command.split("=", 1)[1])[-1]).parent
            (root / "reads.jsonl").write_text('[]\n["limits"]\n', encoding="utf-8")
            arguments = dict(pages=["limits"])
            content = guides.content(["limits"], self.book.offered(self.row))
            opening = dict(OPEN, item=dict(OPEN["item"], arguments=arguments))
            closing = dict(CLOSE, item=dict(CLOSE["item"], arguments=arguments, result=dict(content=content)))
            message = dict(MESSAGE, item=dict(MESSAGE["item"], text=self.good))
            return "\n".join(map(encode, [*START, opening, closing, message, terminal]))

        with patch("adapter30.codex_cli", side_effect=cli):
            terminal = END
            data = self.send(self.folder(), self.row)
            self.assertEqual((data["complete"], data["tool_event"], data["tokens"]), (1, "read", 21))
            self.assertFalse(self.pause)
            terminal = dict(type="turn.failed")
            data = self.send(self.folder(), self.row)
            self.assertEqual((data["status"], data["protocol_error"]), ("error", 0))
            self.assertIsNone(data["pages_delivered"])
            self.assertTrue(self.pause)

    def test_codex_requires_independent_evidence_to_assign_model_failure(self):
        self.plan["config"].update(host="codex", environment=dict(provider=PROVIDER, version="stub"))

        def cli(args, prompt, diag, cfg, model):
            self.assertEqual((cfg["arm"], cfg["task"]), ("N", "read2"))
            command = next(a for a in args if a.startswith("mcp_servers.guides.args="))
            root = Path(decode(command.split("=", 1)[1])[-1]).parent
            self.assertEqual(list(load(root / "pages.json")), list(self.book.offered(self.row)))
            (root / "reads.jsonl").write_text(log, encoding="utf-8")
            opening = dict(OPEN, item=dict(OPEN["item"], arguments=dict(pages=[])))
            closing = dict(CLOSE, item=dict(CLOSE["item"], status="failed", result=None,
                                            error=dict(message="invalid"), arguments=dict(pages=[])))
            return "\n".join(map(encode, [*START, opening, closing, MESSAGE, END]))

        with patch("adapter30.codex_cli", side_effect=cli):
            log = "[]\nnull\n"
            data = self.send(self.folder(), self.row)
            self.assertEqual((data["status"], data["tool_event"], data["tokens"]), ("invalid", "empty_selection", 21))
            self.assertFalse(self.pause)
            log = "[]\n"
            self.assertEqual(self.send(self.folder(), self.row)["failure_origin"], "host")
            self.assertTrue(self.pause)


class GradeDiagnostics(TestCase):
    def test_unchanged_text_with_native_schema_has_distinct_input_hash(self):
        from test_runner28 import config
        cfg = dict(config(tasks=["next-simple1"]), host="codex", stage="format", reader="local",
                   mode="fixed", quick=False, guarded=False, retry=False)
        plan, book, papers = materials30.build(cfg)
        seen = {}
        for row in plan["trials"]:
            paper = papers[row["id"]]
            result = scoring30.trial(book, row, paper, lambda *_: (unknown("missing"), []))
            seen[row["arm"]] = paper.text, result["input_sha256"]
        self.assertEqual(seen["A"][0], seen["C"][0])
        self.assertNotEqual(seen["A"][1], seen["C"][1])

    def test_references_and_scope(self):
        plan, book, papers = matrix()
        count = 0
        for row in plan["trials"]:
            if row["arm"] != "C" or row["mode"] != "demand":
                continue
            result = scoring30.trial(book, row, papers[row["id"]],
                                     lambda item, *_: (unknown("ok", answer(item["task"])), []))
            self.assertTrue(result["complete"], row["task"])
            for key in ("scope_missing", "scope_extra", "scope_redundant"):
                self.assertIn(result[key], (None, 0), row["task"])
            count += 1
        self.assertEqual(count, 138)

    def stats(self, task, edits):
        obj = decode(answer(task))
        obj["answer"]["edits"] = edits
        reply = unknown("ok", encode(obj))
        grade, issue = grading28.assess(task, reply, None, [])
        data = dict(task=task, status=grade.status, issue=issue, complete=grade.complete)
        diagnostics30.annotate(data, "", reply)
        return data

    def test_missing_extra_redundant_and_unscored(self):
        for task, changes, expected in (
                ("next-repo2", {}, (2, 0, 0)),
                ("next-repo2", {"convert": "copy"}, (2, 1, 0)),
                ("next-repo2", {"extract": "compact", "render": "abs", "convert": "copy"}, (0, 1, 0)),
                ("edge-money2", {}, (2, 0, 0)),
                ("next-simple2", [[0, "01"]], (0, 1, 1)),
                ("next-simple2", [[-1, "01"]], (None, None, None))):
            data = self.stats(task, changes)
            self.assertEqual(tuple(data["scope_" + k] for k in ("missing", "extra", "redundant")), expected)

    def test_unlimited_witness_leaves_original_grade_unchanged(self):
        edits = decode(answer("plus-money2"))["answer"]["edits"]
        self.assertEqual(self.stats("plus-money2", edits)["unlimited_pass"], 1)
        mutant = dict(edits, decide=edits["decide"].replace("used+net+delta", str(2**63 - 1)))
        data = self.stats("plus-money2", mutant)
        self.assertTrue(data["complete"])
        self.assertEqual(data["unlimited_pass"], 0)

    def test_preflight_empty_answers_are_field_errors(self):
        for task in ("next-simple2", "next-repo2", "edge-money2"):
            reply = unknown("ok", encode(dict(ready=True, answer={})))
            grade, issue = grading28.assess(task, reply, None, [])
            data = dict(task=task, status=grade.status, issue=issue)
            diagnostics30.annotate(data, "", reply)
            self.assertEqual(data["issue"], "fields")

    def test_old_examples_are_local_diagnostics_only(self):
        for task in SUITES["original"]:
            reply = unknown("ok", encode(dict(ready=True, answer=grading23._case(task)[1])))
            grade, issue = grading28.assess(task, reply, None, [])
            self.assertEqual(issue, "template")
            message = grading28.feedback(task, "question", reply, grade, issue)
            clean = diagnostics30.public_feedback(message)
            self.assertNotIn("template", clean)
            self.assertIn("请重新提交完整 JSON", clean)
