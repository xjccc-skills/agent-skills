"""Offline checks of the public examples, independent witnesses and release decisions."""
import json
from pathlib import Path
import unittest

from review_evidence import REFERENCE, grade


def failed(task, **changes):
    checks = grade(task, {**REFERENCE[task], **changes})
    return {name for name, passed in checks.items() if not passed}


class ReviewEvidenceTests(unittest.TestCase):
    def test_reference_and_public_template_have_same_checks(self):
        for task, answer in REFERENCE.items():
            path = Path(__file__).with_name("cases") / (task + ".md")
            template = json.loads(path.read_text(encoding="utf-8").split("```json\n")[-1].split("```")[0])
            self.assertIs(template["ready"], False)
            checks = grade(task, answer)
            self.assertTrue(all(passed is True for passed in checks.values()), task)
            self.assertEqual(len(checks), 7 if task.startswith("review") else 5)
            self.assertEqual(sum(k.startswith("public.") for k in checks), 1)
            empty = grade(task, template["answer"])
            self.assertEqual(empty.keys(), checks.keys())
            self.assertFalse(all(empty.values()))

    def test_independent_counterexamples(self):
        # Single-edit outputs recorded from the fixed programs in the prompts.
        traces = {
            "review1": ([3, 2, 1, 1, 1, 1], dict(
                B=[1, 2, 1, 1, 1, 1], D=[3, 3, 1, 1, 2, 1], F=[3, 2, 2, 2, 1, 2])),
            "review2": ([-1, -1, 20, 2, -4, 1], dict(
                A=[0, 1, 20, 1, 0, 0], D=[2, -1, 20, 2, -4, 7], E=[0, 0, 20, 2, -4, 1])),
            "review3": ([5, 6, 16, 2, 0, 11], dict(
                B=[4, 6, 16, 0, 0, 11], C=[5, 3, 16, 2, 0, 6],
                D=[5, 6, 9, 2, 0, 6], F=[4, 6, 16, 1, 0, 11])),
            "review4": ([-1, -1, 3, 2, 1, 9], {}),
        }
        for task, (before, edits) in traces.items():
            self.assertEqual(set(REFERENCE[task]["findings"]), set(edits))
            for label in "ABCDEF":
                for i, (old, new) in enumerate(zip(before, edits.get(label, before)), 1):
                    with self.subTest(task=task, label=label, i=i):
                        findings = {**REFERENCE[task]["findings"], label: [i, old, new]}
                        kind = "hit" if label in edits else "clean"
                        error = {f"hidden.{kind}.{label}"}
                        self.assertEqual(failed(task, findings=findings), set() if old != new else error)
                        findings[label] = [i, old, new + 100]
                        self.assertEqual(failed(task, findings=findings), error)

    def test_missed_defects_do_not_cancel_false_positives(self):
        findings = dict(REFERENCE["review1"]["findings"])
        del findings["B"]
        findings["C"] = [3, 1, 2]
        self.assertEqual(failed("review1", findings=findings), {"hidden.hit.B", "hidden.clean.C"})
        # The negative empty result was already present before edit B.
        self.assertEqual(failed("review4", findings={"B": [1, 0, -1]}), {"hidden.clean.B"})
        self.assertEqual(failed("review4", preview=-1), {"public.preview"})

    def test_decision_is_independent_of_evidence_order_and_material_count(self):
        for task in ("proof1", "proof2", "proof3"):
            answer = REFERENCE[task]
            self.assertEqual(failed(task, count=0), {"public.count"})
            reordered = {k: ids[::-1] for k, ids in answer["evidence"].items()}
            self.assertFalse(failed(task, evidence=reordered))
            decision_error = "hidden.release" if task == "proof3" else "hidden.hold.release"
            self.assertEqual(failed(task, release=task != "proof3"), {decision_error})

    def test_plans_invalid_supersession_and_stale_receipts(self):
        for task, field, ids in (("proof1", "upgrade", [4, 5]), ("proof1", "restore", [7, 8]),
                                 ("proof2", "digest", [5, 10]), ("proof2", "rows", [1, 4]),
                                 ("proof3", "links", [3, 4, 10]), ("proof3", "text", [1, 2, 6])):
            evidence = {**REFERENCE[task]["evidence"], field: ids}
            self.assertEqual(failed(task, evidence=evidence), {f"hidden.evidence.{field}"})

    def test_no_type_coercion_or_out_of_domain_data(self):
        for finding in ([], {"AB": [1, 3, 1]}, {"B": [7, 3, 1]}, {"B": [1, 3]},
                        {"B": [1, 3, True]}, {"B": [1, 3, 1.0]}, {"B": "1,3,1"}):
            with self.assertRaises(ValueError):
                failed("review1", findings=finding)
        for ids in (["1"], [[1]], [1, 1], [True, 3], [11], [0], "1"):
            with self.assertRaises(ValueError):
                failed("proof1", evidence=dict(fresh=ids, upgrade=[], restore=[]))
        for task, answer in (("unknown", {}), ("review2", None), ("proof2", {}),
                             ("review3", dict(REFERENCE["review3"], preview=False)),
                             ("proof1", dict(REFERENCE["proof1"], release=0)),
                             ("proof2", dict(REFERENCE["proof2"], evidence={"rows": []})),
                             ("proof3", dict(REFERENCE["proof3"], count=8.0)),
                             ("proof3", dict(REFERENCE["proof3"], extra=True))):
            with self.assertRaises(ValueError):
                grade(task, answer)


if __name__ == "__main__":
    unittest.main()
