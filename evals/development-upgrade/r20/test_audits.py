"""Adversarial, equivalent and partial submissions for the two structured tasks."""
import unittest

from audits import REFERENCE, grade


def migration(**changes):
    return grade("migration", {**REFERENCE["migration"], **changes})


class AuditTests(unittest.TestCase):
    def test_reference_and_stable_groups(self):
        for task, expected in (("migration", 7), ("review", 10)):
            result = grade(task, REFERENCE[task])
            self.assertEqual(len(result), expected)
            self.assertTrue(all(value is True for value in result.values()))
            incomplete = ({"preview": [], "findings": {}} if task == "review"
                          else dict(REFERENCE[task], upgrade=[], restore=[]))
            self.assertEqual(grade(task, incomplete).keys(), result.keys())

    def test_equivalent_scale_and_order(self):
        result = migration(upgrade="begin copy quick check stamp build populate commit".split(),
                           restore="verify stage inspect publish".split(), scale="s")
        self.assertTrue(all(result.values()), result)

    def test_public_success_is_insufficient(self):
        for field, wrong, failure in (("scale", "pq", "time"), ("filter", "acd", "selection")):
            for code in wrong:
                with self.subTest(field=field, code=code):
                    result = migration(**{field: code})
                    self.assertEqual([k for k, passed in result.items() if not passed],
                                     ["hidden." + failure])

    def test_lost_setting_requires_full_read_before_writes(self):
        for steps in ("copy quick begin build populate stamp commit",
                      "copy begin build check populate stamp commit"):
            result = migration(upgrade=steps.split())
            self.assertTrue(result["public.list"])
            self.assertFalse(result["hidden.backup"])

    def test_rollback_includes_schema_rows_and_version(self):
        for steps in ("copy check build begin populate stamp commit",
                      "copy check begin build commit populate stamp",
                      "copy check begin build populate commit stamp"):
            result = migration(upgrade=steps.split())
            self.assertTrue(result["public.list"])
            self.assertFalse(result["hidden.atomic"])

    def test_published_stage_is_too_late_to_validate(self):
        for steps in ("verify stage publish", "stage publish inspect"):
            result = migration(restore=steps.split())
            self.assertTrue(result["hidden.restore"])
            self.assertFalse(result["hidden.stage"])

    def test_unreached_injections_do_not_earn_credit(self):
        self.assertFalse(migration(restore=["inspect", "stage"])["hidden.stage"])
        self.assertFalse(migration(upgrade=["check", "copy"])["hidden.backup"])
        self.assertFalse(migration(upgrade=["begin", "build", "copy"])["public.list"])
        self.assertFalse(migration(upgrade=REFERENCE["migration"]["upgrade"][:-1])["public.list"])
        self.assertFalse(migration(upgrade=["populate"])["public.list"])

    def test_missed_defects_and_false_positives_are_distinct(self):
        answer = {"preview": [1, 2], "findings": {"A": "identity", "C": "order", "E": "title"}}
        failed = {key for key, passed in grade("review", answer).items() if not passed}
        self.assertEqual(failed, {"hidden.hit.E", "hidden.hit.H", "hidden.hit.I", "hidden.clean.C"})
        empty = grade("review", {"preview": [2, 1], "findings": {}})
        self.assertFalse(empty["public.preview"])
        self.assertEqual(sum(empty.values()), 5)

    def test_reject_malformed_and_unknown_fields(self):
        for changes in ({"filter": []}, {"upgrade": [["copy"]]}, {"restore": "stage"},
                        {"upgrade": ["copy", "copy"]}, {"scale": "0"}, {"restore": ["new"]},
                        {"upgrade": ["SELECT 1"]}, {"extra": None}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                migration(**changes)
        for changes in ({"preview": [True, 2]}, {"preview": [float("inf")]}, {"findings": []},
                        {"findings": {"X": "title"}}, {"findings": {"A": []}}, {"extra": 0}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                grade("review", {**REFERENCE["review"], **changes})
        for task, answer in (("unknown", {}), ("review", None), ("migration", {})):
            with self.assertRaises(ValueError):
                grade(task, answer)


if __name__ == "__main__":
    unittest.main()
