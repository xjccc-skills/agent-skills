from contextlib import redirect_stdout
from io import StringIO
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import r36
import evidence35
from continuation32 import _write
import journal31
from paper import decode, encode
from records23 import dispatch_lock
from r36 import open_session
from replay31 import archived_guides
from smoke35 import Synthetic, VERSION
from test_transport31 import fallback, stream
from test_history36 import control, read as history
import transport31

REV = "f" * 40


class Batch(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="单机 R36 ")
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.host = Synthetic()
        self.result = self.out / "R36-Analysis.zip"
        self.checkpoint = self.out / "private" / "continuation.json"

    def run_app(self, live=True, revision=REV):
        with redirect_stdout(StringIO()):
            return r36.execute(self.out, revision, live=live, host=self.host)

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
        for name, n in (("pairs", 24), ("strict-pairs", 24), ("repeats", 24), ("strict-repeats", 24),
                        ("before", 144), ("losses", 0), ("factors", 12), ("strict-factors", 12),
                        ("stability", 8), ("witnesses", 168), ("samples", 144), ("singles", 432)):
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
        self.check_paused_replay("interrupted")
        self.assertEqual(self.run_app(), 2)
        self.assertEqual(self.read()["overall"]["scored"], 23)
        self.assertEqual(len(self.host.calls), 24)
        self.assertEqual(len(self.read("repeats.csv")), 22)
        self.assertEqual(self.read()["stability"], dict(all_pass=7, mixed=0, all_fail=0, incomplete=1))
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
        self.check_paused_replay(self.read("scores.csv")[0]["reason"] or "host_error")
        with patch.object(self.host, "select", return_value=("codex-cli 0.180.0", self.host.model)):
            with self.assertRaises(ValueError):
                self.run_app()
        self.assertEqual(len(self.host.calls), 1)
        self.assertEqual(self.run_app(), 2)
        self.assertEqual(len(self.host.calls), 24)
        self.assertEqual(self.read()["overall"]["passed"], 23)
        self.assertEqual(self.read()["stability"]["incomplete"], 1)
        self.assertEqual(self.read()["overall"]["witness_accuracy"], dict(n=161, d=161))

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
        self.assertEqual(len(self.read("repeats.csv")), 22)
        self.assertEqual(len(self.read("strict-repeats.csv")), 20)
        self.assertEqual(self.read()["stability"], dict(all_pass=6, mixed=1, all_fail=0, incomplete=1))
        self.assertEqual(self.read()["strict_stability"], dict(all_pass=5, mixed=1, all_fail=0, incomplete=2))
        self.assertEqual(self.read()["overall"]["warnings"], 1)
        self.assertEqual(len(self.read("factors.csv")), 11)
        self.assertEqual(len(self.read("strict-factors.csv")), 10)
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
        for name in ("R34-Analysis.zip", "R35-issued.json", "r35-analysis.ZIP"):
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
        self.assertEqual(self.read()["stability"]["incomplete"], 8)
        self.assertTrue(all(decode(g["statuses"]) == ["unissued"] * 3 for g in self.read("stability.csv")))
        with patch.object(self.host, "select", return_value=(VERSION, "gpt-other")) as select:
            with self.assertRaises(ValueError):
                self.run_app()
            select.assert_called_once_with(self.host.model)
        self.assertFalse(self.host.calls)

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

    def test_last_intent_reconciles_without_reissuing(self):
        def stop(target, value):
            if target.name == r36.MARKER and len(value["ids"]) == 24:
                raise KeyboardInterrupt()
            _write(target, value)

        with patch("session33._write", stop):
            self.assertEqual(self.run_app(), 2)
        self.assertEqual(self.read()["overall"]["unknown"], 1)
        self.assertEqual(self.read("R36-Diff.json")["rows"][-1]["status"], "unknown")
        self.assertEqual(len(journal31.read(self.out / r36.MARKER)["ids"]), 24)
        self.assertEqual(len(self.host.calls), 23)
        self.host = None
        self.assertEqual(self.run_app(), 2)
        self.assertEqual(self.run_app(False), 0)

    def check_paused_replay(self, expected):
        original = self.checkpoint.read_bytes()
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(r36.execute(self.out, REV, host=None), 0)
        self.assertNotIn("全部已签发", out.getvalue())
        self.assertIn("run.command", out.getvalue())
        self.assertEqual(self.read()["pause"], expected)
        self.assertEqual(self.checkpoint.read_bytes(), original)


    def test_all_three_round_pairs_and_same_round_contrasts(self):
        self.assertEqual(self.run_app(), 0)
        meta = self.read()
        self.assertEqual([s["passed"] for s in meta["rounds"].values()], [8, 8, 8])
        self.assertEqual(meta["stability"], dict(all_pass=8, mixed=0, all_fail=0, incomplete=0))
        self.assertEqual(meta["stability"], meta["strict_stability"])
        rows = {r["ordinal"]: r for r in self.read("scores.csv")}
        pairs = self.read("repeats.csv")
        for i, j in (("1", "2"), ("2", "3"), ("1", "3")):
            self.assertEqual(sum(p["left_repeat"] == i and p["right_repeat"] == j for p in pairs), 8)
        for pair in pairs:
            a, b = (rows[pair[key]] for key in ("left_ordinal", "right_ordinal"))
            self.assertEqual(a["input_sha256"], b["input_sha256"])
            self.assertEqual((pair["input_delta"], pair["cached_delta"]), ("0", "0"))
        for item in self.read("stability.csv"):
            sequence = [rows[str(i)] for i in decode(item["ordinals"])]
            self.assertEqual([r["repeat"] for r in sequence], ["1", "2", "3"])
            self.assertEqual({r["input_sha256"] for r in sequence}, {item["input_sha256"]})
        for pair in self.read("factors.csv"):
            a, b = (rows[pair[key]] for key in ("left_ordinal", "right_ordinal"))
            self.assertEqual(a["cell"], b["cell"])
            self.assertEqual(a["repeat"], b["repeat"])
            self.assertEqual((a["task"], b["task"]), ("literal3", "escaped3"))

    def test_three_consistent_wrong_and_one_inconsistent_witness(self):
        # Follow a prompt through the rotated order, even if its ordinal changes.
        first = None
        def edit(i, answer):
            nonlocal first
            first = first or self.host.calls[0]
            if self.host.calls[-1] == first:
                answer.update(evidence35.reference("literal2"))
            elif i == 2:
                answer["witness"][0] = 9876543210

        self.with_answers(edit)
        meta = self.read()
        self.assertEqual(meta["stability"], dict(all_pass=6, mixed=1, all_fail=1, incomplete=0))
        s = meta["overall"]
        self.assertEqual((s["passed"], s["linked_misses"], s["linked_samples"]), (20, 15, 3))
        self.assertEqual(s["witness_accuracy"], dict(n=158, d=168))
        self.assertEqual(s["witness_consistency"], dict(n=167, d=168))
        self.assertEqual(s["consistent_wrong"], 9)
        data = self.read("witnesses.csv")
        self.assertEqual(sum(w["matches_expected"] == "False" for w in data), 10)
        self.assertEqual(data[7]["out_of_range"], "True")
        self.assertEqual(data[7]["actual_witness"], "")
        self.assertIn("158/168", self.read("REPORT.md"))
        self.assertIn("167/168", self.read("REPORT.md"))
        with ZipFile(self.result) as z:
            self.assertTrue(all(b"9876543210" not in z.read(f) for f in z.namelist()))

    def test_trace_does_not_rescore_main_or_fill_in_missing_singles(self):
        def edit(i, answer):
            if i == 1:
                del answer["singles"]
            if i == 2:
                answer["singles"][0][0] = 12

        self.with_answers(edit)
        meta = self.read()
        self.assertEqual(meta["overall"]["passed"], 24)
        self.assertEqual(meta["overall"]["full_pass"], 22)
        self.assertEqual(meta["stability"]["all_pass"], 8)
        self.assertEqual(meta["full_stability"], dict(all_pass=6, mixed=1, all_fail=0, incomplete=1))
        self.assertEqual(len(self.read("singles.csv")), 414)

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
        self.assertEqual(self.read()["repeats"], 22)
        summary = self.read()["overall"]
        self.assertEqual((summary["measured"], summary["scored"]), (23, 23))
        self.assertEqual(summary["usage_cached"], dict(total=299, measured=23))
        self.assertEqual(summary["usage_input"], dict(total=2599, measured=23))
        self.assertEqual(summary["tokens"], 2622)
        for g in self.read("stability.csv"):
            numbers = decode(g["ordinals"])
            self.assertEqual(decode(g["usage_cached"]), [v if v != 1 else None for v in numbers])
            self.assertEqual(g["same_input_count"], "" if 1 in numbers else "0")
        for p in self.read("repeats.csv"):
            a, b = int(p["left_ordinal"]), int(p["right_ordinal"])
            self.assertGreater(a, 1)
            self.assertEqual(p["input_delta"], str(b - a))
            self.assertEqual(p["cached_delta"], p["input_delta"])
            self.assertEqual(int(p["elapsed_ns_delta"]), (b - a) * 1000000)

    @archived_guides()
    def test_replay_two_r35_rounds_by_prompt_without_inventing_a_third(self):
        # Match the sixteen historical observations by their exact prompt and occurrence.
        archive = {(row["input_sha256"], int(row["repeat"])): row
                   for row in csv.DictReader(StringIO(history("scores.csv"))) if row["task"].endswith("3")}
        deltas = {item["ordinal"]: item for item in decode(history("diff.json"))["rows"]}
        planned = open_session(self.out, REV, self.host).trials
        request = self.host.request

        def substitute(*args):
            trial = planned[len(self.host.calls)]
            old = archive[trial.row["input_sha256"], trial.row["repeat"]]
            answer = control(old["task"], deltas.get(int(old["ordinal"])))
            receipt = request(*args)
            receipt["saved"]["answer"] = encode(dict(answer=answer, ready=True))
            return receipt

        with patch.object(self.host, "request", substitute), patch.object(
                self.host, "verified", side_effect=[True] * 16 + [False]):
            self.assertEqual(self.run_app(), 2)
        meta = self.read()
        self.assertEqual(meta["stability"]["incomplete"], 8)
        self.assertEqual([r["passed"] for r in meta["rounds"].values()], [7, 3, 0])
        self.assertEqual(meta["unissued"], 8)
        s = meta["overall"]
        self.assertEqual((s["scored"], s["passed"], s["linked_misses"], s["linked_samples"]), (16, 10, 19, 4))
        self.assertEqual(s["witness_accuracy"], dict(n=99, d=112))
        self.assertEqual(s["witness_consistency"], dict(n=108, d=112))
        self.assertEqual(s["consistent_wrong"], 9)
        pairs = self.read("repeats.csv")
        self.assertEqual(len(pairs), 8)
        self.assertEqual(sum(p["pass_delta"] == "-1" for p in pairs), 5)
        self.assertEqual(sum(p["pass_delta"] == "1" for p in pairs), 1)
        self.assertTrue(all(decode(g["statuses"])[2] == "unissued" for g in self.read("stability.csv")))
