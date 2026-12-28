"""Reproduce public papers and test mutations that pass the disclosed checks."""
from copy import deepcopy
import inspect
import unittest

import logic25 as logic


class LogicTests(unittest.TestCase):
    def test_reference_contract_and_paper_fidelity(self):
        self.assertEqual(len(logic.TASKS), 12)
        self.assertEqual(set(logic.TASKS), set(logic.NEEDED))
        totals = [0, 0]
        titles = set()
        for task in logic.TASKS:
            with self.subTest(task=task):
                paper = logic.question(task)
                titles.add(paper.splitlines()[0])
                self.assertNotRegex(paper, r"hidden\.|R2[345]|[ABC] 组")
                self.assertNotIn(task, paper)
                checks = logic.check(task, logic.REFERENCE[task])
                self.assertTrue(all(v is True for v in checks.values()), checks)
                for i, prefix in enumerate(("public.", "hidden.")):
                    totals[i] += sum(key.startswith(prefix) for key in checks)
                if task in logic.REVIEWS:
                    fn, _, rows = logic.REVIEWS[task]
                    self.assertIn(inspect.getsource(fn), paper)
                    self.assertIn(str(rows), paper)
                    continue
                case = logic.CASES[task]
                for name, source in zip(logic.NAMES, case.old):
                    args = case.params.split()
                    if name != "decide":
                        args.append("q")
                    self.assertIn(f"def {name}({', '.join(args)}):\n    return {source}", paper)
                self.assertIn(str(case.diagnosis), paper)
                self.assertIn(f"{case.sample}\n-> {logic._trace(case, case.sample)}", paper)
                old = logic.check(task, dict(logic.REFERENCE[task], edits={}))
                for name in logic.NAMES:
                    self.assertEqual(old["hidden.repair." + name], name not in case.edits)
        self.assertEqual((totals, len(titles)), ([20, 60], 12))

    def test_distinguish_original_faults_from_new_effects(self):
        for task, history, changes, effect in [
            ("review1", [1], [[2, 4], [3], [2, 3, 4]], 3),
            ("review2", [1], [[], [2, 5], [2, 3, 5]], 2),
            ("review3", [3], [[], [1, 2], [1, 2]], 1),
            ("review4", [1, 2], [[], [3, 4], [3, 4]], 3),
        ]:
            with self.subTest(task=task):
                answer = deepcopy(logic.REFERENCE[task])
                self.assertEqual(answer["history"], history)
                self.assertEqual(answer["faults"], changes)
                i = effect - 1
                self.assertEqual(answer["before"][i][0], answer["after"][i][0])
                self.assertNotEqual(answer["before"][i][1], answer["after"][i][1])
                answer["after"][i][1] = answer["before"][i][1]
                answer["faults"][2].remove(effect)
                checks = logic.check(task, answer)
                self.assertTrue(checks["public.diagnosis"])
                self.assertFalse(checks["hidden.evidence.after"])
                self.assertFalse(checks["hidden.joint.3"])

    def test_literal_sequences(self):
        fixtures = {
            "money1": ((4, 9, 2), (None, 9, 2), (4, 5, 5), (None, 5, 5)),
            "money2": ((-1, 2, 1), (None, 2, 1), (0, 3, 1), (None, 3, 1)),
            "money3": ((1, 3, 1), (None, 3, 1), (0, 3, 0), (1, 4, 0)),
            "money4": ((0, 0, 2), (3, 0, 5), (None, 0, 5), (None, 0, 5)),
            "async1": ((3, 2, None), (1, 2, 0), (0, 2, 0), (2, 2, None)),
            "async2": ((2, 1, None), (0, 1, None), (1, 2, 0), (0, 2, 0), (2, 4, None)),
            "async3": ((1, 1, 1), (2, 1, 2), (0, 1, 2), (3, 1, 0),
                       (1, 2, 1), (0, 2, 1), (3, 2, 3), (0, 2, 3)),
            "async4": ((2, 0, 2), (0, 0, 2), (0, 0, 2), (1, 2, None),
                       (2, 2, 4), (0, 2, 4), (3, 1, None)),
        }
        for task, expected in fixtures.items():
            case = logic.CASES[task]
            self.assertEqual(logic._trace(case, case.holdout), expected)

    def test_public_pass_is_insufficient(self):
        for task, field, change, wrong in [
            ("money1", "decide", "+99", "+98"),
            ("money1", "decide", "*rate", "*min(rate,100)"),
            ("money2", "decide", "+50", "+51"),
            ("money2", "decide", "net*rate+50", "net*rate+51"),
            ("async4", "left", "else pos if q==1", "else 1 if q==1"),
            ("money1", "left", " and settled", ""),
            ("money1", "decide", "cap is None", "not cap"),
            ("money2", "left", "q is not None", "q"),
            ("money2", "decide", "+50", "+49"),
            ("money3", "right", "carry if q is None", "0 if q is None"),
            ("money3", "decide", "cap is not None", "cap"),
            ("money4", "left", "paid and ", ""),
            ("money4", "decide", "amount>cash", "amount>=cash"),
            ("async1", "decide", "epoch!=generation", "epoch<generation"),
            ("async1", "right", "pending if q==0", "pending if q!=2"),
            ("async2", "right", "None if q==2", "value if q==2"),
            ("async2", "decide", "value is not None", "value"),
            ("async3", "decide", "n>attempt", "n>=attempt"),
            ("async3", "right", "stage if q==0", "0 if q==0"),
            ("async4", "left", "held is not None", "False"),
            ("async4", "right", "held if q==0", "None if q==0"),
        ]:
            with self.subTest(task=task, mutation=change):
                answer = deepcopy(logic.REFERENCE[task])
                expr = answer["edits"][field]
                self.assertIn(change, expr)
                answer["edits"][field] = expr.replace(change, wrong)
                result = logic.check(task, answer)
                self.assertTrue(result["public.repair.sample"])
                self.assertFalse(result["hidden.repair." + field])

    def test_wrong_fields_and_strict_value_types(self):
        for task, answer in [
            ("review2", None), ("review2", {}), ("review2", dict(logic.REFERENCE["review2"], faults=[[]])),
            ("review3", dict(logic.REFERENCE["review3"], history=[True])),
            ("review2", dict(logic.REFERENCE["review2"], after=[[1, False]] * 6)),
            ("async1", dict(logic.REFERENCE["async1"], before=[[True, 1, 2]] * 2)),
            ("async4", dict(logic.REFERENCE["async4"], edits={"unknown": "1"})),
            ("async3", dict(logic.REFERENCE["async3"], edits={"right": "0 if True else print('x')"})),
        ]:
            with self.subTest(task=task), self.assertRaises(ValueError):
                logic.check(task, answer)
        for expr in ("True", "9" * 100, "1//0", "1+None"):
            bad = dict(logic.REFERENCE["async4"], edits={"decide": expr})
            self.assertFalse(logic.check("async4", bad)["public.repair.sample"])

    def test_equivalent_patch_without_unrelated_edits(self):
        answer = deepcopy(logic.REFERENCE["async1"])
        answer["edits"]["right"] = "pending if q == 0 else key if q == 1 else None"
        self.assertTrue(all(logic.check("async1", answer).values()))
        answer["edits"]["left"] = "epoch if q != 3 else generation"
        result = logic.check("async1", answer)
        self.assertFalse(result.pop("hidden.scope"))
        self.assertTrue(all(result.values()))
