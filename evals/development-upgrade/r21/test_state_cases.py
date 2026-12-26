"""Black-box witnesses for the fixed R21 state programs and their printed contracts."""
from fractions import Fraction
import inspect
from itertools import permutations
import json
from pathlib import Path
import re
import unittest

import state_cases as cases


def paper(task):
    return (Path(__file__).with_name("cases") / f"{task}.md").read_text(encoding="utf-8")


class StateCasesTests(unittest.TestCase):
    def test_reference_and_paper(self):
        for task, answer in cases.REFERENCE.items():
            with self.subTest(task=task):
                document = paper(task)
                checks = cases.grade(task, answer)
                self.assertEqual(checks, {f"{scope}.{key}": True for scope in ("public", "hidden")
                                          for key in (*answer, "flow")})
                template = json.loads(document.split("```json\n")[1].split("```")[0])
                self.assertEqual(template, {"answer": dict.fromkeys(answer, ""), "ready": False})
                caller = cases.CALLERS[task]
                source = inspect.getsource(caller).replace("(f, ", "(")
                self.assertIn(re.sub(r'f\["(\w+)"\]', r'\1', source), document)
                samples = []
                for name in (*answer, task):
                    if name in answer:
                        params = ", ".join(cases.PARAMS[name].split())
                        self.assertIn(f"def {name}({params}):", document)
                    label = caller.__name__ if name == task else name
                    for *args, expected in cases.PUBLIC[name]:
                        samples.append(f"{label}({', '.join(map(str, args))}) -> {expected}")
                self.assertEqual(document.split("```text\n")[1].split("```")[0].splitlines(), samples)

    def test_each_original_bug_is_observed_in_isolation_and_in_the_trace(self):
        for task, answer in cases.REFERENCE.items():
            original = dict(re.findall(r"def (\w+)\(.*?\):\n    return (.*)", paper(task)))
            self.assertEqual(original.keys(), answer.keys())
            for name, expression in original.items():
                with self.subTest(task=task, name=name):
                    checks = cases.grade(task, {**answer, name: expression})
                    hidden_failures = {k for k, ok in checks.items() if k.startswith("hidden.") and not ok}
                    self.assertEqual(hidden_failures, {f"hidden.{name}", "hidden.flow"})

    def test_public_success_can_hide_regressions(self):
        shortcuts = {
            "money1": ("balance", "max(floor, min(cap, raw + change))"),
            "money2": ("recover", "min(debt, part - protected)"),
            "money3": ("valid", "stock if not expiry or now < expiry else 0"),
            "money4": ("advance", "max(cursor, min(right, end))"),
            "async1": ("admit", "incoming == active or kind == 0"),
            "async2": ("retain", "ok and offset == 1"),
            "async3": ("route", "tenant == origin and key == row"),
        }
        for task, (field, edit) in shortcuts.items():
            with self.subTest(task=task, field=field):
                checks = cases.grade(task, {**cases.REFERENCE[task], field: edit})
                self.assertEqual({k for k, ok in checks.items() if not ok}, {f"hidden.{field}", "hidden.flow"})

    def test_independent_integer_oracles(self):
        cent = cases.expression("cent", cases.REFERENCE["money1"]["cent"])
        for raw in range(-5100, 5101):
            self.assertEqual(cent(raw), round(Fraction(raw, 1000)))
        cut = cases.expression("cut", cases.REFERENCE["money2"]["cut"])
        rotate = cases.expression("rotate", cases.REFERENCE["money2"]["rotate"])
        for size in range(1, 7):
            for start in range(-2, 9):
                shares = [0] * size
                for amount in range(15):
                    self.assertEqual([cut(amount, size, start, i) for i in range(size)], shares)
                    self.assertEqual(rotate(size, start, amount), (start + sum(shares)) % size)
                    shares[(start + amount) % size] += 1

    def test_reordered_stream_against_a_received_set(self):
        functions = {k: cases.expression(k, v) for k, v in cases.REFERENCE["async2"].items()}
        for order in permutations(range(5)):
            # Reoffer every fragment once, so even discarded packets can eventually complete.
            received, trace = set(), []
            packets = [(0, i, True) for i in (*order, *range(5))]
            before = 0
            for _, index, _ in packets:
                if index <= before + 1:
                    received.add(index)
                after = next(i for i in range(6) if i not in received)
                ack = after if {2, 4, 5}.intersection(range(before + 1, after + 1)) else None
                trace.append((after, after + 1 in received, ack))
                before = after
            actual = cases.receive(functions, (0, 5, 2, 0, False), *packets)
            self.assertEqual(actual, tuple(trace))

    def test_alternative_repairs_and_exact_types(self):
        alternative = {**cases.REFERENCE["money1"], "cent":
                       "raw // 1000 + (raw % 1000 > 500 or (raw % 2000 == 1500))"}
        self.assertTrue(all(cases.grade("money1", alternative).values()))
        bad_type = {**cases.REFERENCE["async2"], "retain": "1 if buffered else 0"}
        checks = cases.grade("async2", bad_type)
        self.assertFalse(checks["hidden.retain"])
        self.assertFalse(checks["hidden.flow"])

    def test_rejected_inputs_and_bounded_execution(self):
        answer = cases.REFERENCE["money1"]
        for bad in (None, [], "raw\n", "raw #", "other", "raw ** 3", "raw if True else print()",
                    "raw.bit_length()", "raw[0]", "0+" * 50 + "0", "0" * 501):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                cases.grade("money1", {**answer, "cent": bad})
        for bad in (None, {}, {**answer, "extra": "0"}):
            with self.assertRaises(ValueError):
                cases.grade("money1", bad)
        for invalid in ("1 // 0", "9" * 100):
            result = cases.grade("money1", {**answer, "cent": invalid})
            self.assertFalse(result["hidden.cent"])
            self.assertFalse(result["hidden.flow"])
            self.assertTrue(result["hidden.meter"])


if __name__ == "__main__":
    unittest.main()
