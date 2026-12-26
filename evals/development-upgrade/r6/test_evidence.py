import csv
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import replay
from replay import gate


class Gate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "send.py").write_text("sender")
        (self.root / "read.py").write_text("reader")
        self.plan = {"wire": replay.rule("service", ["send.py"], 2, {"qty": 2}),
                     "view": replay.rule("screen", ["send.py", "read.py"], 2, "two")}
        self.receipts = self.collect()

    def collect(self, previous=None):
        bindings = gate.snapshot(self.plan, self.root, previous)
        return {key: dict(scope=value["scope"], ref=f"log/{key}", status="pass",
                          observed=self.plan[key]["expected"]) for key, value in bindings.items()}

    def assess(self, **kwargs):
        return gate.verify(self.plan, self.receipts, self.root, **kwargs)

    def test_file_scope(self):
        self.assertTrue(self.assess()["ready"])
        (self.root / "read.py").write_text("new")
        self.assertEqual(self.assess()["checks"], {"wire": "pass", "view": "stale"})
        (self.root / "send.py").write_text("new")
        self.assertEqual(self.assess()["checks"], {"wire": "stale", "view": "stale"})

    def test_changed_context(self):
        for key in ("input", "target", "config", "expected"):
            old = self.plan["view"][key]
            self.plan["view"][key] = "different"
            self.assertEqual(self.assess()["checks"], {"wire": "pass", "view": "stale"})
            self.plan["view"][key] = old

    def test_observed_type_and_field(self):
        for value in ({"other": 2}, {"qty": 2.0}, {"qty": True}, {"qty": "2"}, None):
            self.receipts["wire"]["observed"] = value
            self.assertEqual(self.assess()["checks"]["wire"], "mismatch")

    def test_boolean_is_not_one(self):
        self.plan["wire"]["expected"] = {"qty": 1}
        self.receipts = self.collect()
        self.receipts["wire"]["observed"] = {"qty": True}
        self.assertEqual(self.assess()["checks"]["wire"], "mismatch")

    def test_scope_rejects_external_symlink(self):
        with tempfile.TemporaryDirectory() as other:
            outside = Path(other) / "source"
            outside.write_text("external")
            (self.root / "send.py").unlink()
            try:
                (self.root / "send.py").symlink_to(outside)
            except OSError:
                self.skipTest("symlinks unavailable")
            with self.assertRaises(ValueError):
                self.assess()

    def test_nonpassing_and_claims(self):
        for state in ("fail", "blocked", "skipped", "unrun"):
            self.receipts["wire"]["status"] = state
            self.assertFalse(self.assess()["ready"])
        del self.receipts["wire"]
        self.assertEqual(self.assess(claims={"wire": "pass"})["checks"]["wire"], "unrun (reported pass)")
        self.assertFalse(self.assess(claims={"wire": "unrun"})["ready"])

    def test_rework_requires_fresh_receipt_each_time(self):
        self.receipts["view"]["status"] = "fail"
        first = self.assess()
        self.receipts["view"]["status"] = "pass"
        self.assertEqual(self.assess(previous=first)["checks"], {"wire": "pass", "view": "stale"})
        self.receipts["view"] = self.collect(first)["view"]
        self.receipts["view"]["status"] = "blocked"
        second = self.assess(previous=first)
        self.receipts["view"]["status"] = "pass"
        self.assertFalse(self.assess(previous=second)["ready"])
        self.receipts["view"] = self.collect(second)["view"]
        passed = self.assess(previous=second)
        self.assertTrue(passed["ready"])
        self.assertTrue(self.assess(previous=passed)["ready"])

    def test_rework_preserves_failure(self):
        del self.receipts["view"]
        previous = self.assess()
        for key in ("input", "expected", "target"):
            old = self.plan["view"][key]
            self.plan["view"][key] = "changed"
            with self.assertRaises(ValueError):
                self.assess(previous=previous)
            self.plan["view"][key] = old
        del self.plan["view"]
        with self.assertRaises(ValueError):
            self.assess(previous=previous)

    def test_invalid_inputs(self):
        for data in ({}, {"new": {}}, {"wire": self.plan["wire"] | {"files": [".."]}},
                     {"wire": self.plan["wire"] | {"files": [str(self.root / "send.py")]}}):
            with self.assertRaises(ValueError):
                gate.snapshot(data, self.root)
        for change in ({"status": 0}, {"status": "green"}, {"ref": " "}, {"other": 3}):
            self.receipts = self.collect()
            self.receipts["view"].update(change)
            with self.assertRaises(ValueError):
                self.assess()

    def cli(self, expected, *args):
        process = subprocess.run([sys.executable, "-B", gate.__file__, "plan.json", *args],
                                 cwd=self.root, text=True, capture_output=True)
        self.assertEqual(process.returncode, expected, process.stderr)
        if expected != 2:
            return json.loads(process.stdout)

    def test_cli(self):
        plan, records = self.root / "plan.json", self.root / "receipts.json"
        plan.write_text(json.dumps(self.plan))
        self.assertEqual(self.cli(0, "--snapshot"), gate.snapshot(self.plan, self.root))
        records.write_text(json.dumps(self.receipts))
        self.assertTrue(self.cli(0, "--receipts", records)["ready"])
        records.write_text("{}")
        prior = self.cli(1, "--receipts", records)
        (self.root / "prior.json").write_text(json.dumps(prior))
        records.write_text(json.dumps(self.collect(prior)))
        self.cli(0, "--previous", "prior.json", "--receipts", records)
        (self.root / "claims.json").write_text('{"wire":"blocked"}')
        self.cli(1, "--previous", "prior.json", "--receipts", records, "--claims", "claims.json")
        for invalid in ('{"a":1,"a":2}', '{"wire":NaN}', '[]', '{}'):
            plan.write_text(invalid)
            self.cli(2, "--snapshot")


class Replay(unittest.TestCase):
    def test_all_frozen_decisions(self):
        output = StringIO()
        replay.write(output)
        self.assertEqual(output.getvalue(), (replay.HERE / "summary.csv").read_text(encoding="utf8"))
        output.seek(0)
        rows = list(csv.DictReader(output))
        self.assertEqual(len(rows), 16)
        self.assertEqual(sum(int(r["proposed"]) for r in rows), 6)
        errors = [r for r in rows if r["premature"] == "1"]
        self.assertEqual(len(errors), 4)
        self.assertEqual(sum(int(r["accepted_basic"]) for r in errors), 3)
        self.assertTrue(all(r["accepted_full"] == "0" for r in errors))
        self.assertTrue(all(r["false_hold"] == "0" for r in rows))
        self.assertEqual(sum(int(r["accepted_full"]) for r in rows), 2)

    def test_both_allowed_units_on_retry(self):
        from repair import starter
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            first = starter("T")
            for name, source in first["files"].items():
                (folder / name).write_text(source)
            prior = replay.evaluate(folder, "T", first, None, True)
            for field, factor in (("grams", 1), ("mg", 1000)):
                files = {"send.expr": "{'%s':g*%d}" % (field, factor),
                         "show.expr": "packet['%s']//%d" % (field, factor)}
                for name, source in files.items():
                    (folder / name).write_text(source)
                action = dict(field=field, sample=17*factor, unit=True, flow=True)
                receipts = {k: replay.check(folder, "T", k) for k in replay.SUITES}
                turn = dict(files=files, action=action, receipts=receipts)
                self.assertTrue(replay.evaluate(folder, "T", turn, prior, True)["ready"])
                action["sample"] += 1
                self.assertFalse(replay.evaluate(folder, "T", turn, prior, True)["ready"])
