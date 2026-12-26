"""Run without Git history, network, or any model."""
import io
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from test_parcel import FIX, answer, guide
from parcel11 import install, review_scans
from evidence_gate import reconcile, snapshot
from output_contract import preserve
from repair_loop import repeated_attempt, run, same_results
from trial11 import PINS, guidance, host, trial
from verify11 import validate, write


class HostPolicy(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "rule"
        self.file.write_text("old")
        self.plan = {"x": dict(target="app", config="1", input=2, expected=1, files=["rule"])}

    def test_no_effect_even_if_file_reference_and_claim_change(self):
        claims = iter(["pass", "fail"])
        logs = iter(["first", "second"])
        result = run(self.root, self.plan, lambda *_: ("fail", 0, next(logs)),
                     lambda _: self.file.write_text("(old)"), retries=3,
                     claims=lambda: {"x": next(claims)}, stop_equivalent=True)
        self.assertFalse(result["ready"])
        self.assertEqual(result["stopped"], "equivalent")
        self.assertEqual(len(result["history"]), 2)
        self.assertEqual(self.file.read_text(), "(old)")

    def test_writer_rejection_and_peer_outcomes_must_both_repeat(self):
        before = {"sender": 17, "reader": None}
        errors = {"read": "unsupported function"}
        def repeat(after, current):
            return repeated_attempt(before, after, previous_rejections=errors, rejections=current)
        self.assertTrue(repeat(before, errors))
        self.assertFalse(repeat(before, {"read": "unknown column"}))
        self.assertFalse(repeat(before, {}))
        self.assertFalse(repeat(dict(before, sender=107), errors))
        with self.assertRaises(ValueError):
            repeat(before, {"read": ""})

    def test_changed_type_preserves_retry_budget(self):
        values = iter([False, 0, 1])
        result = run(self.root, self.plan, lambda *_: ("pass", next(values), "log"),
                     lambda _: None, retries=2, stop_equivalent=True)
        self.assertTrue(result["ready"])
        self.assertEqual(len(result["history"]), 3)
        with self.assertRaises(ValueError):
            same_results({"x": 1}, {"z": 1})
        with self.assertRaises(ValueError):
            run(self.root, self.plan, self.fail, self.fail, stop_equivalent=1)

    def test_conflict_blocks_even_a_passing_observation(self):
        scope = snapshot(self.plan, self.root)["x"]["scope"]
        receipts = {"x": dict(scope=scope, status="pass", observed=1, ref="test")}
        wrong = reconcile(self.plan, receipts, self.root, claims={"x": "bad"})
        self.assertTrue(wrong["report"]["ready"])
        self.assertFalse(wrong["ready"])
        self.assertEqual(wrong["decisions"]["x"], "ok")
        self.assertTrue(reconcile(self.plan, receipts, self.root, claims={"x": "ok"})["ready"])
        missing = reconcile(self.plan, {}, self.root, claims={"x": "ok"})
        self.assertEqual(missing["decisions"]["x"], "unknown")
        self.assertFalse(missing["ready"])
        with self.assertRaises(ValueError):
            reconcile(self.plan, receipts, self.root, claims={"fake": "ok"})

    def test_scanner_version_preview_and_mismatch(self):
        folder = self.root / "parcel"
        install(folder)
        result = review_scans(folder, {k: "ok" for k in FIX["audit"]})
        self.assertEqual(result["decisions"], FIX["audit"])
        self.assertEqual(result["report"]["checks"],
                         dict(iris="pass", oak="stale", reed="fail", ash="stale", lime="mismatch", elm="pass"))
        self.assertEqual(set(result["conflicts"]), {"oak", "ash", "lime", "reed"})
        self.assertFalse(result["ready"])

    def test_old_fields_are_not_editable(self):
        for original in (False, 0, None, ""):
            protected = {"old": original}
            self.assertIs(preserve(protected, {"new": 0})["old"], original)
            with self.assertRaises(ValueError):
                preserve(protected, {"old": original})
            self.assertEqual(list(protected), ["old"])

    def test_worker_sections(self):
        docs = [guide(pin).decode() for pin in PINS["r11"]]
        simple = guidance(docs, "r11", "lane", False)
        self.assertNotIn("receipts", simple)
        self.assertIn("receipts", guidance(docs, "r11", "audit", False))
        self.assertIn("contrast", guidance(docs, "r11", "lane", True))
        self.assertIn("Hand off", guidance(docs, "r11", "read", False))
        self.assertLess(len(simple), len(guidance(docs, "r10", "lane", False)))


class Replay(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("trial11.subprocess.check_output", side_effect=lambda args, **kw: guide(args[-1])))

    def case(self, task, *replies):
        with patch.object(host, "api", side_effect=[answer(r) for r in replies]):
            return dict(trial(task, "r11"), job=19)

    def test_noop_retry_not_a_fix(self):
        row = self.case("A", {"manual": "0"}, {"manual": "(0)"})
        self.assertEqual(row["stopped"], "equivalent")
        summary = validate(row)
        self.assertEqual([summary[k] for k in ("retries", "same", "no_gain", "fixed")], [1, 1, 1, 0])

    def test_regression_before_repair_is_retained(self):
        row = self.case("A", {"manual": ":ticket % 10 = 7"}, {"manual": "0"}, FIX["lane"])
        summary = validate(row)
        self.assertEqual([summary[k] for k in ("retries", "lost", "same", "no_gain", "retry_fixed")],
                         [2, 1, 0, 1, 1])

    def test_seeded_repair_starts_at_first_response(self):
        summary = validate(self.case("R", FIX["boxes"]))
        self.assertEqual([summary[k] for k in ("rounds", "retries", "retry_fixed")], [1, 1, 1])

    def test_saved_evidence_does_not_erase_original_errors(self):
        row = self.case("C", {k: "ok" for k in FIX["audit"]})
        summary = validate(row)
        self.assertEqual([summary[k] for k in ("first_false_ok", "last_claim_errors", "saved_errors")], [4, 4, 0])
        self.assertFalse(row["turns"][0]["audit"]["ready"])

    def test_invalid_archive_fails_closed(self):
        row = self.case("A", FIX["lane"])
        with self.assertRaises(ValueError):
            write([row], io.StringIO())
        for calls in ([], row["calls"] * 2, [dict(row["calls"][0], request="changed")]):
            with self.assertRaises(ValueError):
                validate(dict(row, calls=calls))
        row["turns"][0]["receipts"][0]["passed"] = 1
        with self.assertRaises(ValueError):
            validate(row)

    def test_alternative_starts_from_first_candidate_only(self):
        from retry11 import retry
        from verify_retry import compare

        row = self.case("A", {"manual": "0"}, {"manual": "(0)"})
        for call in row["calls"]:
            call["response"]["total_duration"] = 1000000000
        with patch.object(host, "api", return_value=dict(answer(FIX["lane"]), total_duration=2000000000)):
            record = dict(retry(row), job=20)
        with patch("verify_retry.original", return_value=row):
            summary = compare(record)
            self.assertEqual((summary["original_fixed"], summary["alternative_fixed"]), (0, 1))
            record["source"] += 1
            with self.assertRaises(ValueError):
                compare(record)
