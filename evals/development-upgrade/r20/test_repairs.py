import ast
import inspect
import json
from pathlib import Path
import re
import unittest

import repairs


class RepairTests(unittest.TestCase):
    def test_reference_and_strict_types(self):
        for task, answer in repairs.REFERENCE.items():
            actual = repairs.grade(task, answer)
            expected = {f"{kind}.{name}" for kind in ("public", "hidden") for name in (*answer, task)}
            self.assertEqual(set(actual), expected)
            self.assertTrue(all(value is True for value in actual.values()))
        wrong_type = dict(repairs.REFERENCE["sync"], owner="1 if epoch == session else 0")
        self.assertFalse(repairs.grade("sync", wrong_type)["public.owner"])
        self.assertFalse(repairs.matches(((0, None),), ((False, None),)))

    def test_published_samples_and_callers_match_grader(self):
        for task, fields in repairs.REFERENCE.items():
            doc = (Path(__file__).parent / "cases" / f"{task}.md").read_text(encoding="utf-8")
            self.assertEqual(json.loads(doc.split("```json\n")[1].split("```")[0])["answer"], dict.fromkeys(fields, ""))
            for name in fields:
                self.assertIn(f"def {name}({', '.join(repairs.PARAMS[name].split())}):", doc)
            samples = [f"{name}{tuple(args)} -> {expected}" for name in (*fields, task)
                       for *args, expected in repairs.PUBLIC[name]]
            self.assertEqual(doc.split("```text\n")[1].split("```")[0].splitlines(), samples)

            # Normalize the trusted caller's dispatch to match the public Python snippet.
            source = inspect.getsource(repairs.CALLERS[task]).replace("(functions, ", "(")
            source = re.sub(r'functions\["(\w+)"\]', r'\1', source)
            published = doc.split("```python\n")[2].split("```")[0]
            self.assertEqual(ast.dump(ast.parse(published)), ast.dump(ast.parse(source)))

    def test_shortcuts_pass_public_but_fail_independent_checks(self):
        examples = {
            "sync": {"finish": "None if token == pending else pending"},
            "ledger": {"transfer": "None if after > before and budget is not None and after-before > budget else after-before"},
        }
        for task, shortcut in examples.items():
            results = repairs.grade(task, {**repairs.REFERENCE[task], **shortcut})
            self.assertTrue(all(passed for key, passed in results.items() if key.startswith("public.")))
            self.assertFalse(results[f"hidden.{next(iter(shortcut))}"])
            self.assertFalse(results[f"hidden.{task}"])

    def test_expressions_are_strict_and_short_circuit(self):
        choose = repairs.expression("paid", "net if 0 <= gross <= 5 and net is not None else -gross // +2")
        self.assertEqual(choose(0, 5, None), 0)
        self.assertEqual(choose(None, 5, None), -3)
        self.assertEqual(choose(7, 6, 0), -3)
        answer = dict(repairs.REFERENCE["ledger"], share="amount // total * count + min(count, amount % total)")
        scores = repairs.grade("ledger", answer)
        self.assertTrue(scores["public.share"])
        self.assertFalse(scores["hidden.share"])
        self.assertFalse(scores["hidden.ledger"])
        self.assertTrue(scores["hidden.cursor"])

    def test_large_state_cannot_propagate_between_events(self):
        answer = dict(repairs.REFERENCE["sync"], visible="9" * 200)
        results = repairs.grade("sync", answer)
        self.assertFalse(results["hidden.visible"])
        self.assertFalse(results["hidden.sync"])
        self.assertTrue(results["hidden.accept"])

    def test_invalid_answers_are_rejected_before_evaluation(self):
        ref = repairs.REFERENCE["sync"]
        for answer in ([], None, {}, dict(ref, extra="0"), {**ref, "owner": 1}):
            with self.assertRaises(ValueError):
                repairs.grade("sync", answer)
        for source in ("", "return True", "a || b", "int(mine)", "True or mine.pop()", "None is token",
                       "True if final else x", "token.real", "2 ** 4", "0.5", "[]", "False # comment",
                       "min(*pending)", "min(token)", "max(a=1, b=2)", "1\n", "1" * 501, "1+" * 50 + "1"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                repairs.grade("sync", dict(ref, finish=source))


if __name__ == "__main__":
    unittest.main()
