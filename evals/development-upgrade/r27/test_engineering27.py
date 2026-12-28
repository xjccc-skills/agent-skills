"""Acceptance tests for the isolated interface, migration and artifact projects."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import engineering27 as eng


# Hand-worked visible outputs in case order. Intermediate rows are also checked
# against the application, including the persisted values after reopening.
VISIBLE = (
    ([15, 5, -22, 75], [15, -5, -23, 75]),
    ([0, 2, 10, 4], [3, 1, 4, 0]),
    ([3, 3, 2, 3], [3, 2, 3, 1]),
    ([-1, -1, -1, -1], [-1, 4, 2, 2]),
    ([45, -75, 0, 90], [15, -45, 0, 90]),
    ([4, 12, -8, 12], [-3, 7, -11, 9]),
    ([7, 5, 8, 8], [1, 5, 8, -2]),
    ([12, 66, 0, 100], [13, 67, 0, 100]),
    ([4, 1, 0, 9], [4, 1, 0, 9]),
    ([3, 0, 2, 0], [1, 4, 1, 0]),
    ([0, 0, 0, 0], [-2, 3, 5, 0]),
    ([1, -2, 7, 10], [0, -7, 4, 9]),
)


def changed(task, **edits):
    answer = deepcopy(eng.REFERENCE[task])
    answer["edits"].update(edits)
    return eng.check(task, answer)


class Projects(unittest.TestCase):
    def test_visible_fixtures_and_reference(self):
        self.assertEqual(eng.TASKS, [f"eng{i}" for i in range(1, 13)])
        self.assertEqual(len({eng.question(t).splitlines()[0] for t in eng.TASKS}), 12)
        for task, (old, new) in zip(eng.TASKS, VISIBLE, strict=True):
            with self.subTest(task=task):
                body = eng.question(task)
                project = eng.PROJECTS[task]
                ref = eng.REFERENCE[task]
                self.assertNotRegex(body, r"R2\d|\beng\d+\b|hidden\.|public\.")
                for name, value in project.old.items():
                    text = value if type(value) is str else json.dumps(value)
                    self.assertIn(f"- `{name}` 为 `{text}`", body)
                self.assertIn(json.dumps(project.sample), body)
                self.assertEqual(ref["before"], old)
                self.assertEqual(ref["trace"][-1], new)
                checks = eng.check(task, ref)
                self.assertTrue(all(v is True for v in checks.values()), checks)
                with TemporaryDirectory() as folder:
                    root = Path(folder)
                    for edits in ({}, ref["edits"]):
                        files = eng._checkout(root, project, edits)
                        stages = eng._formulas(project, files)
                        if project.stages == eng.WIRE:
                            trace = eng._wire(root, files, stages, project.sample)
                        elif project.stages == eng.DB:
                            name = "new.db" if edits else "old.db"
                            trace = eng._database(root, name, files, stages, project.sample)
                        else:
                            trace = eng._export(root, files, stages, project.sample)
                        if edits:
                            self.assertEqual(trace, ref["trace"])
                        else:
                            self.assertEqual(trace[-1], old)
                        for name in files:
                            saved = json.loads((root / name).read_text(encoding="utf-8"))
                            self.assertEqual(saved, {"active": edits.get(name, project.old[name]), "local": "keep"})

    def test_each_edit_has_an_independent_witness(self):
        for task, ref in eng.REFERENCE.items():
            for name in ref["edits"]:
                with self.subTest(task=task, name=name):
                    attempt = deepcopy(ref)
                    del attempt["edits"][name]
                    checks = eng.check(task, attempt)
                    self.assertFalse(checks.pop("hidden.repair.scope"))
                    self.assertFalse(all(checks.values()))

    def test_equivalent_patch_and_scope(self):
        self.assertTrue(all(changed("eng1", **{"send.json": "-k+v"}).values()))
        extra = changed("eng1", **{"api.json": "v-v%15"})
        self.assertFalse(extra.pop("hidden.repair.scope"))
        self.assertTrue(all(extra.values()))

    def test_diagnosis_and_trace_are_scored_independently(self):
        attempt = deepcopy(eng.REFERENCE["eng3"])
        attempt["before"][0] = -1
        attempt["trace"][1][0] = -1
        checks = eng.check("eng3", attempt)
        self.assertFalse(checks.pop("public.diagnosis"))
        self.assertFalse(checks.pop("hidden.evidence.trace"))
        self.assertTrue(all(checks.values()))

    def test_shape_and_file_boundary(self):
        with self.assertRaises(ValueError):
            eng.question("../eng1")
        for key in ("../plan.json", "/send.json", "api.json/..", "send.json.local", "plan.json"):
            with self.assertRaises(ValueError):
                changed("eng1", **{key: "1"})
        for item in (["value", "value"], ["step", True], "value", [], {"local": "overwrite"}):
            with self.assertRaises(ValueError):
                changed("eng1", **{"send_fields.json": item})
        for expr in ("v if True else open('file')", "v.real", "v#x", "v\n", "v" * 501,
                     "+".join(["v"] * 45), True, None):
            with self.assertRaises(ValueError):
                changed("eng1", **{"send.json": expr})
        for field, value in (("extra", 1), ("trace", []), ("before", [True, 5, -22, 75]),
                             ("before", [None, 5, -22, 75]), ("edits", [])):
            with self.assertRaises(ValueError):
                eng.check("eng1", {**eng.REFERENCE["eng1"], field: value})

    def test_swapped_fields_can_cancel_only_in_the_closed_pair(self):
        both = changed("eng1", **eng.SWAPPED)
        self.assertTrue(both["public.repair.sample"])
        self.assertFalse(both["hidden.repair.join"])
        for key in eng.ALIGNED:
            self.assertFalse(both["hidden.repair." + key])
            one = changed("eng1", **{key: eng.SWAPPED[key]})
            self.assertTrue(all(one["hidden.repair." + name] for name in eng.WIRE))
            self.assertFalse(one["public.repair.sample"])

    def test_null_zero_ties_and_out_of_band_values(self):
        for task, name, expr in (
            ("eng4", "web.json", "k-1-v%k if v else -1"),
            ("eng2", "api.json", "(2*v+k)//(2*k)"),
            ("eng8", "read.json", "(200*max(0,v)+k)//(2*k)"),
            ("eng3", "send.json", "v+k-1-2*(v%k) if v<4294967296 else 0"),
        ):
            with self.subTest(task=task, name=name):
                self.assertFalse(changed(task, **{name: expr})["hidden.repair." + name])

    def test_large_steps_expose_clipped_values(self):
        for task, name, expr in (
            ("eng2", "send.json", "2*v-min(k,255)"),
            ("eng5", "copy.json", "(v-min(k,360))//60"),
            ("eng4", "send.json", "None if v is None else max(-min(k,127),min(k,v))"),
            ("eng10", "export.json", "v%(2*(k%4294967296))"),
        ):
            with self.subTest(task=task, name=name):
                checks = changed(task, **{name: expr})
                self.assertTrue(checks["public.repair.sample"])
                self.assertFalse(checks["hidden.repair." + name])
                self.assertFalse(checks["hidden.repair.join"])

    def test_persisted_schema_data_version_and_rollback(self):
        project = eng.PROJECTS["eng5"]
        with TemporaryDirectory() as folder:
            for stage in (None, "begin", "schema", "copy", "version"):
                path = Path(folder) / f"{stage}.db"
                result = eng._migrate(path, eng.TRANSACTION, project.spec[0], project.sample, stage)
                with closing(sqlite3.connect(path)) as db:
                    self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1 if stage else 2)
                    self.assertEqual(db.execute("SELECT v,k FROM source ORDER BY id").fetchall(),
                                     list(map(tuple, project.sample)))
                    if stage:
                        self.assertIs(result, True)
                        self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='result'").fetchone())
                    else:
                        self.assertEqual(db.execute("SELECT v,k FROM result ORDER BY id").fetchall(),
                                         [(0, 15), (-1, 15), (-1, 60), (1, 30)])

    def test_non_atomic_mutations_and_misordered_version(self):
        for task in ("eng5", "eng7", "eng8"):
            checks = changed(task, **{"plan.json": eng.PROJECTS[task].old["plan.json"]})
            self.assertTrue(checks["public.repair.sample"])
            self.assertFalse(checks["hidden.repair.rollback"])
        early = changed("eng5", **{"plan.json": ["begin", "version", "schema", "copy", "commit"]})
        self.assertTrue(early["hidden.repair.rollback"])
        self.assertFalse(early["hidden.repair.order"])
        bad = changed("eng5", **{"plan.json": ["begin", "copy", "schema", "version", "commit"]})
        self.assertFalse(bad["public.repair.sample"])

    def test_consumed_success_is_insufficient_for_release(self):
        project = eng.PROJECTS["eng9"]
        old = {name: project.old[name] for name in eng.EXPORT}
        for patch in (old, {"columns.json": project.old["columns.json"]}):
            checks = changed("eng9", **patch)
            self.assertTrue(checks["public.repair.sample"])
            self.assertFalse(checks["hidden.artifact.bytes"])
            self.assertFalse(checks["hidden.artifact.publish"])
        self.assertFalse(changed("eng9", **old)["hidden.repair.import.json"])

    def test_complete_bytes_and_release_policy(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            project = eng.PROJECTS["eng9"]
            eng._export(root, project.patch, project.spec, [(-4, 5), (1, 8), (0, 7)])
            expected = ('"id","name","value","step"\n"0","单,号","20","5"\n'
                        '"1","称""谓","8","8"\n"2","分\n行","0","7"\n')
            self.assertEqual((root / "report.csv").read_bytes(), expected.encode("utf-8"))
        for task in ("eng9", "eng10", "eng11", "eng12"):
            self.assertFalse(changed(task, **{"publish.json": "v>=15"})["hidden.repair.policy.hold"])
            self.assertFalse(changed(task, **{"publish.json": "False"})["hidden.repair.policy.release"])
            checks = changed(task, **{"publish.json": "v==15"})
            self.assertEqual(checks["hidden.artifact.empty"], task in ("eng10", "eng12"))

    def test_policy_checks_sample_and_hidden_batch_sizes(self):
        for size in (len(eng.PROJECTS["eng9"].sample), len(eng._integers("eng9"))):
            with self.subTest(size=size):
                reject = changed("eng9", **{"publish.json": f"v==15 and k>0 and k!={size}"})
                self.assertFalse(reject["hidden.repair.policy.release"])
                accept = changed("eng9", **{"publish.json": f"v==15 and k>0 or v==31 and k=={size}"})
                self.assertFalse(accept["hidden.repair.policy.hold"])
        invalid = changed("eng9", **{"publish.json": "1//0"})
        self.assertFalse(any(key.startswith(("hidden.hold.", "hidden.release")) for key in invalid))

    def test_runtime_errors_preserve_denominators(self):
        for task, name, expr in (("eng1", "send.json", "v//0"), ("eng6", "copy.json", "9999999999999999999999"),
                                 ("eng9", "export.json", "None"), ("eng10", "publish.json", "v//k"),
                                 ("eng11", "import.json", "True")):
            with self.subTest(task=task, name=name):
                checks = changed(task, **{name: expr})
                self.assertEqual(checks.keys(), eng.check(task, eng.REFERENCE[task]).keys())
                self.assertFalse(all(checks.values()))


if __name__ == "__main__":
    unittest.main()
