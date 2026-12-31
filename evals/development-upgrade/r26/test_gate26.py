"""Exercise the shipped evidence CLI and scalar function wrapper without running edits."""
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from bootstrap26 import HERE

sys.path.insert(0, str(HERE.parents[2] / "development-delivery/skills/development-delivery/scripts"))
import evidence_gate as gate
from patch_feedback import function_body


class DecimalEvidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.plan = self.root / "plan.json"
        self.expected("999999999999999.01")

    def expected(self, token):
        self.plan.write_text('{"price":{"target":"x","config":"v1","input":0,"expected":'
                             + token + ',"files":[]}}', encoding="utf8")

    def cli(self, code, *args):
        result = subprocess.run([sys.executable, "-B", gate.__file__, "plan.json", *args],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        if code == 2:
            self.assertIn("invalid evidence", result.stderr)
            return None
        return json.loads(result.stdout)

    def observe(self, scope, number, code):
        receipt = '{"price":{"status":"pass","ref":"trace","scope":"%s","observed":%s}}'
        (self.root / "receipt.json").write_text(receipt % (scope, number), encoding="utf8")
        return self.cli(code, "--receipts", "receipt.json")

    def test_cent_difference_and_equivalent_notation(self):
        scope = self.cli(0, "--snapshot")["price"]["scope"]
        for value in ("999999999999999.01", "999999999999999010e-3"):
            self.assertTrue(self.observe(scope, value, 0)["ready"])
        for value in ("999999999999999.02", "999999999999999.99"):
            report = self.observe(scope, value, 1)
            self.assertFalse(report["ready"])
            self.assertEqual(report["checks"]["price"], "mismatch")

    def test_changed_cent_invalidates_receipt_and_retry(self):
        scope = self.cli(0, "--snapshot")["price"]["scope"]
        report = self.observe(scope, "999999999999999.02", 1)
        (self.root / "previous.json").write_text(json.dumps(report), encoding="utf8")
        self.expected("999999999999999.02")
        self.assertEqual(self.cli(1, "--receipts", "receipt.json")["checks"]["price"], "stale")
        self.cli(2, "--snapshot", "--previous", "previous.json")

    def test_old_float_scope_and_integer_compatibility(self):
        def legacy(value):
            raw = json.dumps(value, sort_keys=True, separators=(",", ":"))
            return hashlib.sha256(raw.encode()).hexdigest()

        for token in ("999999999999999.01", "2"):
            self.expected(token)
            old_case = legacy(["price", "x", 0, json.loads(token)])
            old_scope = legacy([old_case, "v1", {}, "initial"])
            if token == "2":
                self.assertTrue(self.observe(old_scope, token, 0)["ready"])
            else:
                self.assertEqual(self.observe(old_scope, token, 1)["checks"]["price"], "stale")

    def test_type_and_decimal_boundaries(self):
        self.expected("1")
        scope = self.cli(0, "--snapshot")["price"]["scope"]
        for token in ("true", '"1"', "1.0"):
            self.assertEqual(self.observe(scope, token, 1)["checks"]["price"], "mismatch")
        for token in ("NaN", "Infinity", "1e999999999999999999999999"):
            self.expected(token)
            self.cli(2, "--snapshot")

    def test_nested_input_and_precision_are_bound(self):
        plan = gate.read(self.plan)

        def case(token):
            plan["price"]["input"] = [{"value": Decimal(token)}]
            return gate.snapshot(plan, self.root)["price"]["case"]

        with localcontext() as ctx:
            ctx.prec = 3
            self.assertEqual(case("-1.200"), case("-12e-1"))
            self.assertNotEqual(case("-1.00000000000000000000000000001"), case("-1"))
            self.assertNotEqual(case("0.0"), case("-0.0"))
            self.assertNotEqual(case("1e-1000000"), case("0.0"))
            self.assertEqual(case("1e1000000"), case("10e999999"))
        plan["price"]["input"] = [{"value": 0.1}]
        with self.assertRaisesRegex(ValueError, "Decimal"):
            gate.snapshot(plan, self.root)

    def test_nested_decimal_order_and_envelope(self):
        amount = Decimal("999999999999999.01")
        result = {"amount": [amount], "currency": "CNY"}
        reversed_keys = {"currency": "CNY", "amount": [Decimal("999999999999999.010")]}
        self.assertEqual(gate.digest(result), gate.digest(reversed_keys))
        self.assertNotEqual(gate.digest(result), gate.digest({**result, "amount": [str(amount)]}))
        self.assertNotEqual(gate.digest(result), gate.digest({**result, "amount": [float(amount)]}))
        self.plan.write_text(gate.canonical(result), encoding="utf8")
        self.assertEqual(gate.read(self.plan), result)


class FunctionWrapper(unittest.TestCase):
    header = "export function f(n: number): number {"

    def test_single_declaration_and_plain_body(self):
        body = "if (n) { return n / 2; } return 0;"
        for header in (self.header, self.header.removeprefix("export ")):
            proposal = header + "\n  " + body + "\n}"
            self.assertEqual(function_body(self.header, proposal, "ts"), (body, True))
        self.assertEqual(function_body(self.header, body, "ts"), (body, False))

    def test_reject_extra_declaration_or_incomplete_block(self):
        for edit in ("return 1; }\nfunction g() { return 2; }", "return 1; }\n{ return 2; }",
                     "if (n) { return 1; }", "return n; // }", "function g() {} return n; }"):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                function_body(self.header, self.header + edit, "ts")
        with self.assertRaises(ValueError):
            function_body(self.header, "function g() { return 2; }", "ts")
        with self.assertRaises(ValueError):
            function_body("export class A {", "export class A { x = 2; }", "ts")


if __name__ == "__main__":
    unittest.main()
