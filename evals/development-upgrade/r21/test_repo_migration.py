"""Local replay of migration interruptions and frozen cross-module regressions."""
import json
from pathlib import Path
import unittest

import repo_migration as cases


def failed(task, **changes):
    checks = cases.grade(task, {**cases.REFERENCE[task], **changes})
    return {key for key, passed in checks.items() if not passed}


class ReplayTests(unittest.TestCase):
    def test_reference_and_templates(self):
        for task, answer in cases.REFERENCE.items():
            path = Path(__file__).with_name("cases") / (task + ".md")
            template = json.loads(path.read_text(encoding="utf-8").split("```json\n")[-1].split("```")[0])
            self.assertIs(template["ready"], False)
            self.assertEqual(template["answer"].keys(), answer.keys())
            checks = cases.grade(task, answer)
            self.assertTrue(all(x is True for x in checks.values()), task)
            self.assertEqual(sum(k.startswith("public.") for k in checks), 2)
            self.assertTrue(any(k.startswith("hidden.") for k in checks))
            wrong = {"failure": "verify"} if task == "repo1" else {"before": []}
            self.assertEqual(failed(task, **wrong), {"public.diagnosis"})

    def test_equivalent_repairs(self):
        self.assertFalse(failed("db1", winner="anti_join"))
        self.assertFalse(failed("db2", guard="changed"))
        self.assertFalse(failed("db2", steps=["open", "mark", "reserve", "apply", "close"]))
        self.assertFalse(failed("db3", steps=["off", "begin", "stamp", "build", "copy", "drop",
                                             "rename", "index", "check", "commit", "on"]))
        self.assertFalse(failed("repo1", proof="typed"))
        self.assertFalse(failed("repo3", key="typed"))

    def test_original_faults(self):
        old = dict(group="key", winner="id", tombstones="before", publish="reset")
        self.assertEqual(cases._rebuild(old, cases.HISTORY), cases.REFERENCE["db1"]["before"])
        old = dict(expected="wire", proof="wire", feedback="proof")
        self.assertEqual(cases._handoff(old, "mg", 17000, {"mg": 17000}, retry=True),
                         cases.REFERENCE["repo1"]["failure"])
        old = dict(identity="text", reserve="first", path="exists", failure="keep")
        link = (True, "a", "link", "no test", "add it", "minor", False, True)
        self.assertEqual(cases._intake(old, [cases.BAD, cases.ISSUE, cases.OTHER, link]),
                         cases.REFERENCE["repo2"]["before"])
        old = dict(prior="origin", admit="safe", key="tuple", budget="offers")
        outcomes = {"[0,0]": "1000", "[1,0]": "1100", "[0,1]": "1010", "[1,1]": "1111"}
        kept, _ = cases._refine(old, ((0, 1), (0, 1)), outcomes, 3)
        self.assertEqual(json.loads(kept), cases.REFERENCE["repo3"]["before"])

    def test_snapshot_obsolete_rows_and_transaction(self):
        self.assertEqual(failed("db1", publish="outside"), {"hidden.recovery"})
        self.assertEqual(failed("db1", publish="replace"), {"hidden.replace"})
        self.assertIn("hidden.order", failed("db1", winner="revision_first"))
        self.assertIn("hidden.deletion", failed("db1", tombstones="before"))

    def test_checkpoint_observable_after_close_and_reopen(self):
        self.assertIn("hidden.cross_tenant", failed("db2", identity="event"))
        self.assertIn("public.duplicates", failed("db2", guard="exists"))
        self.assertIn("public.duplicates", failed("db2", steps=["open", "reserve", "mark", "apply", "close"],
                                                  guard="changed"))
        self.assertIn("hidden.debit", failed("db2", steps=["open", "reserve", "close", "apply", "mark"]))
        self.assertIn("hidden.checkpoint", failed("db2", steps=["mark", "open", "reserve", "apply", "close"]))

    def test_swap_cascade_dirty_data_and_cleanup(self):
        steps = cases.REFERENCE["db3"]["steps"]
        self.assertIn("public.swap", failed("db3", steps=["begin", "off", *steps[2:]]))
        self.assertIn("hidden.atomic", failed("db3", failure="on_rollback"))
        self.assertIn("hidden.collision", failed("db3", failure="commit_on"))
        self.assertIn("hidden.orphan", failed("db3", steps=[*steps[:7], "stamp", "commit", "on", "check"]))
        # Creating the index on the old table before DROP silently destroys it.
        self.assertIn("public.swap", failed("db3", steps=[*steps[:4], "index", *steps[4:6], *steps[7:]]))

    def test_protocol_proof_does_not_replace_raw_messages(self):
        self.assertEqual(failed("repo1", proof="loose"), {"hidden.types"})
        self.assertIn("hidden.wire", failed("repo1", proof="mass"))
        self.assertIn("hidden.independent", failed("repo1", feedback="copy"))
        self.assertIn("public.unit_retry", failed("repo1", feedback="proof"))

    def test_intake_independent_paths_and_duplicate_handling(self):
        self.assertEqual(failed("repo2", path="exists"), {"hidden.paths"})
        self.assertEqual(failed("repo2", identity="raw"), {"hidden.duplicate"})
        self.assertIn("hidden.anchors", failed("repo2", identity="text"))
        self.assertIn("public.recovery", failed("repo2", reserve="first"))

    def test_search_budget_type_and_prior(self):
        self.assertEqual(failed("repo3", budget="offers"), {"hidden.revisit"})
        self.assertEqual(failed("repo3", budget="valid"), {"hidden.invalid"})
        self.assertEqual(failed("repo3", prior="last"), {"hidden.last"})
        self.assertEqual(failed("repo3", key="tuple"), {"hidden.typed"})
        self.assertEqual(failed("repo3", admit="count"), {"hidden.tradeoff"})

    def test_no_scripts_duplicate_steps_or_coerced_values(self):
        for task, changes in (("db1", dict(group="drop table live")), ("db1", dict(before=[4, True])),
                              ("db2", dict(steps=["open"] * 5)), ("db3", dict(steps=[{}])),
                              ("repo1", dict(proof="eval()")), ("repo2", dict(before=[None])),
                              ("repo3", dict(prior=[])), ("repo3", dict(extra="unknown"))):
            with self.assertRaises(ValueError):
                failed(task, **changes)
        for task, answer in (([], {}), ("unknown", {}), ("db3", {}), ("repo2", None)):
            with self.assertRaises(ValueError):
                cases.grade(task, answer)
