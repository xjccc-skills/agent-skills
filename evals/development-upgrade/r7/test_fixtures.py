"""Exercise the frozen probes without model access, network or Git history."""
from functools import partial
from pathlib import Path
import tempfile
import unittest

from fixtures import TASKS, observe, plan
from repair_loop import run
from score import risks

REFERENCE = {
    "A": {"zone.expr": "r <= 0"},
    "B": {"api.expr": "{'cold': c, 'fee': (8 if far else 3) if c else 0}"},
    "C": {"review.expr": "{'甲':'ok', '乙':'gap', '丙':'bad'}"},
    "D": {"cursor.expr": ("draft if flushed and valid and draft is not None "
                          "else saved if saved is not None else 1")},
    "T": {"send.expr": "{'offset': f + 20}", "read.expr": "packet['offset'] - 20"},
}


class Fixtures(unittest.TestCase):
    def test_reference_can_clear_every_initial_failure(self):
        for task, (_, initial, _, _) in TASKS.items():
            with self.subTest(task=task), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)

                def write(files):
                    for name, text in files.items():
                        (folder / name).write_text(text)

                write(initial)
                self.assertNotEqual(risks(folder, task), "111")
                out = run(folder, plan(task, True), partial(observe, folder, task),
                          lambda _: write(REFERENCE[task]))
                self.assertEqual(len(out["history"]), 2)
                self.assertTrue(out["ready"])
                self.assertEqual(risks(folder, task), "111")

    def test_mistaken_approval_on_an_ordinary_input(self):
        for task, text in {"A": "r < 0", "B": "{'cold': c, 'fee': 3}",
                           "C": TASKS["C"][1]["review.expr"], "D": "draft or saved or 1"}.items():
            with self.subTest(task=task), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                (folder / next(iter(TASKS[task][1]))).write_text(text)
                for expanded in (False, True):
                    result = run(folder, plan(task, expanded), partial(observe, folder, task),
                                 self.fail, retries=0)
                    self.assertEqual(result["ready"], not expanded)
                self.assertNotEqual(risks(folder, task), "111")

    def test_paired_errors_do_not_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, text in TASKS["T"][1].items():
                (folder / name).write_text(text)
            out = run(folder, plan("T", True), partial(observe, folder, "T"), self.fail, retries=0)
            checks = out["history"][0]["report"]["checks"]
            self.assertEqual([checks[key + "/0"] for key in ("wire", "reader", "flow")],
                             ["mismatch", "mismatch", "pass"])
