"""End-to-end fixture and archive checks without inference, historical blobs or network."""
from copy import deepcopy
import io
import unittest
from unittest.mock import patch

from cases8 import TASKS, plan, compute
from repair_loop import examples
from trial8 import feedback, host, trial
from verify8 import validate, write

FIXES = {
    "A": ["{'work': d <= 5, 'late': h >= 20}"],
    "B": ["{'seats': seats, 'state': 'off' if closed else 'wait' if seats is None else 'full' if seats == 0 else 'open'}"],
    "C": ["{'松':'yes','竹':'gap','梅':'no','兰':'yes'}"],
    "D": ["mark if done and seq > 10 and mark is not None else base if base is not None else -1"],
    "T": ["{'deciC': c * 10}", "packet['deciC'] // 10"],
}


def response(text):
    return dict(model=host.MODEL, done_reason="stop", done=True, prompt_eval_count=20,
                eval_count=8, message={"content": host.encode({"write": text})})


class Trials(unittest.TestCase):
    def setUp(self):
        git = patch("trial8.subprocess.check_output", return_value=b"fixture")
        git.start()
        self.addCleanup(git.stop)

    def simulate(self, task, arm, answers):
        with patch.object(host, "api", side_effect=list(map(response, answers))):
            return dict(trial(task, arm), job=71)

    def test_positive_controls_and_reader_ownership(self):
        for task, fixes in FIXES.items():
            for arm in ("r7", "r8"):
                with self.subTest(task=task, arm=arm):
                    answers = fixes[:1] if arm == "r8" else fixes
                    row = self.simulate(task, arm, answers)
                    summary = validate(row)
                    self.assertEqual(summary["calls"], len(answers))
                    self.assertEqual(summary["tokens"], len(answers) * 28)
                    self.assertEqual(summary["fixed"], 1)
                    self.assertEqual(summary["final"], "111")
                    self.assertNotEqual(summary["initial"], "111")

    def test_reader_regression_detected_and_repaired(self):
        good, read = FIXES["T"]
        row = self.simulate("T", "r7", [good, "packet['deciC']", good, read])
        result = validate(row)
        self.assertEqual((result["initial"], result["first"], result["final"]), ("010", "100", "111"))
        self.assertEqual(row["checks"][1]["flow/0"], "mismatch")

    def test_independent_checks_need_joint_holdout(self):
        # An implementation can violate declared independence. Keep the private joint case.
        impl = "{'work': d <= 5 and h < 20 if d == 5 else d <= 5, 'late': h >= 20}"
        result = validate(self.simulate("A", "r8", [impl]))
        self.assertEqual((result["false_pass"], result["fixed"]), (1, 0))
        self.assertEqual(result["final"], "110")
        joint = {"d": 5, "h": 20}
        cases = examples(TASKS["A"][2], independent=True, incidents=[joint])
        self.assertEqual(len(cases), 8)
        self.assertIn(joint, cases)
        self.assertNotEqual(compute(impl, **joint), {"work": True, "late": True})

    def test_repeated_failure_retained_and_archive_tampering_detected(self):
        old = TASKS["D"][1]["resume.expr"]
        row = self.simulate("D", "r8", [old])
        summary = validate(row)
        self.assertEqual((summary["rounds"], summary["stopped"], summary["fixed"]), (1, 1, 0))
        self.assertEqual(validate(self.simulate("D", "r7", [old, old]))["rounds"], 2)
        for key in ("calls", "checks", "versions"):
            damaged = deepcopy(row)
            damaged[key].pop()
            with self.assertRaises(ValueError):
                validate(damaged)
        with self.assertRaises(ValueError):
            write([row, row], io.StringIO())

    def test_diagnostic_names_the_wrong_field(self):
        defect = dict(input={"d": 5, "h": 12}, expected={"work": True, "late": False},
                      actual={"work": False, "late": False}, state="mismatch")
        self.assertIn("核对字段 work", feedback(plan("A", "r8"), {"hours/1": defect}, "r8"))
