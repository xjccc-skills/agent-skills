"""Test both arms without inference. CI uses live sections instead of historical blobs."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cases15 import probes
from project15 import ROOT, Project, normalize
from retry_policy import classify, next_request, route
from rejection15 import check_literal_error
from test_warehouse import FIX
from trial15 import PINS, diagnostic, host, trial
from verify15 import effective, validate, write


class Policy(unittest.TestCase):
    def test_distinguish_errors(self):
        self.assertEqual(classify(malformed=True), "format")
        self.assertEqual(classify(invalid_code=True), "compile")
        self.assertEqual(classify(wrong_contract=True), "contract")
        self.assertEqual(classify(), "behavior")
        with self.assertRaises(ValueError):
            classify(malformed=1)
        trace = dict(errors={"f": "unsupported Python Expr"}, attempts=[])
        self.assertEqual(diagnostic(trace, "f")[0], "format")
        trace = dict(errors={}, attempts=[dict(choice={"f": True}, error="expected units as a nonnegative safe integer")])
        self.assertEqual(diagnostic(trace, "f")[0], "contract")

    def test_block_only_same_plan(self):
        rows = [dict(case=0, actual=0)]
        seen = set()
        def ticket(scope, cause, observations=rows):
            return next_request(scope, "a", observations, cause, seen)
        seen.add(ticket("v1", "behavior")["key"])
        self.assertIsNone(ticket("v1", "behavior"))
        self.assertIsNotNone(ticket("v2", "behavior"))
        self.assertIsNotNone(ticket("v1", "compile"))
        self.assertIsNotNone(ticket("v1", "behavior", [dict(case=0, actual=False)]))
        with self.assertRaises(ValueError):
            ticket("v1", "unknown")

    def test_route_only_first_failure(self):
        data = dict(send=[False], read=[False])
        self.assertEqual(route(list(data), data, retry=False), ["send", "read"])
        self.assertEqual(route(list(data), data, retry=True), ["send"])
        data["send"] = [True]
        self.assertEqual(route(list(data), data, retry=True), ["read"])
        data["read"] = [True]
        self.assertEqual(route(list(data), data, retry=True), [])
        with self.assertRaises(ValueError):
            route(["read"], data, retry=True)
        with self.assertRaises(ValueError):
            route(["read"], {"read": [1]}, retry=True)

    def test_loss_is_not_effective(self):
        self.assertFalse(effective("100", "011"))
        self.assertFalse(effective("011", "011"))
        self.assertTrue(effective("110", "111"))


class Syntax(unittest.TestCase):
    def test_local_updates(self):
        code = "qty += capacity - 1\nreturn qty // capacity"
        with self.assertRaises(ValueError):
            normalize("cartons", code)
        with tempfile.TemporaryDirectory() as tmp:
            p = Project(Path(tmp), expanded=True)
            p.write({"cartons": normalize("cartons", code, expanded=True)[0]})
            self.assertTrue(all(r["passed"] for r in p.check([c for c in probes("R") if c[0] == "cartons"])))
        for body in ("import os", "qty **= capacity", "return round(qty)", "qty.x += 1"):
            with self.assertRaises(ValueError):
                normalize("cartons", body, expanded=True)

    def test_diagnostic_accepts_only_literal_value_errors(self):
        header = "def cartons(qty: int, capacity: int) -> int:\n    "
        check_literal_error(header + "raise ValueError('bad')", "cartons", True)
        for expr in ("ValueError(qty)", "RuntimeError('bad')", "ValueError(str(qty))",
                     "ValueError('bad') from other", "ValueError('bad', qty)"):
            with self.assertRaises(ValueError):
                check_literal_error(header + "raise " + expr, "cartons", True)

    def test_math_and_let_are_bounded(self):
        body = "let end = Math.ceil(items/size); return items ? Math.min(Math.max(saved ?? 1, 1), end) : null;"
        for expanded in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                p = Project(Path(tmp), expanded=expanded)
                p.write({"page": normalize("page", body)[0]})
                if not expanded:
                    with self.assertRaises(ValueError):
                        p.check(probes("D"))
                    continue
                self.assertTrue(all(r["passed"] for r in p.check(probes("D"))))
                for bad in ("return Math.random();", "let n = 0; n = 1; return n;", "return Number(saved);"):
                    p.write({"page": normalize("page", bad)[0]})
                    with self.assertRaises(ValueError):
                        p.check(probes("D"))


def docs(args, **kwargs):
    names = ("clean-code", "development-delivery", "development-team")
    role = names[next(pins.index(args[-1]) for pins in PINS.values() if args[-1] in pins)]
    return (ROOT / "evals/development-upgrade/r19/fixtures" / f"{role}.md").read_bytes()


class Archive(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("trial15.subprocess.check_output", side_effect=docs))

    def fake(self, task, arm, answers, *, recover=False):
        responses = iter(answers)
        def api(_, request):
            edits = next(responses)
            reply = {k: edits[k.removesuffix("_body")] for k in request["format"]["required"]}
            return dict(model=host.MODEL, done=True, done_reason="stop", prompt_eval_count=23,
                        eval_count=19, message={"content": host.encode(reply)})
        with patch.object(host, "api", side_effect=api):
            return dict(trial(task, arm, recover=recover), job=15)

    def test_no_call_after_repeated_failure(self):
        bad = dict(inspection="hold")
        row = self.fake("C", "r15", [bad, bad])
        self.assertEqual(row["stop"], "no_new_plan")
        result = validate(row)
        self.assertEqual((result["suppressed"], result["calls"], result["tokens"]), (1, 2, 84))
        self.assertEqual((result["fixed"], result["effective"]), (0, 0))

    def test_specific_repair_has_a_cost(self):
        row = self.fake("C", "r15", [dict(inspection="hold"), FIX])
        self.assertEqual(row["turns"][1]["stages"][0]["plans"]["inspection"]["strategy"], "format")
        result = validate(row)
        self.assertEqual((result["effective"], result["retry_tokens"], result["fixed"]), (1, 42, 1))

    def test_wire_and_first_divergence(self):
        sequence = [dict(stock="return {'bad':0}"), dict(topup="return 0;"), FIX, FIX]
        frozen = self.fake("T", "r15", sequence)
        self.assertTrue(frozen["turns"][1]["rolled_back"])
        self.assertEqual(frozen["stop"], "no_new_plan")
        row = self.fake("T", "r15", sequence, recover=True)
        self.assertEqual([[s["owners"] for s in t["stages"]] for t in row["turns"]],
                         [[["stock"], ["topup"]], [["stock"]], [["topup"]]])
        self.assertEqual(row["turns"][1]["stages"][0]["plans"]["stock"]["strategy"], "contract")
        self.assertEqual(row["turns"][2]["stages"][0]["wire"], {"units": 5})
        self.assertEqual(row["stop"], "passed")

    def test_independent_failure_blocks_acceptance(self):
        edit = "if stock == 19:\n    return {}\n" + FIX["allocation"]
        for arm in PINS:
            result = validate(self.fake("B", arm, [dict(allocation=edit)]))
            self.assertEqual((result["false_pass"], result["fixed"]), (1, 0))

    def test_combination_and_duplicate_archive(self):
        row = self.fake("R", "r15", [FIX])
        result = validate(row)
        self.assertEqual((result["effective"], result["fixed"]), (1, 1))
        with self.assertRaises(ValueError):
            write([row, row], io.StringIO())
        for calls in ([], row["calls"]*2, [dict(row["calls"][0], request="wrong")]):
            with self.assertRaises(ValueError):
                validate(dict(row, calls=calls))
        row["turns"][0]["files"]["deposit"] = "altered"
        with self.assertRaises(ValueError):
            validate(row)
