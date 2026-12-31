"""Host policy regressions. Never invoke a model or require historical Git objects."""
from pathlib import Path
import tempfile
import unittest

from cases8 import plan
from repair_loop import examples, focus, run


class Routing(unittest.TestCase):
    def test_sparse_requires_explicit_independence_and_retains_incidents(self):
        axes = {"x": [0, None, False], "y": [1, 2]}
        self.assertEqual(len(examples(axes)), 6)
        result = examples(axes, independent=True, incidents=[{"x": None, "y": 2}])
        self.assertEqual(len(result), 5)
        self.assertEqual(result[0], {"x": None, "y": 2})
        self.assertIs(result[3]["x"], False)
        with self.assertRaises(ValueError):
            examples(axes, independent="false")
        with self.assertRaises(ValueError):
            examples(axes, independent=True, limit=3)
        with self.assertRaises(ValueError):
            examples(axes, independent=True, incidents=[result[0]], limit=4)

    def test_only_independent_case_is_reduced(self):
        self.assertEqual([len(plan("A", a)) for a in ("r7", "r8")], [16, 7])
        for task in "BCDT":
            self.assertEqual(plan(task, "r7"), plan(task, "r8"))

    def test_feedback_separates_targets_types_and_only_one_input_change(self):
        rules = {k: {"target": "sender" if k != "e" else "reader"} for k in "abcde"}
        data = [({"x": 0, "y": 0}, False), ({"x": 1, "y": 1}, 1),
                ({"x": 1, "y": 0}, False), ({"x": False, "y": 0}, 0), (17, 17)]
        errors = {k: dict(input=x, expected=y) for k, (x, y) in zip("abcde", data)}
        out = focus(rules, errors)
        self.assertEqual(out, {"sender": [errors["a"], errors["d"]], "reader": [errors["e"]]})
        out["sender"][0]["input"]["x"] = 42
        self.assertEqual(errors["a"]["input"]["x"], 0)

    def exercise(self, observations, edit, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / "value"
            file.write_text("before")
            rules = {"value": dict(target="screen", input={}, expected=4, files=["value"], config="v1")}
            values = iter(observations)
            return run(root, rules, lambda *_: ("pass", next(values), "log"),
                       lambda _: edit(file), retries=2, **kwargs)

    def test_noop_retested_then_held(self):
        result = self.exercise([3, 3], lambda _: True, stop_unchanged=True)
        self.assertEqual(result["stopped"], "unchanged")
        self.assertEqual(len(result["history"]), 2)
        self.assertFalse(result["ready"])
        self.assertNotEqual(result["history"][0]["receipts"], result["history"][1]["receipts"])

    def test_changed_file_or_failure_preserves_retry(self):
        for values, edit in [([2, 3, 4], lambda _: None), ([2, 2, 4], lambda p: p.write_text("new"))]:
            outcome = self.exercise(values, edit, stop_unchanged=True)
            self.assertTrue(outcome["ready"])
            self.assertEqual(len(outcome["history"]), 3)

    def test_default_remains_compatible(self):
        self.assertTrue(self.exercise([3, 3, 4], lambda _: None)["ready"])
        with self.assertRaises(ValueError):
            self.exercise([4], lambda _: None, stop_unchanged=1)
