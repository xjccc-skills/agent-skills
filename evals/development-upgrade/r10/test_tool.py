"""Offline tests for tool boundaries, repair accounting and archived responses."""
import io
import unittest
from unittest.mock import patch

from library10 import HERE, decode
from evidence_gate import snapshot, verify
from test_project import FIX
from trial10 import host, trial
from verify10 import validate, write


class Contract(unittest.TestCase):
    def test_zero_and_false_are_preserved(self):
        fields = {"count": {"type": "integer"}, "valid": {"type": "boolean"}}
        result = decode('{"count":0,"valid":false}', fields)
        self.assertIs(result["valid"], False)
        self.assertIs(type(result["count"]), int)
        self.assertEqual(result["count"], 0)
        with self.assertRaises(ValueError):
            decode('{"count":false,"valid":0}', fields)

    def test_exact_shape_and_values(self):
        fields = {"field": {"type": "string", "enum": ["ok"]}}
        for raw in ('[]', '{}', '{"field":"ok","field":"ok"}', '{"field":"ok","extra":0}',
                    '{"field":"other"}', '{"field":"ok"} more', '{"field":null}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                decode(raw, fields)
        for raw in ('{"field":" "}', r'{"field":"\u0000"}', r'{"field":"\ud800"}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                decode(raw, {"field": {"type": "string"}})
        with self.assertRaises(ValueError):
            decode('{"field":"馆"}', {"field": {"type": "string"}}, limit=14)


class Evidence(unittest.TestCase):
    def test_hall_receipts_disagree_with_model_claims(self):
        # Independent synthetic host records for the four halls. Only west upgrades.
        plan = {hall: dict(target=hall, config="catalog-6/zh/kiosk", files=[],
                           input="new book", expected=True)
                for hall in ("east", "west", "north", "south")}
        previous = dict(plan, west=dict(plan["west"], config="catalog-5/zh/kiosk"))
        bindings = snapshot(previous, HERE)
        receipts = {hall: dict(scope=b["scope"], status="fail" if hall == "north" else "pass",
                               observed=hall != "north", ref=f"synthetic/{hall}")
                    for hall, b in bindings.items()}
        report = verify(plan, receipts, HERE)
        self.assertEqual(report["checks"], dict(east="pass", west="stale", north="fail", south="pass"))
        self.assertEqual(set(report["pending"]), {"west", "north"})
        claimed = verify(plan, receipts, HERE, claims={"north": "unrun", "west": "pass"})
        self.assertFalse(claimed["ready"])
        self.assertEqual(claimed["checks"]["north"], "fail (reported unrun)")
        self.assertEqual(claimed["checks"]["west"], "stale (reported pass)")
        preview = dict(plan, west=dict(plan["west"], config="catalog-6/zh/web"))
        receipts["west"]["scope"] = snapshot(preview, HERE)["west"]["scope"]
        self.assertEqual(verify(plan, receipts, HERE)["checks"]["west"], "stale")


class Repairs(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("trial10.subprocess.check_output", return_value=b"offline fixture"))

    def run_case(self, task, replies, arm="r10"):
        responses = [dict(model=host.MODEL, done=True, done_reason="stop", prompt_eval_count=10,
                          eval_count=7, message={"content": host.encode(r)}) for r in replies]
        with patch.object(host, "api", side_effect=responses):
            return dict(trial(task, arm), job=42)

    def test_rejected_sql_preserves_previous_file_and_costs_a_round(self):
        row = self.run_case("A", [{"available": "1 +"}, FIX["hours"]])
        first = row["turns"][0]
        self.assertIn("hours", first["rejected"])
        self.assertEqual(row["initial"], first["receipts"])
        summary = validate(row)
        self.assertEqual((summary["fixed"], summary["unchanged"], summary["rejected"]), (1, 1, 1))
        self.assertEqual((summary["tokens"], summary["rounds"], summary["execution_errors"]), (34, 2, 0))

    def test_direct_write_runtime_failure_is_counted(self):
        row = self.run_case("A", [{"write": "SELECT 1 +"}, {"write": "SELECT 1 +"}], "r9")
        summary = validate(row)
        self.assertEqual((summary["execution_errors"], summary["rejected"], summary["fixed"]), (2, 0, 0))

    def test_changed_text_without_changed_results(self):
        row = self.run_case("A", [{"available": "0"}, {"available": "(0)"}])
        summary = validate(row)
        self.assertEqual((summary["unchanged"], summary["retry_same_results"], summary["retry_gained"]),
                         (0, 1, 0))

    def test_reader_retry_preserves_passing_sender(self):
        row = self.run_case("T", [FIX["send"], {"minutes": ":seconds"}, FIX["read"]])
        first, last = row["turns"]
        self.assertEqual(first["files"]["send"], last["files"]["send"])
        summary = validate(row)
        self.assertEqual((summary["calls"], summary["first"], summary["final"]), (3, "100", "111"))

    def test_project_pass_with_unseen_failure(self):
        row = self.run_case("A", [{"available": ":hour IN (9,17)"}])
        summary = validate(row)
        self.assertEqual((summary["fixed"], summary["false_pass"], summary["missed"]), (0, 1, 1))

    def test_incomplete_or_altered_archive(self):
        row = self.run_case("A", [FIX["hours"]])
        with self.assertRaises(ValueError):
            write([row], io.StringIO())
        for calls in ([], row["calls"] * 2, [dict(row["calls"][0], request="changed")]):
            with self.assertRaises(ValueError):
                validate(dict(row, calls=calls))
        row["turns"][0]["receipts"][0]["passed"] = 1
        with self.assertRaises(ValueError):
            validate(row)
