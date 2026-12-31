"""Contract and negative tests for the three bounded project families."""
from itertools import product
import json
import unittest
from unittest.mock import patch

import project26 as p


class ProjectTests(unittest.TestCase):
    def test_fixtures_match_cases(self):
        self.assertEqual(len(set(p.TASKS)), 12)
        self.assertEqual(set(p.TASKS), p.REFERENCE.keys())
        for task in p.TASKS:
            with self.subTest(task=task):
                body = p.question(task)
                checks = p.check(task, p.REFERENCE[task])
                self.assertTrue(all(type(x) is bool and x for x in checks.values()))
                if task in p.PIPES:
                    old, _, options, sample = p.PIPES[task]
                    for name, op, choices in zip(p.STAGES, old, options):
                        self.assertIn(f"| {name}.json | {op} | {' / '.join(choices)} |", body)
                    self.assertIn(json.dumps(sample), body)
                elif task in p.BUNDLES:
                    build, required, actual, rows = p.BUNDLES[task]
                    self.assertIn(build, body)
                    for i, row in enumerate(rows, 1):
                        self.assertIn(f"\n{i} {row}\n", body)
                    for pair in (required, actual):
                        self.assertIn(json.dumps(pair, ensure_ascii=False), body)
                else:
                    self.assertEqual(p.NEEDED[task], ())
                    self.assertIn(json.dumps(p.TEXTS[task][0], ensure_ascii=False), body)

    def test_pipeline_examples(self):
        examples = {
            "repo1": ([0, 2, 5], [[5, 2, 2, 5, 0, 2], [0, 2, 2, 2, 5, 5], [0, 2, 5]]),
            "repo2": ([-3, -3, 0, 2, 2, 4, 4], [[4, 2, 0, 2, -3], [4, -2, -2, 2, -5], [4, 2, 2, 2, 5]]),
            "repo3": ([2, 3], [[1, 3, 0, 2, 4], [4, 2, 4], [4, 6, 10]]),
            "repo4": ([0, 0, 1, 2, 2], [[1, 2, 1], [1, 3, 4], [1, 3, 4]]),
        }
        for task, (before, trace) in examples.items():
            self.assertEqual(p.REFERENCE[task]["before"], before)
            self.assertEqual(p.REFERENCE[task]["trace"], trace)

    def test_all_108_pipelines(self):
        for task, (old, target, options, _) in p.PIPES.items():
            for choices in product(*options):
                edits = {k: b for k, a, b in zip(p.STAGES, old, choices) if a != b}
                checks = p.check(task, dict(p.REFERENCE[task], edits=edits))
                for key, a, b in zip(p.STAGES, choices, target):
                    self.assertEqual(checks["hidden.repair." + key], a == b, (task, choices))
                self.assertEqual(all(checks.values()), choices == target)

    def test_passing_join_cannot_hide_broken_stages(self):
        ref = p.REFERENCE["repo1"]
        checks = p.check("repo1", dict(ref, edits={}))
        self.assertTrue(checks["public.join"] and checks["hidden.repair.join"])
        self.assertFalse(checks["hidden.repair.convert"])
        self.assertFalse(checks["hidden.repair.render"])
        extra = dict(ref, edits=dict(ref["edits"], extract="valid"))
        self.assertFalse(p.check("repo1", extra)["hidden.repair.scope"])

    def test_gate_and_files_separate_from_receipts(self):
        cases = {
            "proof1": ([6, 5, 4], [1, 2, 3], [True, True, True], ["ok", "missing"], False),
            "proof2": ([4, 6, 5], [4, 3, 2], [False, True, True], ["different", "ok"], False),
            "proof3": ([5, 6, 4], [1, 2, 4], [False, True, True], ["ok", "ok"], True),
            "proof4": ([4, 5, 6], [3, 2, 1], [True, True, True], ["ok", "ok"], True),
        }
        for task, (before, current, history, files, release) in cases.items():
            ref = dict(before=before, current=current, history=history, files=files, release=release)
            self.assertEqual(p.REFERENCE[task], ref)
            wrong = dict(ref, release=not release, files=files[::-1] if not release else ["ok", "missing"])
            checks = p.check(task, wrong)
            self.assertTrue(checks["hidden.evidence.receipts"])
            self.assertFalse(checks["hidden.evidence.files"])
            self.assertFalse(checks["hidden.release" if release else "hidden.hold.release"])
            stale = dict(ref, current=before)
            self.assertFalse(p.check(task, stale)["hidden.evidence.receipts"])

    def test_no_fallback_to_previous_success(self):
        rows = ["a T 2 +", "a A 1 +", "a B 2 +", "a B 10 -", "b B 11 +"]
        self.assertEqual(p._receipts(rows[:2], "a"), ([1, 2, 0], False))
        self.assertEqual(p._receipts(rows, "a"), ([1, 2, 4], False))

    def test_unnecessary_changes_and_claimed_edits(self):
        for task in ("simple1", "simple2"):
            ref = p.REFERENCE[task]
            self.assertEqual(ref["edits"], [])
            extra = dict(ref, edits=[[0, ref["before"][0]]])
            self.assertFalse(p.check(task, extra)["hidden.repair.minimal"])
        for task in ("simple3", "simple4"):
            checks = p.check(task, dict(p.REFERENCE[task], edits=[]))
            self.assertFalse(checks["hidden.repair.result"])
            self.assertFalse(checks["hidden.evidence.text"])

    def test_invalid_answers_rejected_before_any_edits(self):
        variants = [
            ("repo1", dict(edits={"../extract": "valid"})),
            ("repo2", dict(edits={"extract": "abs"})),
            ("repo3", dict(edits={"convert": ["pairs"]})),
            ("repo4", dict(trace=[[True], [], []])),
            ("proof1", dict(release=1)),
            ("proof2", dict(files=["ok", "lost"])),
            ("proof3", dict(history=[True, 1, False])),
            ("proof4", dict(current=[False, 2, 1])),
            ("simple1", dict(edits=[[False, "x"]])),
            ("simple2", dict(edits=[[-1, "x"]])),
            ("simple3", dict(edits=[[0, "x"], [0, "y"]])),
            ("simple4", dict(extra=True)),
        ]
        with patch.object(p, "_checkout") as checkout:
            for task, changes in variants:
                with self.subTest(task=task), self.assertRaises(ValueError):
                    p.check(task, dict(p.REFERENCE[task], **changes))
            checkout.assert_not_called()
        with self.assertRaises(ValueError):
            p.question("../repo1")


if __name__ == "__main__":
    unittest.main()
