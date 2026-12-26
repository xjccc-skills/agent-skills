"""Targeted regressions for staged edits, handoffs and scoring without inference."""
import io
import unittest
from unittest.mock import patch

from test_theater import DIRECT, TYPED, answer, fixture_docs
from candidate_guard import alternatives, compare
from decisions12 import compile_rule
from trial12 import PINS, host, trial
from verify12 import validate, write


class Policy(unittest.TestCase):
    def test_larger_total_can_conceal_regression(self):
        before = {"a": True, "b": False, "c": False}
        after = {"a": False, "b": True, "c": True}
        self.assertEqual(compare(before, after), dict(gained=["b", "c"], lost=["a"], keep=False))
        self.assertFalse(compare(before, before)["keep"])
        self.assertTrue(compare(before, dict(before, b=True))["keep"])

    def test_mismatched_plans_and_nonboolean_outcomes(self):
        for before, after in [({}, {}), ({"a": True}, {"b": True}), ({"a": True}, {"a": 1})]:
            with self.assertRaises(ValueError):
                compare(before, after)

    def test_choices_are_typed_bounded_and_one_field_apart(self):
        original = {"value": 0, "flag": "on"}
        choices = {"value": [False, 0, 1], "flag": ["on", "off"]}
        options = list(alternatives(original, choices, limit=4))
        self.assertIs(type(options[0]["value"]), int)
        self.assertIs(options[1]["value"], False)
        self.assertEqual(options[-1], {"value": 0, "flag": "off"})
        self.assertEqual(len(list(alternatives(original, choices, limit=1))), 1)
        for bad in ({"value": [0, 0], "flag": ["on"]}, {"value": [False], "flag": ["on"]}, {}):
            with self.assertRaises(ValueError):
                list(alternatives(original, bad, limit=3))
        with self.assertRaises(ValueError):
            list(alternatives(original, choices, limit=True))
        with self.assertRaises(ValueError):
            compile_rule("seat", dict(TYPED["seat"], comparison="arbitrary"))


class Repair(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("trial12.subprocess.check_output", side_effect=fixture_docs))

    def case(self, task, *replies):
        with patch.object(host, "api", side_effect=[answer(r) for r in replies]):
            return dict(trial(task, "r12"), job=42)

    def test_rejected_syntax_then_typed_repair(self):
        row = self.case("A", {"center": "1 +"}, TYPED["seat"])
        first, last = row["turns"]
        self.assertEqual(first["receipts"], row["initial"])
        self.assertEqual(last["stages"]["seat"]["mode"], "choices")
        result = validate(row)
        self.assertEqual([result[k] for k in ("retry_fixed", "alternative_kept", "improved", "execution_errors")],
                         [1, 0, 1, 1])

    def test_one_alternative_recovers_wrong_rounding(self):
        row = self.case("R", dict(TYPED["locker"], rounding="down"))
        result = validate(row)
        self.assertEqual([result[k] for k in ("fixed", "retries", "alternative_kept")], [1, 1, 1])
        self.assertGreater(result["preflight"], len(row["initial"]))
        self.assertEqual(result["retry_tokens"], result["tokens"])

    def test_regressing_candidate_is_discarded(self):
        row = self.case("A", {"center": "1"}, TYPED["seat"])
        self.assertEqual(row["turns"][0]["receipts"], row["initial"])
        self.assertGreater(validate(row)["candidate_regressions"], 0)

    def test_working_sender_is_not_rewritten(self):
        # Keep every initially passing cue valid while failing on the long cue.
        row = self.case("T", DIRECT["send"], {"seconds": "CASE WHEN :frame > 700 THEN 0 ELSE (:frame-120)/24 END"}, TYPED["read"])
        first, last = row["turns"]
        self.assertEqual(first["stages"]["read"]["wire"]["result"], {"frame": 168})
        self.assertEqual(first["files"]["send"], last["files"]["send"])
        self.assertEqual(list(last["stages"]), ["read"])
        result = validate(row)
        self.assertEqual([result[k] for k in ("calls", "handoffs", "retry_fixed")], [3, 2, 1])

    def test_joint_regression_restores_both_files(self):
        row = self.case("T", DIRECT["send"], {"seconds": "1 +"}, TYPED["send"], TYPED["read"])
        first = row["turns"][0]
        self.assertTrue(first["rolled_back"])
        self.assertEqual(first["receipts"], row["initial"])
        result = validate(row)
        self.assertEqual((result["rollback"], result["lost_public"], result["fixed"]), (12, 0, 1))

    def test_restage_checks_sender_and_receiver_request(self):
        from handoff12 import restage

        row = self.case("T", {"frame": ":seconds * 24 + 120"}, {"seconds": "1 +"}, TYPED["send"], TYPED["read"])
        docs = [fixture_docs(["git", pin]).decode() for pin in PINS["r12"]]
        self.assertEqual(restage(row, docs), 17)
        with self.assertRaisesRegex(ValueError, "request differs"):
            restage(row, [doc.replace("## Handoff", "## Handoff\nNew requirements.") for doc in docs])
        row["turns"][0]["stages"]["send"]["attempts"][0]["source"] = "SELECT 0 AS frame"
        with self.assertRaisesRegex(ValueError, "sender no longer valid"):
            restage(row, docs)

    def test_evidence_conflicts_are_separate_from_report_quality(self):
        row = self.case("C", {k: "ok" for k in DIRECT["audit"]})
        self.assertFalse(row["turns"][0]["audit"]["ready"])
        result = validate(row)
        self.assertEqual([result[k] for k in ("false_ok", "saved_errors", "fixed")], [4, 0, 1])

    def test_public_pass_with_hidden_failure_is_counted(self):
        result = validate(self.case("A", {"center": ":seat IN (18,20,21,24)"}))
        self.assertEqual((result["false_pass"], result["fixed"]), (1, 0))

    def test_archive_rejects_missing_and_changed_data(self):
        row = self.case("A", DIRECT["seat"])
        with self.assertRaises(ValueError):
            write([row], io.StringIO())
        for calls in ([], row["calls"] * 2, [dict(row["calls"][0], request="changed")]):
            with self.assertRaises(ValueError):
                validate(dict(row, calls=calls))
        row["turns"][0]["stages"]["seat"]["chosen"] = 4
        with self.assertRaises(ValueError):
            validate(row)


class Refinement(unittest.TestCase):
    def test_two_independent_improvements_share_one_budget(self):
        from candidate_guard import refine

        seen = []
        def evaluate(d):
            self.assertNotIn(d, seen)
            seen.append(d)
            return {"current": True, "one": d["a"], "two": d["b"]}

        initial = {"a": False, "b": False}
        domains = {k: [False, True] for k in initial}
        before = {"current": True, "one": False, "two": False}
        result = refine(initial, domains, before, evaluate, limit=4)
        self.assertTrue(all(result["checks"].values()))
        self.assertEqual(result["attempts"], 4)
        seen.clear()
        limited = refine(initial, domains, before, evaluate, limit=3)
        self.assertEqual(limited["attempts"], 3)
        self.assertEqual(limited["choice"], {"a": True, "b": False})

    def test_no_improvement_does_not_replace_baseline(self):
        from candidate_guard import refine

        baseline = {"old": True, "missing": False}
        def observe(d):
            return None if d["option"] else {"old": False, "missing": True}

        result = refine({"option": False}, {"option": [False, True]}, baseline, observe, limit=9)
        self.assertEqual(result, dict(choice=None, checks=baseline, attempts=2))
