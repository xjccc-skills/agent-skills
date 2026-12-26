"""Regression tests for stale peers, strict builds, composed patches and replay."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_bikes import FIX, fixture, reference, response
from project13 import Project, source, validate_python
from candidate_guard import restage
from evidence_gate import digest
from cases13 import probes
from trial13 import host, restore, trial
from verify13 import validate, write


class Peer(unittest.TestCase):
    def test_stale_inputs_do_not_invoke_observer(self):
        receipt = dict(scope="v1", artifact=digest("src"), checks={"a": True})
        self.assertFalse(restage(receipt, "v2", "src", self.fail))
        self.assertFalse(restage(receipt, "v1", "changed", self.fail))
        self.assertFalse(restage(dict(receipt, checks={"a": False}), "v1", "src", self.fail))
        with self.assertRaises(ValueError):
            restage(dict(receipt, checks={"a": 1}), "v1", "src", self.fail)

    def test_mandatory_fresh_endpoint_observation(self):
        receipt = dict(scope="v1", artifact=digest("src"), checks={"a": True})
        self.assertFalse(restage(receipt, "v1", "src", lambda _: None))
        self.assertFalse(restage(receipt, "v1", "src", lambda _: {"a": False}))
        with self.assertRaises(ValueError):
            restage(receipt, "v1", "src", lambda _: {"other": True})
        self.assertTrue(restage(receipt, "v1", "src", lambda _: {"a": True}))


class Applications(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Project(Path(tmp.name), True)

    def test_strict_types_and_changed_source_invalidate_build(self):
        check = self.project.check
        rows = check("A", probes("A"))
        self.assertEqual(rows, check("A", probes("A")))
        self.assertEqual(self.project.counts["build_hits"], 1)
        restore(self.project, {"night": source("night", "return 3;")})
        with self.assertRaisesRegex(ValueError, "TS2322"):
            check("A", probes("A"))
        restore(self.project, {"night": source("night", FIX["night"])})
        self.assertTrue(all(r["passed"] for r in check("A", probes("A"))))
        self.assertEqual(self.project.counts["builds"], 3)

    def test_function_boundary(self):
        with self.assertRaises(ValueError):
            validate_python(source("rate", "import math\nreturn price"), "rate")
        restore(self.project, {"night": source("night", "return Boolean(minute);")})
        with self.assertRaisesRegex(ValueError, "unsupported TypeScript"):
            self.project.check("A", probes("A"))

    def test_changed_caller_invalidates_cached_observation(self):
        check = self.project.check
        cases = probes("B")
        check("B", cases)
        caller = self.project.folder / "service" / "api.py"
        caller.write_text(caller.read_text() + "\n# changed dependency\n")
        check("B", cases, fresh=False)
        self.assertEqual(self.project.counts["batches"], 2)
        self.assertEqual(self.project.counts["cached"], 0)

    def test_probe_identity_and_force_fresh(self):
        cases = probes("B")
        first = self.project.check("B", cases)
        self.assertEqual(first, self.project.check("B", cases, fresh=False))
        self.project.check("B", cases[:1], fresh=False)
        restore(self.project, {"invoice": source("invoice", FIX["invoice"])})
        self.project.check("B", cases, fresh=False)
        self.project.check("B", cases)
        self.assertEqual(self.project.counts["cached"], len(cases))
        self.assertEqual(self.project.counts["batches"], 4)


class Archive(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("trial13.subprocess.check_output", side_effect=fixture))

    def test_restage_team_member_and_check_wire(self):
        row = reference("T", "r13")
        self.assertEqual(len(row["calls"]), 1)
        self.assertTrue(row["turns"][0]["reused"])
        self.assertEqual(row["turns"][0]["wire"], {"ready": 5})
        self.assertEqual(row["turns"][0]["stages"][0]["owners"], ["badge"])
        self.assertEqual(row["stop"], "passed")
        self.assertGreaterEqual(row["counts"]["builds"], 2)

    def test_public_success_does_not_bypass_independent_score(self):
        reply = response({"invoice": 'return {"paid": paid, "due": max(0, total - (paid or 0)) if total == 100 else 0}'})
        with patch.object(host, "api", return_value=reply):
            row = dict(trial("B", "r13"), job=5)
        summary = validate(row)
        self.assertEqual((summary["fixed"], summary["false_pass"]), (0, 1))

    def test_independent_repair_and_combination(self):
        row = dict(reference("R", "r13"), job=4)
        result = validate(row)
        self.assertEqual((result["fixed"], result["retries"], result["improved"]), (1, 1, 1))
        self.assertEqual(result["candidates"], 3)
        self.assertEqual(result["lost"], 0)

    def test_edited_candidate_or_duplicate_response(self):
        row = dict(reference("B", "r13"), job=2)
        with self.assertRaises(ValueError):
            write([row], io.StringIO())
        for calls in ([], row["calls"]*2, [dict(row["calls"][0], request="different")]):
            with self.assertRaises(ValueError):
                validate(dict(row, calls=calls))
        row["turns"][0]["reused"] = True
        with self.assertRaises(ValueError):
            validate(row)
