"""Behavioral and mutation checks for the bounded R24 edit tasks."""
import copy
from itertools import product
import unittest

import numeric24 as numeric
from repairs import matches


class NumericTasks(unittest.TestCase):
    def test_reference_acceptance_and_unchanged_functions(self):
        self.assertEqual(len(numeric.TASKS), 12)
        self.assertEqual(set(numeric.NEEDED), set(numeric.TASKS))
        papers = set()
        for task, answer in numeric.REFERENCE.items():
            with self.subTest(task=task):
                text = numeric.question(task)
                papers.add(text.splitlines()[0])
                self.assertNotIn(task, text)
                self.assertNotIn("hidden.", text)
                self.assertIn("before", text)
                self.assertIn("edits", text)
                self.assertIn("公开检查", text)
                case = numeric.CASES[task]
                self.assertTrue(set(case.edges).isdisjoint(product(*case.domains)))
                self.assertEqual(len(set(case.edges)), len(case.edges))
                for name, expr in case.original.items():
                    params = numeric._params(case, name).replace(" ", ", ")
                    self.assertIn(f"def {name}({params}):\n    return {expr}", text)
                self.assertIn(str(case.diagnosis), text)
                self.assertIn(f"{case.sample}\n-> {numeric._trace(case, case.sample)}", text)
                result = numeric.check(task, answer)
                self.assertTrue(all(result.values()), result)
                self.assertTrue(all(type(value) is bool for value in result.values()))
                unchanged = numeric.check(task, dict(answer, edits={}))
                self.assertEqual(all(unchanged.values()), task == "simple2")
                for field in numeric.CASES[task].original:
                    self.assertEqual(unchanged["hidden.repair." + field], field not in answer["edits"])
        self.assertEqual(len(papers), 12)

    def test_old_traces_are_not_expected_repairs(self):
        # Fixed witnesses protect the old diagnosis even when the candidate changes.
        old = {
            "simple1": [3, 1, 0],
            "simple2": [False, False, True],
            "simple3": [None, 1, 0],
            "simple4": [2, 2, 0],
            "money1": [[3, 5], [-3, 2], [-8, 0]],
            "money2": [[0, 9999], [1, 1], [None, 1]],
            "money3": [[1, 1], [1, 2], [6, 2]],
            "money4": [[3, 5], [3, 2], [2, 0]],
            "async1": [[True, 3], [False, 3], [True, 6]],
            "async2": [[True, 1], [True, 4], [False, 4]],
            "async3": [[True, 1], [True, 2], [False, 0]],
            "async4": [[True, 0], [True, 0], [True, 7], [True, 6]],
        }
        for task, expected in old.items():
            with self.subTest(task=task):
                answer = numeric.REFERENCE[task]
                self.assertTrue(numeric.check(task, dict(answer, before=expected))["public.diagnosis"])
                self.assertFalse(numeric.check(task, dict(answer, before=[]))["public.diagnosis"])

    def test_public_success_does_not_hide_a_wrong_generalization(self):
        # Each wrong solution preserves the disclosed sample.
        for task, field, change, wrong in [
            ("simple1", "display", "preview is not None", "preview != 0 and preview is not None"),
            ("simple3", "display", "local is not None", "local"),
            ("simple4", "display", "0 if top", "0 if top and not stanza"),
            ("money1", "quote", "49+(base*pct//100)%2", "50"),
            ("money1", "post", "ceiling is None", "not ceiling"),
            ("money2", "quote", "cap is not None", "cap"),
            ("money2", "post", "q is None", "q is None or void or cap == 0"),
            ("money3", "quote", "min(picked+take,total)", "(picked+take)"),
            ("money4", "quote", "limit is None", "not limit"),
            ("money4", "post", "balance-q if settled else balance", "balance-q"),
            ("money1", "post", "balance+q <= ceiling", "balance+q <= min(101,ceiling)"),
            ("money2", "quote", "> cap", "> min(2,cap)"),
            ("money3", "quote", "picked+take", "picked+min(take,13)"),
            ("money4", "quote", "price-cash", "price-min(4,cash)"),
            # A large ID must not be truncated, and an absent cap is not a finite sentinel.
            ("simple1", "display", "preview is not None", "preview is not None and preview <= 255"),
            ("simple3", "display", "alternate == main", "alternate is None or alternate % 256 == main % 256"),
            ("money1", "quote", "(base*pct//100)%2", "((base*pct//100)%2 if base%2 else 0)"),
            ("money2", "quote", "cap is not None and (carry+units*rate)//10000 > cap",
             "(carry+units*rate)//10000 > (2147483647 if cap is None else cap)"),
            ("money3", "quote", "*price", "*(price % 4294967296)"),
            ("money4", "quote", "balance if limit is None", "min(balance,2147483647) if limit is None"),
            ("async1", "admit", "stream == source", "stream % 2 == source % 2"),
            ("async2", "admit", "job == sender", "job % 4294967296 == sender % 4294967296"),
            ("async3", "admit", "epoch == batch", "epoch % 4294967296 == batch % 4294967296"),
            ("async3", "admit", "epoch == batch", "epoch % 3 == batch % 3"),
            ("async4", "admit", "rank > state", "rank > state % 4294967296"),
            ("async1", "admit", "stream == source", "stream >= source"),
            ("async2", "admit", "kind == 0", "kind != 3"),
            ("async2", "admit", "job == sender", "(not job) == (not sender)"),
            ("async2", "admit", "state is not None", "state is not None and state <= 2"),
            ("async2", "post", "max(1,delay)", "max(1,min(2,delay))"),
            ("async2", "admit", "kind == 1", "kind == 1 and seen == state"),
            ("async2", "post", "max(1,delay)", "delay"),
            ("async3", "admit", "state != 3 and ", ""),
            ("async3", "post", "state+role", "role"),
            ("async4", "admit", "rank > state", "rank >= state"),
        ]:
            with self.subTest(task=task, field=field, change=change):
                answer = copy.deepcopy(numeric.REFERENCE[task])
                expr = answer["edits"][field]
                self.assertIn(change, expr)
                answer["edits"][field] = expr.replace(change, wrong, 1)
                result = numeric.check(task, answer)
                self.assertTrue(result["public.repair.sample"], result)
                self.assertFalse(result["hidden.repair." + field], result)

    def test_equivalent_implementations_allowed_only_where_an_edit_is_needed(self):
        same = dict(numeric.REFERENCE["simple1"], edits={"display": "cover if not enabled or preview is None else preview"})
        self.assertTrue(all(numeric.check("simple1", same).values()))
        for task, name, source in [
            ("simple2", "display", "not fold and odd != reverse"),
            ("money3", "post", "picked if q > budget else min(picked+take,total)"),
            ("async1", "post", "hi if accepted else state"),
            ("async4", "post", "3*revision+rank if accepted else state"),
        ]:
            with self.subTest(task=task):
                answer = copy.deepcopy(numeric.REFERENCE[task])
                answer["edits"][name] = source
                result = numeric.check(task, answer)
                self.assertFalse(result.pop("hidden.scope"))
                self.assertTrue(all(result.values()), result)

    def test_typed_values_and_invalid_submissions(self):
        answer = copy.deepcopy(numeric.REFERENCE["async1"])
        answer["before"][0][0] = 1
        self.assertFalse(numeric.check("async1", answer)["public.diagnosis"])
        answer = dict(numeric.REFERENCE["simple4"], edits={"display": "False if top else 2 if stanza else 1 if quote else 0"})
        self.assertFalse(numeric.check("simple4", answer)["hidden.repair.display"])
        for value in [None, [], True, {}, {"edits": {}}, {"before": [], "edits": [], "extra": 1},
                      {"before": [True], "edits": {}}, {"before": [[1, 1.0]], "edits": {}},
                      {"before": [], "edits": {"unknown": "0"}}]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                numeric.check("async2", value)

    def test_expression_restrictions_including_unused_branches(self):
        for expr in ["", "2" * 501, "x", "0 if True else abs(3)", "preview.real", "True is False",
                     "min(1)", "1 / 2", "1*2 " * 48, "1+" * 48 + "1", "None\n", 0, True, []]:
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                numeric.check("simple1", dict(numeric.REFERENCE["simple1"], edits={"display": expr}))
        for expr in ["2//0", "None+1", "9" * 100]:
            result = numeric.check("simple1", dict(numeric.REFERENCE["simple1"], edits={"display": expr}))
            self.assertFalse(result["public.repair.sample"])

    def test_expected_caller_sequences_include_rejections_and_terminal_states(self):
        traces = {
            "money1": ((-2, 3), (0, 3), (2, 3), (-3, 0), (-1, 0)),
            "money2": ((None, 9998), (0, 9999), (None, 9999), (1, 0)),
            "money3": ((2, 0), (1, 1), (1, 2), (0, 3), (1, 5)),
            "money4": ((3, 11), (0, 11), (6, 5), (4, 1)),
            "async1": ((False, -1), (True, 1), (False, 1), (True, 2), (False, 2), (True, 4)),
            "async2": ((True, 1), (False, 1), (True, None), (False, None), (False, None)),
            "async3": ((True, 2), (False, 2), (False, 2), (True, 3), (False, 3), (False, 3)),
            "async4": ((True, 0), (False, 0), (False, 0), (True, 2), (True, 3), (False, 3)),
        }
        for task, expected in traces.items():
            case = numeric.CASES[task]
            with self.subTest(task=task):
                self.assertTrue(matches(numeric._trace(case, case.sequence), expected))
