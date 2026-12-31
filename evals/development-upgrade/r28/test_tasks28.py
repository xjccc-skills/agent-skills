"""Replay the published fixtures and challenge the R28 graders at each boundary."""
from collections import Counter
from copy import deepcopy
import inspect
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import tasks28 as tasks
import engineering28 as eng
from logic25 import _trace
from judge import parts
from scoring import Grade


def changed(task, **edits):
    attempt = deepcopy(tasks.REFERENCE[task])
    attempt["edits"].update(edits)
    return tasks.check(task, attempt)


class Exercises(unittest.TestCase):
    def test_public_fixtures_reference_and_counts(self):
        new = {f"edge-{kind}{i}" for kind in ("money", "async", "review") for i in range(1, 5)}
        projects = {f"eng{i}" for i in range(13, 25)}
        self.assertEqual(set(tasks.NEW), new)
        self.assertEqual(set(tasks.ENGINEERING), projects)
        self.assertEqual(tasks.REFERENCE.keys(), new | projects)
        self.assertEqual(tasks.NEEDED.keys(), new | projects)
        self.assertEqual(len({tasks.question(t).splitlines()[0] for t in tasks.REFERENCE}), 24)
        for group, counts in ((new, {"public": 20, "hidden": 88}), (projects, {"public": 24, "hidden": 144})):
            observed = Counter()
            for task in group:
                with self.subTest(task=task):
                    body = tasks.question(task)
                    self.assertNotRegex(body, r"R2\d|edge-|\beng\d+\b|hidden\.|public\.")
                    if task in tasks.REVIEWS:
                        impl, _, rows = tasks.REVIEWS[task]
                        self.assertIn(inspect.getsource(impl), body)
                        self.assertIn(",\n    ".join(map(repr, rows)), body)
                    else:
                        self.assertIn("500 个 ASCII 字符、120 个 Python AST 节点", body)
                    if task in tasks.CASES:
                        case = tasks.CASES[task]
                        self.assertIn(repr(case.diagnosis), body)
                        self.assertIn(f"{case.sample!r}\n-> {_trace(case, case.sample)!r}", body)
                        for old in case.old:
                            self.assertIn("return " + old + "\n", body)
                    if task in projects:
                        project = eng.PROJECTS[task]
                        self.assertIn(" → ".join(project.stages), body)
                        self.assertIn(json.dumps(project.sample), body)
                        for name, old in project.old.items():
                            value = old if type(old) is str else json.dumps(old)
                            self.assertIn(f"`{name}` 为 `{value}`", body)
                    ref = json.loads(json.dumps(tasks.REFERENCE[task]))
                    checks = tasks.check(task, ref)
                    self.assertTrue(all(v is True for v in checks.values()), checks)
                    observed.update(k.split(".")[0] for k in checks)
            self.assertEqual(observed, counts)

    def test_each_patch_has_an_independent_witness(self):
        for task, ref in tasks.REFERENCE.items():
            for member in ref.get("edits", {}):
                with self.subTest(task=task, member=member):
                    attempt = deepcopy(ref)
                    del attempt["edits"][member]
                    checks = tasks.check(task, attempt)
                    self.assertFalse(checks.pop("hidden.scope" if task in tasks.CASES else "hidden.repair.scope"))
                    self.assertFalse(all(checks.values()))

    def test_schema_and_expression_rejection(self):
        for bad in (None, [], "eng1", "../eng13"):
            with self.assertRaises(ValueError):
                tasks.question(bad)
            with self.assertRaises(ValueError):
                tasks.pages(bad)
        for task, answer in tasks.REFERENCE.items():
            for invalid in ([], dict(answer, extra=1), dict(answer, before=[True]*4)):
                with self.assertRaises(ValueError):
                    tasks.check(task, invalid)
        for task, field in (("edge-async1", "decide"), ("eng14", "copy.json")):
            for value in (None, True, "v\n", "x.real", "1"*501, "+".join(["1"]*50), "0 if True else f()"):
                with self.assertRaises(ValueError):
                    changed(task, **{field: value})
        for name, entry in (("../copy.json", "1"), ("other.json", "1"), ("api_fields.json", "value"),
                            ("send_fields.json", ["value", "value"]), ("plan.json", ["schema", 0])):
            with self.assertRaises(ValueError):
                changed("eng13", **{name: entry})

    def test_joint_regressions_and_fixed_rows_cannot_cancel(self):
        task = "edge-review1"
        answer = deepcopy(tasks.REFERENCE[task])
        self.assertEqual(answer["history"], [1, 7])
        self.assertEqual(answer["faults"], [[], [], [2, 4]])
        self.assertEqual(answer["fixes"], [[], [1, 7], [1, 7]])
        answer["faults"][2] = [1, 4]
        answer["fixes"][1] = [1, 7, 7]
        self.assertEqual(tasks.review_errors(task, answer), (1, 1))
        checks = tasks.check(task, answer)
        self.assertEqual({k for k, ok in checks.items() if not ok},
                         {"hidden.joint.3", "hidden.evidence.fixes.y"})
        result = parts(Grade("ok", checks))
        self.assertEqual((result["detection"], result["interaction"], result["evidence"]), (1, 0, 0))
        for history in ([0], [False], [9], [None]):
            with self.assertRaises(ValueError):
                tasks.check(task, dict(answer, history=history))
        for name in tasks.REVIEWS:
            self.assertEqual(tasks.review_errors(name, tasks.REFERENCE[name]), (0, 0))
        self.assertEqual(tasks.REFERENCE["edge-review2"]["faults"][1], [2, 3, 7])
        self.assertEqual(tasks.REFERENCE["edge-review3"]["faults"][2], [2, 8])
        self.assertEqual(tasks.REFERENCE["edge-review4"]["fixes"][2], [2, 8])

    def test_decision_and_effects_at_conflicting_boundaries(self):
        self.assertEqual(tasks.checkout(2, 0, 1, 1, 4, True), (0, 1, 0))
        self.assertEqual(tasks.reserve(0, 3, 4, 0, False, True), (-3, 3, 0))
        self.assertEqual(tasks.metering(1, 1, -3, 2, 0), (-2, 1, 2))
        self.assertEqual(tasks.rewards(9, 1, 1, 3, 1, True), (1, 0, 2))
        self.assertEqual(tasks.restore(4, 2, 4, 0, True, True), (2, 4, 0))
        self.assertEqual(tasks.draft(0, 3, 0, 1, True, True), (2, None, 3))
        self.assertEqual(tasks.progress(4, 3, 2, 4, True), (2, 2, 2))
        self.assertEqual(tasks.cooldown(2, 4, 4, False, 2, 0), (3, 3, 4))
        edit = tasks.REFERENCE["edge-money3"]["edits"]["decide"]
        checks = changed("edge-money3", decide=f"0 if ticks>4294967296 else ({edit})")
        self.assertTrue(checks["public.repair.sample"])
        self.assertFalse(checks["hidden.repair.decide"])


class JoinedProjects(unittest.TestCase):
    def test_saved_project_old_and_repaired_paths(self):
        for task, project in eng.PROJECTS.items():
            with self.subTest(task=task), TemporaryDirectory() as folder:
                root = Path(folder)
                ref = tasks.REFERENCE[task]
                for name, edits in (("old", {}), ("new", ref["edits"])):
                    files = eng.host._checkout(root, project, edits)
                    steps = eng.host._formulas(project, files)
                    observed = eng._execute(root, name, files, project.stages, steps, project.sample)
                    if edits:
                        self.assertEqual(observed, ref["trace"])
                    else:
                        self.assertEqual(observed[-1], ref["before"])
        self.assertEqual(tasks.REFERENCE["eng13"]["trace"][-1], [5, -8, -1, 6])
        self.assertEqual(tasks.REFERENCE["eng17"]["trace"][-1], [1440, 0, 120, 60])
        self.assertEqual(tasks.REFERENCE["eng21"]["trace"][-1], [3, 1, 2, 2])

    def test_opposite_errors_cancel_only_in_combination(self):
        fields = changed("eng13", **eng.SWAPPED)
        self.assertTrue(fields["public.repair.sample"])
        self.assertFalse(fields["hidden.repair.join"])
        self.assertFalse(fields["hidden.repair.send_fields.json"])
        self.assertFalse(fields["hidden.repair.api_fields.json"])
        shift = changed("eng20", **{"copy.json": "v+k", "read.json": "v-k"})
        self.assertTrue(shift["public.repair.sample"])
        self.assertTrue(shift["hidden.artifact.bytes"])
        self.assertFalse(shift["hidden.repair.copy.json"])
        self.assertFalse(shift["hidden.repair.read.json"])
        self.assertFalse(shift["hidden.repair.join"])

    def test_break_after_schema_and_reopen(self):
        for task, order in (("eng13", eng.EARLY), ("eng19", eng.LATE)):
            checks = changed(task, **{"plan.json": order})
            self.assertTrue(checks["public.repair.sample"])
            self.assertFalse(checks["hidden.repair.order"])
            self.assertFalse(checks["hidden.repair.rollback"])

    def test_bytes_policy_and_import_are_separate(self):
        checks = changed("eng22", **{"columns.json": eng.BACKWARD})
        self.assertTrue(checks["hidden.repair.join"])
        self.assertFalse(checks["hidden.artifact.bytes"])
        self.assertFalse(checks["hidden.artifact.publish"])
        for task in ("eng21", "eng22", "eng23", "eng24"):
            hold = changed(task, **{"publish.json": "v%16==15"})
            self.assertFalse(hold["hidden.repair.policy.hold"])
            release = changed(task, **{"publish.json": "False"})
            self.assertFalse(release["hidden.repair.policy.release"])
            empty = changed(task, **{"publish.json": "v==15"})
            self.assertEqual(empty["hidden.repair.policy.hold"], task in ("eng22", "eng24"))

    def test_scope_and_equivalent_expressions(self):
        self.assertTrue(all(changed("eng13", **{"send.json": "k+v"}).values()))
        checks = changed("eng13", **{"api.json": "v-v%2"})
        self.assertFalse(checks.pop("hidden.repair.scope"))
        self.assertTrue(all(checks.values()))

    def test_invalid_runtime_results_do_not_drop_hidden_checks(self):
        for task, member, expr in (("eng13", "web.json", "1//0"), ("eng15", "copy.json", "9"*32),
                                   ("eng20", "read.json", "True"), ("eng21", "import.json", "None"),
                                   ("eng22", "publish.json", "v//k")):
            checks = changed(task, **{member: expr})
            self.assertEqual(checks.keys(), tasks.check(task, tasks.REFERENCE[task]).keys())
            self.assertFalse(all(checks.values()))


if __name__ == "__main__":
    unittest.main()
