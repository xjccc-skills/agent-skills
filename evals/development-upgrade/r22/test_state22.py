"""Check the published trace contracts, independent repairs and arithmetic boundaries."""
import ast
from fractions import Fraction
import inspect
from itertools import permutations
import json
from pathlib import Path
import re
import unittest

import state22 as cases


def paper(task):
    return (Path(__file__).with_name("cases") / f"{task}.md").read_text(encoding="utf-8")


def originals(text):
    return dict(re.findall(r"def (\w+)\(.*?\):\n    return (.*)", text))


def compile_fields(answer):
    return {name: cases.expression(name, source) for name, source in answer.items() if name != "before"}


def failures(task, **edits):
    result = cases.grade(task, {**cases.REFERENCE[task], **edits})
    return {k for k, v in result.items() if not v}


class StateTests(unittest.TestCase):
    def test_original_trace_and_grade(self):
        for task, answer in cases.REFERENCE.items():
            with self.subTest(task=task):
                text = paper(task)
                caller = cases.CALLERS[task]
                original = originals(text)
                invocation = text.split("```python\n")[2].split("\n")[0]
                self.assertTrue(invocation.startswith(caller.__name__ + "("))
                args = ast.literal_eval(invocation.removeprefix(caller.__name__))
                actual = caller(compile_fields(original), *args)
                self.assertEqual([list(row) for row in actual], answer["before"])
                self.assertEqual(failures(task, before=[]), {"public.diagnosis"})
                self.assertNotEqual(actual, caller(compile_fields(answer), *args))
                parts = {f"{scope}.repair.{name}" for scope in ("public", "hidden") for name in (*original, "flow")}
                self.assertEqual(cases.grade(task, answer), dict.fromkeys(parts | {"public.diagnosis"}, True))

    def test_public_contract(self):
        for task, answer in cases.REFERENCE.items():
            with self.subTest(task=task):
                text = paper(task)
                original = originals(text)
                self.assertEqual(answer.keys(), {"before", *original})
                template = json.loads(text.split("```json\n")[1].split("```")[0])
                self.assertEqual(template, dict(answer=dict(before=[], **dict.fromkeys(original, "")), ready=False))
                caller = cases.CALLERS[task]
                source = inspect.getsource(caller).replace("(f, ", "(")
                self.assertIn(re.sub(r'f\["(\w+)"\]', r'\1', source), text)
                samples = []
                for field in (*original, task):
                    if field != task:
                        params = ", ".join(cases.PARAMS[field].split())
                        self.assertIn(f"def {field}({params}):", text)
                    label = caller.__name__ if field == task else field
                    for *args, expected in cases.PUBLIC[field]:
                        self.assertNotIn(tuple(args), [row[:-1] for row in cases.HIDDEN[field]])
                        samples.append(f"{label}({', '.join(map(str, args))}) -> {expected}")
                self.assertEqual(samples, text.split("```text\n")[1].split("```")[0].splitlines())

    def test_each_original_defect_has_independent_witnesses(self):
        for task in cases.REFERENCE:
            for name, source in originals(paper(task)).items():
                with self.subTest(task=task, field=name):
                    failed = failures(task, **{name: source})
                    self.assertNotIn("public.diagnosis", failed)
                    self.assertEqual({x for x in failed if x.startswith("hidden.")},
                                     {f"hidden.repair.{name}", "hidden.repair.flow"})

    def test_incomplete_fixes_not_disclosed_by_public_examples(self):
        examples = {
            "money1": ("rebate", "min(limit or gross,gross*bps//10000)"),
            "money2": ("weigh", "max(actual or 0, (volume+divisor-1)//divisor)"),
            "money3": ("capture", "None if price is None or price+fee>balance else price+fee"),
            "money4": ("whole", "(amount*rate+tail)//scale"),
            "async1": ("active", "owner is not None and now<=end"),
            "async2": ("receipt", "result or stored"),
            "async3": ("pending_after", "None if match and event>=2 else pending"),
            "async4": ("finish", "kind != 0 and request == pending"),
        }
        for task, (name, src) in examples.items():
            with self.subTest(task=task):
                self.assertEqual(failures(task, **{name: src}), {f"hidden.repair.{name}", "hidden.repair.flow"})

    def test_fractional_conversion_and_progressive_cost(self):
        fx = compile_fields(cases.REFERENCE["money4"])
        for scale in range(1, 8):
            for amount in (-2**54, -3, 0, 1, 9):
                for tail in range(1 - scale, scale):
                    posted = fx["whole"](amount, 3, scale, tail)
                    residual = fx["residue"](amount, 3, scale, tail, posted)
                    exact = Fraction(amount * 3 + tail, scale)
                    self.assertEqual(posted, int(exact))
                    self.assertEqual(Fraction(residual, scale), exact - posted)
        rent = compile_fields(cases.REFERENCE["money1"])["rent"]
        for used in range(20):
            for width in range(8):
                self.assertEqual(rent(used, 3, width, 7, 5),
                                 sum(7 if i < width + 3 else 5 for i in range(3, used)))

    def test_lease_ownership_during_races(self):
        f = compile_fields(cases.REFERENCE["async1"])
        for order in permutations(((7, 1, 3, 4, 9, 0), (7, 2, 3, 4, 0, 1), (7, 0, 3, 5, 3, 0))):
            trace = cases.leases(f, (3, 4, 7, 2), *order)
            self.assertEqual(trace[-1], (3, 5, 10, 2))

    def test_untrusted_answers(self):
        for before in (None, {}, [1], [[1, 2, 3, False]], [["", 2, 3, 4]]):
            with self.assertRaises(ValueError):
                failures("money1", before=before)
        for source in (None, "1\n", "x", "1 if True else print()", "1 ** 9", "0+" * 50 + "2", "1" * 501):
            with self.assertRaises(ValueError):
                failures("money1", rent=source)
        for source in ("1 // 0", "9" * 100):
            failed = failures("money1", rent=source)
            self.assertIn("hidden.repair.rent", failed)
            self.assertNotIn("public.diagnosis", failed)
        self.assertIn("hidden.repair.allow", failures("money1", allow="1 if movement <= wallet else 0"))


if __name__ == "__main__":
    unittest.main()
