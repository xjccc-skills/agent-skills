from contextlib import redirect_stdout
from io import StringIO
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import r34
from continuation32 import _write
import journal31
from paper import decode, encode
from records23 import dispatch_lock
from r34 import open_session
from smoke34 import Synthetic, VERSION
from test_transport31 import fallback, stream
import transport31

REV = "f" * 40


class Batch(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="单机 R34 ")
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.host = Synthetic()
        self.result = self.out / "R34-Analysis.zip"
        self.checkpoint = self.out / "private" / "continuation.json"

    def run_app(self, live=True, revision=REV):
        with redirect_stdout(StringIO()):
            return r34.execute(self.out, revision, live=live, host=self.host)

    def read(self, name="status.json"):
        with ZipFile(self.result) as z:
            data = z.read(name).decode()
        if name.endswith("csv"):
            return list(csv.DictReader(StringIO(data)))
        return decode(data) if name.endswith(".json") else data

    def test_full_order_metrics_no_reissue_or_private_export(self):
        self.assertEqual(self.run_app(), 0)
        self.assertEqual(self.host.calls, [t.text for t in open_session(self.out, REV).trials])
        summary = self.read()["overall"]
        self.assertEqual((summary["tokens"], summary["passed"]), (432, 24))
        self.assertEqual(summary["witness_consistency"], dict(n=168, d=168))
        self.assertEqual(summary["full_pass"], 24)
        self.assertEqual({(p["left"], p["right"]) for p in self.read("pairs.csv")},
                         {("bare", "review_demand"), ("without_demand", "all_demand"),
                          ("bare", "without_demand"), ("review_demand", "all_demand")})
        self.assertEqual(summary["metrics"]["evidence_accuracy"], dict(n=144, d=144))
        self.assertEqual(summary["metrics"]["false_ready_rate"], dict(n=0, d=24))
        for name, n in (("pairs", 24), ("strict-pairs", 24), ("repeats", 12), ("samples", 144), ("singles", 432)):
            self.assertEqual(len(self.read(name + ".csv")), n)
        self.assertTrue(all(p["same_input"] == "1" for p in self.read("repeats.csv")))
        self.assertTrue(all(p["same_input"] == "0" for p in self.read("pairs.csv")))
        self.assertTrue(all(r["guide_input_delta"] == "0" for r in self.read("costs.csv")))
        with ZipFile(self.result) as z:
            prior = {name: z.read(name) for name in z.namelist()}
            for raw in prior.values():
                for secret in (b'private-', b'"answer"', b'"saved"', b'"receipt"', str(self.out).encode()):
                    self.assertNotIn(secret, raw)
        before = self.checkpoint.read_bytes()
        self.host = None
        self.assertEqual(self.run_app(), 0)
        self.assertEqual(self.run_app(False), 0)
        self.assertEqual(self.checkpoint.read_bytes(), before)
        with ZipFile(self.result) as z:
            self.assertEqual({name: z.read(name) for name in z.namelist()}, prior)

    def test_crash_after_reservation_is_unknown_and_never_retried(self):
        original = self.host.request
        def stop(*args):
            original(*args)
            raise KeyboardInterrupt()
        with patch.object(self.host, "request", stop):
            self.assertEqual(self.run_app(), 2)
        self.assertEqual((self.read()["unissued"], self.read()["overall"]["unknown"]), (23, 1))
        self.assertEqual(self.run_app(), 2)
        self.assertEqual(self.read()["overall"]["scored"], 23)
        self.assertEqual(len(self.host.calls), 24)
        self.assertEqual(len(self.read("repeats.csv")), 11)
        self.assertEqual(self.read("scores.csv")[0]["complete"], "")

    def test_host_error_counts_cost_not_grade(self):
        original = self.host.request
        def bad(*args):
            record = original(*args)
            record["saved"]["returncode"] = 1
            return record
        with patch.object(self.host, "request", bad):
            self.assertEqual(self.run_app(), 2)
        summary = self.read()["overall"]
        self.assertEqual((summary["errors"], summary["tokens"], summary["scored"]), (1, 18, 0))
        self.assertFalse(self.read("samples.csv"))
        with patch.object(self.host, "select", return_value=("codex-cli 0.180.0", self.host.model)):
            with self.assertRaises(ValueError):
                self.run_app()
        self.assertEqual(len(self.host.calls), 1)
        self.assertEqual(self.run_app(), 2)
        self.assertEqual(len(self.host.calls), 24)
        self.assertEqual(self.read()["overall"]["passed"], 23)

    def test_warning_validated_on_replay_and_separate_from_invalid(self):
        original = self.host.request
        def changed(*args):
            record = original(*args)
            if len(self.host.calls) == 1:
                events = fallback()
                events[2]["message"] = "Reconnecting... 2/5 (private-detail)"
                events[-2]["item"].update(phase="final_answer", text=record["saved"]["answer"])
                events[-1]["usage"] = dict(events[-1]["usage"], reasoning_output_tokens=0)
                record["saved"] = transport31.capture(stream(events), 0, VERSION)
            if len(self.host.calls) == 2:
                record["saved"]["answer"] = "private-invalid"
            if len(self.host.calls) == 3:
                reply = decode(record["saved"]["answer"])
                reply["answer"]["current"][4] = 7
                record["saved"]["answer"] = encode(reply)
            return record
        with patch.object(self.host, "request", changed):
            self.assertEqual(self.run_app(), 0)
        self.assertEqual(self.read()["overall"]["passed"], 22)
        self.assertEqual(self.read()["overall"]["invalid"], 1)
        self.assertEqual(sum(p["same_error_locations"] == "" for p in self.read("repeats.csv")), 1)
        self.assertEqual(self.read()["overall"]["warnings"], 1)
        self.assertEqual(self.read()["strict"]["scored"], 23)
        self.assertLess(len(self.read("strict-pairs.csv")), 24)
        errors = [r for r in self.read("samples.csv") if r["correct"] == "False"]
        self.assertEqual([(r["sample"], r["actual"], r["matching_masks"]) for r in errors],
                         [("5", "7", "[]")])
        self.assertEqual(len([r for r in self.read("repeats.csv") if r["pass_delta"] != "0"]), 2)
        with ZipFile(self.result) as z:
            self.assertTrue(all(b"private-" not in z.read(name) for name in z.namelist()))
        self.host = None
        self.assertEqual(self.run_app(False), 0)
        self.assertEqual(self.read()["overall"]["passed"], 22)

    def test_lost_or_damaged_state_cannot_restart(self):
        with patch.object(self.host, "verified", side_effect=[True, False]):
            self.assertEqual(self.run_app(), 2)
        prior = self.result.read_bytes()
        saved = self.checkpoint.read_bytes()
        state = journal31.read(self.checkpoint)
        with self.assertRaises(ValueError):
            self.run_app(revision="b" * 40)
        _write(self.checkpoint, dict(state, attempts=[]))
        with self.assertRaises(ValueError):
            self.run_app()
        self.checkpoint.write_bytes(saved + b"broken")
        with self.assertRaises(ValueError):
            self.run_app(False)
        self.checkpoint.write_bytes(saved)
        self.checkpoint.parent.rename(self.out / "moved")
        for live in (True, False):
            with self.assertRaises(ValueError):
                self.run_app(live)
        self.assertEqual(len(self.host.calls), 1)
        self.assertEqual(prior, self.result.read_bytes())

    def test_lock_missing_and_legacy_records(self):
        with dispatch_lock(self.out):
            with self.assertRaises(ValueError):
                self.run_app()
        with self.assertRaises(ValueError):
            self.run_app(False)
        self.assertFalse((self.out / "private").exists())
        (self.out / "private" / "round-0001").mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.run_app()
        self.assertFalse(self.host.calls)
        self.assertFalse(self.result.exists())

    def test_resume_before_first_call_rechecks_pinned_name(self):
        with patch.object(self.host, "verified", return_value=False):
            self.assertEqual(self.run_app(), 2)
        self.assertEqual(self.read()["unissued"], 24)
        with patch.object(self.host, "select", return_value=(VERSION, "gpt-other")) as select:
            with self.assertRaises(ValueError):
                self.run_app()
            select.assert_called_once_with(self.host.model)
        self.assertFalse(self.host.calls)

    def test_initial_checkpoint_is_published_whole(self):
        with patch("r34._write", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.run_app()
        self.assertFalse(self.checkpoint.parent.exists())
        def interrupt_marker(target, value):
            if target.name == "R34-issued.json":
                raise KeyboardInterrupt()
            _write(target, value)
        with patch("session33._write", side_effect=interrupt_marker):
            self.assertEqual(self.run_app(), 2)
        self.assertEqual(self.read()["unissued"], 24)
        self.assertFalse(self.host.calls)
        self.assertEqual(self.run_app(), 0)
        self.assertEqual(len(self.host.calls), 24)

    def test_successive_interruptions_before_publish_recover_conservatively(self):
        for count in (1, 2):
            def stop_before_publish(target, value):
                if target.name == "R34-issued.json" and len(value["ids"]) == count:
                    raise KeyboardInterrupt()
                _write(target, value)
            with patch("session33._write", side_effect=stop_before_publish):
                self.assertEqual(self.run_app(), 2)
            self.assertEqual(self.read()["overall"]["unknown"], count)
        self.assertFalse(self.host.calls)
        self.assertEqual(self.run_app(False), 0)
        self.assertEqual(self.run_app(), 2)
        self.assertEqual(self.read()["overall"]["passed"], 22)
        self.assertEqual(len(self.host.calls), 22)

    def with_answers(self, edit):
        request = self.host.request

        def substitute(*args):
            receipt = request(*args)
            obj = decode(receipt["saved"]["answer"])
            edit(len(self.host.calls), obj["answer"])
            receipt["saved"]["answer"] = encode(obj)
            return receipt

        with patch.object(self.host, "request", substitute):
            self.assertEqual(self.run_app(), 0)

    def test_same_wrong_field_different_sample_is_not_stable(self):
        def edit(i, answer):
            position = 0 if i <= 12 else 1
            answer["before"][position] += 1
            answer["history"].append(987654321)

        self.with_answers(edit)
        self.assertTrue(all(p["same_error_locations"] == "0" and p["same_failures"] == "1"
                            for p in self.read("repeats.csv")))
        self.assertIn("错误位置或状态变化 12 对", self.read("REPORT.md"))
        rows = self.read("R34-Diff.json")["rows"]
        self.assertEqual([d["before_error_samples"] for d in rows], [[1]] * 12 + [[2]] * 12)
        self.assertTrue(all(r["history_invalid_order"] for r in rows))
        self.assertNotIn("987654321", encode(rows))

    def test_single_and_evidence_differences_with_equal_core_pass(self):
        def edit(i, answer):
            if i in (1, 2):
                answer["faults"][0] |= 2
            if i == 1:
                answer["singles"][0][1] = 5
            if i == 3:
                del answer["singles"]
            if i == 4:
                answer["singles"] = "private-trace"
            if i == 5:
                answer["singles"][2][1] = 123456789

        self.with_answers(edit)
        overall = self.read()["overall"]
        self.assertEqual((overall["passed"], overall["full_pass"], overall["trace_scored"]), (22, 19, 22))
        self.assertEqual(overall["singles"], dict(n=394, d=396))
        d = self.read("R34-Diff.json")["rows"]
        self.assertEqual([r["trace_status"] for r in d[:4]], ["ok", "ok", "missing", "invalid"])
        for pos in (0, 1):
            x = d[pos]["changes"][0]
            self.assertFalse(x["matches_reported_first"])
            self.assertEqual(x["matches_single"], pos == 0)
            self.assertEqual(x["extra_samples"][0]["single_correct"], pos == 1)
        self.assertTrue(d[4]["singles"][13]["out_of_range"])
        self.assertIsNone(d[4]["singles"][13]["actual"])
        with ZipFile(self.result) as z:
            for name in z.namelist():
                self.assertNotIn(b"private-trace", z.read(name))
                self.assertNotIn(b"123456789", z.read(name))

    def test_last_intent_reconciles_without_reissuing(self):
        def stop(target, value):
            if target.name == r34.MARKER and len(value["ids"]) == 24:
                raise KeyboardInterrupt()
            _write(target, value)

        with patch("session33._write", stop):
            self.assertEqual(self.run_app(), 2)
        self.assertEqual(self.read()["overall"]["unknown"], 1)
        self.assertEqual(self.read("R34-Diff.json")["rows"][-1]["status"], "unknown")
        self.assertEqual(len(journal31.read(self.out / r34.MARKER)["ids"]), 24)
        self.assertEqual(len(self.host.calls), 23)
        self.host = None
        self.assertEqual(self.run_app(), 2)
        self.assertEqual(self.run_app(False), 0)
