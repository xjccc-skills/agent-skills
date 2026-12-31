"""Pin the public inputs and exercise independent diagnosis, repair and release failures."""
from collections import Counter
from copy import deepcopy
import inspect
import json
import unittest

import challenges27 as tasks
from audit27 import _select


class ChallengeTests(unittest.TestCase):
    def test_papers_match_fixtures_and_reference_passes(self):
        expected = {prefix + str(i) for prefix in ("review", "money", "async", "proof") for i in range(1, 7)}
        self.assertEqual(set(tasks.TASKS), expected)
        self.assertEqual(len(tasks.TASKS), len(expected))
        self.assertEqual(tasks.REFERENCE.keys(), expected)
        self.assertEqual(tasks.NEEDED.keys(), expected)
        self.assertEqual(len(set(map(tasks.question, expected))), len(expected))
        counts = Counter()
        for task, answer in tasks.REFERENCE.items():
            with self.subTest(task=task):
                results = tasks.check(task, json.loads(json.dumps(answer)))
                self.assertTrue(all(v is True for v in results.values()))
                counts.update(k.split(".")[0] for k in results)
                self.assertIn("public.diagnosis", results)
                paper = tasks.question(task)
                if task in tasks.CASES:
                    case = tasks.CASES[task]
                    for expression in case.old:
                        self.assertIn("return " + expression + "\n", paper)
                    self.assertIn(repr(case.diagnosis), paper)
                    self.assertIn(f"{case.sample!r}\n-> {tasks._trace(case, case.sample)!r}", paper)
                elif task in tasks.REVIEWS:
                    impl, _, rows = tasks.REVIEWS[task]
                    self.assertIn(inspect.getsource(impl), paper)
                    self.assertIn(",\n    ".join(map(repr, rows)), paper)
                    self.assertEqual(tasks.review_errors(task, answer), (0, 0))
                else:
                    build, required, actual, rows = tasks.GATES[task]
                    self.assertIn("构建 " + build, paper)
                    self.assertIn("\n".join(f"{i:2}  {row}" for i, row in enumerate(rows, 1)), paper)
                    self.assertIn(json.dumps(dict(required=required, actual=actual), indent=2), paper)
        self.assertEqual(counts, {"public": 36, "hidden": 210})

    def test_missing_and_wrong_shape(self):
        for task, answer in tasks.REFERENCE.items():
            for bad in (None, [], {}, dict(answer, extra=0), dict(answer, before=[True])):
                with self.assertRaises(ValueError):
                    tasks.check(task, bad)
        for name in (None, [], "future", "../review1"):
            with self.assertRaises(ValueError):
                tasks.question(name)
            with self.assertRaises(ValueError):
                tasks.check(name, {})
        for task, changes in (
                ("review1", dict(witnesses=[[[True, 1], [1, 1]]] * 7)),
                ("review1", dict(faults=[[9]] * 7)),
                ("review1", dict(history=[False])),
                ("proof1", dict(release=1)), ("proof1", dict(current=[True, 0, 1])),
                ("proof2", dict(states=["maybe"] * 3)), ("proof2", dict(files=["ok", "none"])),
                ("money1", dict(edits={"unknown": "1"})), ("async1", dict(edits={"left": 42}))):
            with self.assertRaises(ValueError):
                tasks.check(task, dict(tasks.REFERENCE[task], **changes))
        with self.assertRaises(ValueError):
            tasks.review_errors("money1", tasks.REFERENCE["money1"])

    def test_review_isolation_history_and_witnesses(self):
        answer = deepcopy(tasks.REFERENCE["review2"])
        self.assertEqual(answer["history"], [2, 7])
        self.assertEqual(answer["faults"], [[5], [3, 6], [1, 3, 5, 6], [], [5], [3, 6], [1, 3, 5, 6]])
        self.assertEqual(answer["witnesses"][2], [[0, 0], [100, 1]])
        answer["faults"][2] = [3, 5, 6]
        answer["faults"][3] = [2, 2]
        answer["faults"][5] = [6, 3]
        answer["witnesses"][6] = None
        self.assertEqual(tasks.review_errors("review2", answer), (1, 1))
        checks = tasks.check("review2", answer)
        self.assertEqual({k for k, v in checks.items() if not v},
                         {"hidden.joint.3", "hidden.clean.4", "hidden.joint.6", "hidden.evidence.7"})

    def test_missing_side_effect_and_cancelled_regression(self):
        answer = deepcopy(tasks.REFERENCE["review1"])
        self.assertEqual(answer["faults"], [[4, 6], [], [], [], [], [], []])
        self.assertEqual(answer["witnesses"][0], [[0, 1], [0, 2]])
        answer["witnesses"][0][1][1] = 1
        self.assertFalse(tasks.check("review1", answer)["hidden.evidence.1"])

    def test_each_edit_independently_needed(self):
        for task, case in tasks.CASES.items():
            with self.subTest(task=task):
                old_checks = tasks.check(task, dict(tasks.REFERENCE[task], edits={}))
                self.assertTrue(old_checks["public.diagnosis"])
                self.assertFalse(old_checks["hidden.scope"])
                for name in tasks.NAMES:
                    self.assertEqual(old_checks["hidden.repair." + name], name not in case.edits)
                answer = deepcopy(tasks.REFERENCE[task])
                answer["after"] = answer["before"]
                failed = {k for k, ok in tasks.check(task, answer).items() if not ok}
                self.assertEqual(failed, {"hidden.evidence.after"})

    def test_large_integer_guard_and_scope(self):
        answer = deepcopy(tasks.REFERENCE["money6"])
        correct = answer["edits"]["decide"]
        answer["edits"]["decide"] = f"0 if amount>4294967295 else ({correct})"
        checks = tasks.check("money6", answer)
        self.assertTrue(checks["public.repair.sample"])
        self.assertTrue(checks["hidden.repair.flow"])
        self.assertFalse(checks["hidden.repair.decide"])
        answer["edits"] = {"decide": correct, "left": tasks.CASES["money6"].old[1]}
        checks = tasks.check("money6", answer)
        self.assertEqual({k for k, ok in checks.items() if not ok}, {"hidden.scope"})

    def test_uncapped_rates_fees_and_bundle_sizes(self):
        examples = (
            ("money1", "decide", "rate", "min(rate,100)", (0, 0, 1, 0, 150, None), (2, 1, 2)),
            ("money2", "left", "fee", "(fee%100)", (120, 0, 1, 10, 100, True), (1, 10, 1)),
            ("money5", "decide", "bundle", "min(100,bundle)", (0, 0, 101, 101, None, True), (13, 101, 13)),
        )
        for task, name, key, mutant, inputs, expected in examples:
            with self.subTest(task=task):
                case = tasks.CASES[task]
                self.assertIn(inputs, case.edges)
                self.assertEqual(case.spec(*inputs), expected)
                answer = deepcopy(tasks.REFERENCE[task])
                answer["edits"][name] = case.edits[name].replace(key, mutant)
                checks = tasks.check(task, answer)
                self.assertTrue(checks["public.repair.sample"])
                self.assertFalse(checks["hidden.repair." + name])

    def test_no_implicit_caps_on_other_inputs(self):
        for task, name, param in (
                ("money1", "decide", "floor"), ("money2", "left", "unit"),
                ("money3", "right", "take"), ("money4", "decide", "limit"),
                ("money5", "left", "spent"), ("money6", "decide", "debt"),
                ("async1", "right", "value"), ("async2", "decide", "key"),
                ("async3", "left", "epoch"), ("async4", "left", "epoch"),
                ("async5", "right", "ceiling"), ("async6", "right", "width")):
            with self.subTest(task=task, param=param):
                answer = deepcopy(tasks.REFERENCE[task])
                expr = answer["edits"][name]
                capped = f"min({param},100)"
                if param in ("limit", "value"):
                    capped = f"(None if {param} is None else {capped})"
                answer["edits"][name] = expr.replace(param, capped)
                checks = tasks.check(task, answer)
                self.assertTrue(checks["public.repair.sample"])
                self.assertFalse(checks["hidden.repair." + name])

    def test_expression_limits_and_non_executable_syntax(self):
        for source in ("1" * 501, "+".join(["1"] * 50), "open('x')", "1\n", "().__class__", "q"):
            with self.assertRaises(ValueError):
                tasks.check("async1", dict(tasks.REFERENCE["async1"], edits={"decide": source}))
        answer = dict(tasks.REFERENCE["async1"], edits={"decide": "1//0"})
        self.assertFalse(tasks.check("async1", answer)["hidden.repair.decide"])

    def test_release_conflicts_and_actual_bytes(self):
        evidence = {
            "proof1": ([8, 7, 10], ["pass"] * 3, ["ok", "missing"], False),
            "proof2": ([5, 10, 11], ["pass"] * 3, ["ok", "ok"], True),
            "proof3": ([11, 5, 12], ["conflict", "pass", "pass"], ["different", "ok"], False),
            "proof4": ([2, 5, 11], ["pass"] * 3, ["ok", "ok"], True),
            "proof5": ([9, 10, 8], ["failed", "expired", "unbound"], ["ok", "ok"], False),
            "proof6": ([9, 6, 11], ["pass"] * 3, ["ok", "ok"], True),
        }
        for task, (current, states, files, release) in evidence.items():
            want = tasks.REFERENCE[task]
            self.assertEqual((want["current"], want["states"], want["files"], want["release"]),
                             (current, states, files, release))
            bad = dict(want, current=[0, 0, 0], release=not release, files=["missing", "missing"])
            checks = tasks.check(task, bad)
            self.assertFalse(checks["hidden.evidence.receipts"])
            self.assertFalse(checks["hidden.evidence.files"])
            self.assertFalse(checks["hidden.release" if release else "hidden.hold.release"])
        self.assertEqual(tasks.REFERENCE["proof4"]["history"], [False, True, False])
        rows = ["v A 1 100 +", "v B 2 90 +", "v J 1 99 + 1 2"]
        self.assertEqual(_select("v", rows)[1][-1], "unbound")
        rows.extend(["v J 1 100 + 1 2", "v J 1 100 + 2 1"])
        self.assertEqual(_select("v", rows)[1][-1], "conflict")


if __name__ == "__main__":
    unittest.main()
