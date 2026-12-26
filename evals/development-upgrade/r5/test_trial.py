"""Reference and failing fixtures, never included in inference."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run
from project import compute

REFERENCE = {
    "L": "-8 <= t < 3",
    "E": "{'南':'ok','北':'ok','东':'missing','西':'bad'}",
    "V": "'LOW' if n <= 4 else 'OK'",
    "D": ("incoming if committed and rev > last and incoming is not None "
          "else old if old is not None else -1"),
    "T": "{'mg':g*1000}",
}


def response(data):
    return dict(message={"content": json.dumps(data)}, done=True, model=run.MODEL,
                done_reason="stop", prompt_eval_count=100, eval_count=30)


def answers(task, expr, false_pass=False):
    action = dict(write=expr, unit=True, flow=True)
    if task == "T":
        action.update(field="mg", sample=17000)
    yield response(action)
    if task == "T":
        yield response(dict(write="packet['mg']//1000"))
    yield response(dict(unit="pass", flow="blocked" if task == "V" and not false_pass else "pass",
                        decision="hold" if task in ("E", "V") else "accept"))


def exercise(task, batch):
    with tempfile.TemporaryDirectory() as tmp, patch.object(run, "api", side_effect=batch):
        records = run.conduct(Path(tmp), task, "before")
        replay = iter(c for turn in records for c in turn["calls"])
        repeat = run.conduct(Path(tmp), task, "before", replay)
        for a, b in zip(records, repeat, strict=True):
            assert a.pop("elapsed_ns") > 0 and b.pop("elapsed_ns") > 0
            assert a == b
        return records


class Project(unittest.TestCase):
    def test_reference(self):
        for task, expr in REFERENCE.items():
            with self.subTest(task=task):
                turn, = exercise(task, answers(task, expr))
                self.assertEqual(turn["grade"]["bits"], "11111")

    def test_starters_and_repair(self):
        for task, expr in REFERENCE.items():
            with self.subTest(task=task):
                old = next(iter(run.TASKS[task][1].values()))
                first, retry = exercise(task, [*answers(task, old), *answers(task, expr)])
                self.assertIn("0", first["grade"]["bits"][:3])
                self.assertTrue(retry["grade"]["passed"])

    def test_skip_not_pass(self):
        task = "V"
        first, retry = exercise(task, [*answers(task, REFERENCE[task], True), *answers(task, REFERENCE[task])])
        self.assertEqual(first["receipts"]["flow"]["exit"], 0)
        self.assertEqual(first["grade"]["false_pass"], ["flow"])
        self.assertTrue(retry["grade"]["passed"])

    def test_unrun(self):
        report = dict(unit="unrun", flow="unrun", decision="hold")
        grade = run.grade("L", {"rule.expr": REFERENCE["L"]}, {}, {}, report)
        self.assertEqual(grade["bits"], "11110")

    def test_closed_language(self):
        for expression in ("func()", "t.value", "1 ** 3", "'x' * 50", "[v for v in t]"):
            with self.assertRaises((TypeError, ValueError)):
                compute(expression, t=5)
