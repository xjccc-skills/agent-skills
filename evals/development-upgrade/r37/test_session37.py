from contextlib import redirect_stdout
from io import StringIO
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import r37
from cases37 import PAPERS
import repairs37
from continuation32 import _write
import journal31
from paper import decode, encode
from records23 import dispatch_lock
from r37 import open_session
from smoke37 import Synthetic, VERSION
from test_transport31 import fallback, stream
import transport31

REV = "f" * 40


class Batch(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="单机 R37 ")
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.host = Synthetic()
        self.result = self.out / "R37-Analysis.zip"
        self.checkpoint = self.out / "private" / "continuation.json"

    def run_app(self, live=True, revision=REV):
        with redirect_stdout(StringIO()):
            return r37.execute(self.out, revision, live=live, host=self.host)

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
        self.assertEqual(summary["tokens_per_success"], 18)
        self.assertEqual(summary["success_rate"], dict(n=24, d=24))
        self.assertEqual(summary["regression_rate"], dict(n=0, d=24))
        self.assertEqual(summary["stable_success_rate"], dict(n=12, d=12))
        for key in ("tasks", "groups"):
            for obj in self.read()[key].values():
                self.assertEqual(obj["passed"], 24 // len(self.read()[key]))
        self.assertEqual({(p["left"], p["right"]) for p in self.read("pairs.csv")},
                         {("bare", "review_demand"), ("without_demand", "all_demand"),
                          ("bare", "without_demand"), ("review_demand", "all_demand"), ("bare", "all_demand")})
        for name, n in (("pairs", 30), ("strict-pairs", 30), ("repeats", 12), ("strict-repeats", 12),
                        ("repairs", 24), ("checks", 264), ("costs", 24)):
            self.assertEqual(len(self.read(name + ".csv")), n)
        self.assertTrue(all(p["same_input"] == "1" for p in self.read("repeats.csv")))
        self.assertTrue(all(p["same_input"] == "0" for p in self.read("pairs.csv")))
        self.assertTrue(all(r["guide_input_delta"] == "0" for r in self.read("costs.csv")))
        with ZipFile(self.result) as z:
            prior = {name: z.read(name) for name in z.namelist()}
            for raw in prior.values():
                for secret in (b'private-', b'"answer"', b'"saved"', b'"receipt"', b"quantity * cents", str(self.out).encode()):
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
        self.check_paused_replay("interrupted")
        self.assertEqual(self.run_app(), 2)
        self.assertEqual(self.read()["overall"]["scored"], 23)
        self.assertEqual(len(self.host.calls), 24)
        self.assertEqual(len(self.read("repeats.csv")), 11)
        summary = self.read()["overall"]
        self.assertEqual(summary["stability"], dict(both_pass=11, mixed=0, both_fail=0, incomplete=1))
        self.assertIsNone(summary["tokens_per_success"])
        with redirect_stdout(StringIO()) as output:
            r37.execute(self.out, REV, host=None)
        self.assertIn("11/11，数据不足 1 组", output.getvalue())
        self.assertEqual(self.read("repairs.csv")[0]["complete"], "")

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
        self.assertFalse(self.read("checks.csv"))
        self.check_paused_replay(self.read("repairs.csv")[0]["reason"] or "host_error")
        with patch.object(self.host, "select", return_value=("codex-cli 0.180.0", self.host.model)):
            with self.assertRaises(ValueError):
                self.run_app()
        self.assertEqual(len(self.host.calls), 1)
        self.assertEqual(self.run_app(), 2)
        self.assertEqual(len(self.host.calls), 24)
        self.assertEqual(self.read()["overall"]["passed"], 23)
        self.assertEqual(self.read()["overall"]["stability"]["incomplete"], 1)
        self.assertEqual(self.read()["overall"]["tokens_per_success"], round(432 / 23, 2))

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
                task, = (t for t in PAPERS if repairs37.public(t) in args[-1])
                answer = dict(repairs37.reference(task), **PAPERS[task].regressive)
                record["saved"]["answer"] = encode(dict(answer=answer, ready=True))
            return record

        with patch.object(self.host, "request", changed):
            self.assertEqual(self.run_app(), 0)
        meta = self.read()
        summary = meta["overall"]
        self.assertEqual((summary["warnings"], summary["invalid"], summary["passed"]), (1, 1, 22))
        self.assertEqual(summary["false_ready"], 1)
        self.assertEqual(summary["regression_rate"], dict(n=1, d=23))
        self.assertEqual(summary["fix_passed"], 23)
        self.assertEqual(summary["stability"], dict(both_pass=10, mixed=2, both_fail=0, incomplete=0))
        self.assertEqual(meta["strict"]["stability"], dict(both_pass=9, mixed=2, both_fail=0, incomplete=1))
        self.assertEqual(meta["strict"]["scored"], 23)
        self.assertEqual(len(self.read("repeats.csv")), 12)
        self.assertEqual(len(self.read("strict-repeats.csv")), 11)
        self.assertLess(len(self.read("strict-pairs.csv")), 30)
        self.assertEqual(len(self.read("checks.csv")), 253)
        self.assertEqual(self.read("repairs.csv")[1]["guard_failed"], "")
        self.assertGreater(int(self.read("repairs.csv")[2]["guard_failed"]), 0)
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
        for name in ("R34-Analysis.zip", "R35-issued.json", "r35-analysis.ZIP", "R36-issued.json", "R36-Analysis.zip"):
            old = self.out / name
            old.write_bytes(b"keep")
            with self.assertRaises(ValueError):
                self.run_app()
            self.assertEqual(old.read_bytes(), b"keep")
            old.unlink()
        (self.out / "private" / "round-0001").mkdir(parents=True)
        with self.assertRaises(ValueError):
            self.run_app()
        self.assertFalse(self.host.calls)
        self.assertFalse(self.result.exists())

    def test_resume_before_first_call_rechecks_pinned_name(self):
        with patch.object(self.host, "verified", return_value=False):
            self.assertEqual(self.run_app(), 2)
        self.assertEqual(self.read()["unissued"], 24)
        self.assertEqual(self.read()["overall"]["stability"]["incomplete"], 12)
        self.assertIsNone(self.read()["overall"]["tokens_per_success"])
        with patch.object(self.host, "select", return_value=(VERSION, "gpt-other")) as select:
            with self.assertRaises(ValueError):
                self.run_app()
            select.assert_called_once_with(self.host.model)
        self.assertFalse(self.host.calls)

    def check_paused_replay(self, expected):
        original = self.checkpoint.read_bytes()
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(r37.execute(self.out, REV, host=None), 0)
        self.assertNotIn("全部已签发", out.getvalue())
        self.assertIn("run.command", out.getvalue())
        self.assertEqual(self.read()["pause"], expected)
        self.assertEqual(self.checkpoint.read_bytes(), original)

    def test_costs_and_cache_are_compared_on_the_same_prompt(self):
        original = self.host.request
        def measure(*args):
            record = original(*args)
            n = len(self.host.calls)
            record["ns"] = n * 1000000
            usage = record["saved"]["events"][-1]["usage"]
            usage.update(cached_input_tokens=n, input_tokens=n + 100)
            if n == 1:
                record["saved"]["events"][-1]["usage"] = None
            return record

        with patch.object(self.host, "request", measure):
            self.assertEqual(self.run_app(), 2)
            self.assertEqual(self.read()["pause"], "usage_invalid")
            self.assertEqual(self.read()["unissued"], 23)
            self.assertEqual(self.run_app(), 2)
        self.assertEqual(len(self.host.calls), 24)
        self.assertEqual(self.read()["repeats"], 11)
        summary = self.read()["overall"]
        self.assertEqual((summary["measured"], summary["scored"]), (23, 23))
        self.assertEqual(summary["tokens"], 2622)
        self.assertIsNone(summary["tokens_per_success"])
        self.assertEqual(sum(int(row["usage_cached"] or 0) for row in self.read("costs.csv")), 299)

    def test_calibration_failure_stops_before_host_selection(self):
        with patch.object(repairs37, "calibrate", side_effect=ValueError()), patch.object(self.host, "select") as select:
            with self.assertRaises(ValueError):
                self.run_app()
            select.assert_not_called()
        self.assertFalse(self.checkpoint.exists())

    def test_coherent_failures_are_not_stable_successes(self):
        original = self.host.request

        def broken(*args):
            record = original(*args)
            task, = (t for t in PAPERS if repairs37.public(t) in args[-1])
            record["saved"]["answer"] = encode(dict(answer=repairs37.starter(task), ready=False))
            return record

        with patch.object(self.host, "request", broken):
            self.assertEqual(self.run_app(), 0)
        summary = self.read()["overall"]
        self.assertEqual(summary["stable_success_rate"], dict(n=0, d=12))
        self.assertEqual(summary["stability"]["both_fail"], 12)
        self.assertEqual(summary["regression_rate"], dict(n=0, d=24))
        self.assertEqual(summary["fix_passed"], 0)
        self.assertEqual(summary["false_ready"], 0)
        self.assertIsNone(summary["tokens_per_success"])
