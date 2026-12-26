"""Offline contract, routing and replay regressions. No model or historical blobs."""
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cases9 import FIELDS, HERE, TASKS, observe, plan
from repair_loop import contrasts
from trial9 import feedback, host, trial
from verify9 import validate, write

FIXES = {
    "A": ["15 <= m <= 45"],
    "B": ["{'points': p, 'eligible': member and p is not None and p >= 30}"],
    "C": ["{'春':'ok','夏':'unknown','秋':'cut','冬':'ok'}"],
    "D": ["pending if armed and errors == 0 and pending is not None else stored if stored is not None else 50"],
    "T": ["{'centimeters': m * 100}", "packet['centimeters'] // 100"],
    "H": ["mark if done and seq > 10 and mark is not None else base if base is not None else -1"],
}


def rule(x, wanted, **overrides):
    return dict(dict(target="restore", config="v1", files=["rule"], input=x, expected=wanted), **overrides)


class Contrasts(unittest.TestCase):
    def test_recovery_control_uses_a_case_outside_failures(self):
        rules = plan("H")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "resume.expr").write_text(TASKS["H"][1]["resume.expr"])
            failures = {}
            for key, spec in rules.items():
                _, actual, _ = observe(folder, "H", key, spec["input"])
                if actual != spec["expected"]:
                    failures[key] = dict(input=spec["input"], actual=actual,
                                         expected=spec["expected"], state="mismatch")
        self.assertNotIn("27", feedback("H", rules, failures, "r8"))
        result = contrasts(rules, failures, fields=FIELDS["H"])["resume"]
        self.assertEqual(result["field"], "done")
        self.assertIn(result["failed"], failures)
        self.assertNotIn(result["reference"], failures)
        self.assertEqual([rules[result[k]]["expected"] for k in ("failed", "reference")], [0, 27])
        self.assertIn("done=true 应为27", feedback("H", rules, failures, "r9"))

    def test_types_priority_and_scope(self):
        rules = {"a": rule({"x": False, "y": 2}, 0),
                 "b": rule({"x": 0, "y": 2}, False),
                 "c": rule({"x": False, "y": 3}, 1)}
        defects = {"a": {}}
        original = deepcopy(rules)
        for fields, ref in [(["x", "y"], "b"), (["y", "x"], "c")]:
            self.assertEqual(contrasts(rules, defects, fields=fields)["restore"]["reference"], ref)
        self.assertEqual(rules, original)
        for patch_data in (dict(target="other"), dict(config="v2"), dict(files=["different"]),
                           dict(input={"x": 0, "y": 3}), dict(input={"x": 0}), dict(expected=0)):
            changed = dict(rules["b"], **patch_data)
            self.assertFalse(contrasts({"a": rules["a"], "b": changed}, defects, fields=["x"]))

    def test_no_synthetic_evidence_or_unrelated_fields(self):
        rules = {"one": rule(0, 4), "two": rule(1, 9)}
        self.assertEqual(contrasts(rules, {"one": {}}, fields=["x"]), {})
        for fields in ("x", ["x", "x"], [0], [""]):
            with self.assertRaises(ValueError):
                contrasts(rules, {}, fields=fields)
        with self.assertRaises(ValueError):
            contrasts(rules, {"unknown": {}}, fields=[])


def answer(text):
    return dict(model=host.MODEL, done_reason="stop", done=True, prompt_eval_count=30, eval_count=10,
                prompt_eval_duration=1000, eval_duration=500, message={"content": host.encode({"write": text})})


class Repairs(unittest.TestCase):
    def setUp(self):
        git = patch("trial9.subprocess.check_output", return_value=b"fixture")
        git.start()
        self.addCleanup(git.stop)

    def simulate(self, task, arm, answers):
        with patch.object(host, "api", side_effect=list(map(answer, answers))):
            return dict(trial(task, arm), job=77)

    def test_all_targets_and_both_arms(self):
        for task, fixes in FIXES.items():
            for arm in ("r8", "r9"):
                with self.subTest(task=task, arm=arm):
                    result = validate(self.simulate(task, arm, fixes))
                    self.assertNotEqual(result["initial"], "111")
                    self.assertEqual(result["final"], "111")
                    self.assertEqual(result["fixed"], 1)
                    self.assertEqual(result["tokens"], 40 * len(fixes))
                    self.assertEqual(result["tests"], 2 * len(plan(task)))

    def test_prior_broken_recovery_remains_blocked(self):
        rows = [json.loads(s) for s in (HERE.parent / "r8/results.jsonl").read_text().splitlines()]
        row, = (r for r in rows if r["task"] == "D" and r["arm"] == "r8")
        attempts = [v["resume.expr"] for v in row["versions"]]
        result = validate(self.simulate("H", "r9", attempts))
        self.assertEqual((result["missed"], result["fixed"]), (3, 0))

    def test_second_attempt_preserves_successful_endpoint(self):
        wire, reader = FIXES["T"]
        row = self.simulate("T", "r9", [wire, "packet['centimeters']", reader])
        result = validate(row)
        self.assertEqual((result["first"], result["final"], result["calls"]), ("100", "111", 3))
        self.assertEqual(row["versions"][0]["send.expr"], row["versions"][1]["send.expr"])

    def test_unchanged_and_corrupt_archives(self):
        row = self.simulate("A", "r9", [TASKS["A"][1]["window.expr"]])
        result = validate(row)
        self.assertEqual((result["stopped"], result["rounds"], result["fixed"]), (1, 1, 0))
        for name in ("calls", "versions", "checks"):
            invalid = deepcopy(row)
            invalid[name].pop()
            with self.assertRaises(ValueError):
                validate(invalid)
        with self.assertRaises(ValueError):
            write([row, row], io.StringIO())
        row["calls"][0]["response"]["prompt_eval_duration"] = False
        with self.assertRaises(ValueError):
            validate(row)
