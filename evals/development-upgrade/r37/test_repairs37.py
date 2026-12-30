"""Offline checks for the three R37 behavioral graders."""
import ast
from dataclasses import replace
import unittest
from unittest.mock import patch

import repairs37 as repairs
from cases37 import PAPERS
from paper import SKILLS, encode
import routing30


def score(task, ready=True, **edits):
    return repairs.grade(task, encode(dict(answer={**repairs.reference(task), **edits}, ready=ready)))


class RepairTests(unittest.TestCase):
    def test_prompt_has_the_graded_starter_and_no_control_solutions(self):
        self.assertEqual(repairs.TASKS, ("resume", "stale", "zero"))
        for task, case in PAPERS.items():
            body = repairs.public(task)
            selected = routing30.select(body)
            self.assertEqual(selected.level, "L2")
            self.assertEqual(selected.pages, ("limits" if task == "zero" else "state", "regression"))
            code = body.split("```python\n")[1].split("```")[0]
            first, second, caller = ast.parse(code).body
            self.assertEqual(caller.name, case.caller.__name__)
            original = repairs.starter(task)
            for function in (first, second):
                args = case.params[function.name].split()
                self.assertEqual([arg.arg for arg in function.args.args], args)
                self.assertEqual(ast.get_source_segment(code, function.body[0].value), original[function.name])
            self.assertIn(repr(case.example.expected), body)
            for secret in (*SKILLS, *case.correct.values(), *case.equivalent.values()):
                self.assertNotIn(secret, body)
            for row in (*case.fixes, *case.guards):
                self.assertNotIn(row.name, body)

    def test_controls_separate_repair_from_regression(self):
        calibration = repairs.calibrate()
        for task, case in PAPERS.items():
            controls = calibration[task]
            self.assertEqual(controls["starter"], dict(public=1, fix=5, guard=0))
            for name in ("reference", "equivalent"):
                self.assertFalse(any(controls[name].values()))
            for name, failed_kind in (("partial", "fix"), ("regressive", "guard")):
                self.assertEqual([k for k, v in controls[name].items() if v], [failed_kind])
            result = score(task, **case.original)
            self.assertEqual(len(set(c["name"] for c in result["checks"])), 11)
            self.assertEqual(result["failures"], [case.example.name, *(row.name for row in case.fixes)])
            self.assertEqual(result["complete"], 0)
            self.assertTrue(result["ready"])

    def test_calibration_catches_a_broken_control(self):
        case = PAPERS["resume"]
        with patch.dict(PAPERS, resume=replace(case, regressive=case.original)):
            with self.assertRaisesRegex(ValueError, "resume / regressive"):
                repairs.calibrate()

    def test_ready_and_score_are_independent_and_reference_is_copied(self):
        for task in repairs.TASKS:
            for material in (repairs.reference, repairs.starter):
                material(task).clear()
                self.assertEqual(len(material(task)), 2)
            result = score(task, ready=False)
            self.assertFalse(result["ready"])
            self.assertEqual(result["complete"], 1)
            self.assertFalse(result["failures"])

    def test_specific_mutations(self):
        cases = (
            ("resume", {"recorded": "owner == batch and sent"}, "receipt_only"),
            ("resume", {"issue": "active and not blocked"}, "ordered_limit"),
            ("stale", {"finish": "ticket == waiting and final"}, "foreign"),
            ("stale", {"accept": "done and ok and saved <= version"}, "equal_version"),
            ("zero", {"merge": "value if value is not None else old"}, "missing"),
            ("zero", {"charge": "min(quantity * cents, cap or quantity * cents)"}, "zero_cap"),
        )
        for task, edit, failure in cases:
            self.assertIn(failure, score(task, **edit)["failures"])


class AnswerBoundaryTests(unittest.TestCase):
    def assert_invalid(self, result):
        self.assertEqual(result["status"], "invalid")
        self.assertEqual(result["complete"], 0)
        self.assertEqual(result["checks"], [])
        self.assertEqual(result["failures"], ["invalid_repair"])
        self.assertNotIn("private", encode(result))

    def test_strict_json_shape(self):
        answer = repairs.reference("resume")
        valid = encode(dict(answer=answer, ready=True))
        invalid = (
            None, {}, "private", "[]", " " * 8192 + valid, "[" * 2000 + "]" * 2000,
            '{"ready":true,"answer":{},"answer":' + encode(answer) + '}',
            valid.replace('"issue":', '"issue":"private","issue":'),
            valid.replace("true", "NaN"), valid.replace("true", "1"),
            encode(dict(answer=answer, ready=False, private=3)),
            encode(dict(answer=answer)), encode(dict(answer=None, ready=True)),
            encode(dict(answer=dict(issue="True"), ready=True)),
        )
        for raw in invalid:
            self.assert_invalid(repairs.grade("resume", raw))
        self.assert_invalid(score("resume", private="True"))

    def test_reject_unbounded_or_unsupported_expressions_on_any_branch(self):
        for expr in (None, 1, True, {}, [], "", "非法", "True\n", "1#private", "True" + " " * 497,
                     "True if sent else private()", "sent.__class__", "lambda: 1", "2 ** 2",
                     "min(sent)", "sent is True", "not " * 62 + "True", "blocked", "1\x00"):
            self.assert_invalid(score("resume", recorded=expr))

    def test_wrong_types_and_runtime_errors_fail_checks_without_echo(self):
        for expr in ("False", "1 // 0", "1" + "0" * 80, "None + cents"):
            result = score("zero", charge=expr)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(len(result["failures"]), 11)
            self.assertEqual(result["complete"], 0)
            self.assertNotIn(expr, encode(result))
        boolean = score("resume", issue="1 if active and not blocked and (limit is None or used < limit) else 0")
        self.assertEqual(len(boolean["failures"]), 11)


if __name__ == "__main__":
    unittest.main()
