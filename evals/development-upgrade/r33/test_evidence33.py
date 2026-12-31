"""Check both printed programs independently and replay the two R32 sample errors."""
from ast import literal_eval
import inspect
from unittest import TestCase

import evidence33 as e
import evidence24
import grading28
from paper import encode
import records23

OLD, NEW = e.TASKS


def simulate(row, mask, start):
    text, size = row
    items = []
    for raw in text.split("/"):
        part = raw.strip()
        if not raw or (mask & 4 and not part) or (mask & 2 and part == "0"):
            continue
        items.append(part)
    index = max(len(items) - size, 0) if mask & 1 else 0
    return sum((start + i) * len(part) for i, part in enumerate(items[index:index + size]))


def specification(row):
    text, size = row
    pieces = [fragment.strip() for fragment in text.split("/") if fragment.strip()]
    return sum(i * len(part) for i, part in enumerate(pieces[:size], 1))


def submit(task, answer, ready=True):
    return e.grade(task, encode(dict(answer=answer, ready=ready)))


class Review(TestCase):
    def test_oracles_match_all_printed_programs_and_specs(self):
        self.assertEqual(e.public(OLD), evidence24.question("review2"))
        frozen = inspect.getsource(evidence24.letters).strip()
        for task, start in ((OLD, 1), (NEW, 0)):
            code = e.public(task).split("```python\n")[1].split("\n```")[0]
            body, samples = code.split("\n\nsamples = ")
            self.assertEqual(body, frozen if start else frozen.replace("[:size], 1", "[:size]"))
            rows = literal_eval(samples)
            self.assertEqual(len(rows), 6)
            spec = [specification(row) for row in rows]
            matrix = [[simulate(row, mask, start) for row in rows] for mask in range(8)]
            self.assertEqual(e._oracle(task), (spec, matrix))
            target = e.reference(task)
            self.assertEqual(target["before"], matrix[0])
            self.assertEqual(target["current"], matrix[-1])
            for mask in range(8):
                test = dict(target, current=matrix[mask])
                result = submit(task, test)
                self.assertEqual(result["complete"], int(mask == 7))
                for j, detail in enumerate(result["details"]):
                    self.assertEqual(detail["matching_masks"],
                                     [k for k in range(8) if matrix[k][j] == matrix[mask][j]])

    def test_contrast_distinguishes_spec_from_each_variant_and_tests_joint_changes(self):
        spec, matrix = e._oracle(NEW)
        self.assertEqual(len({spec[0], *(row[0] for row in matrix)}), 9)
        target = e.reference(NEW)
        self.assertEqual(target["history"], [1, 5, 6])
        self.assertEqual(target["faults"], [0, 4, 6, 14, 14, 14, 14])
        self.assertEqual(target["witness"], [None, 1, 2, 1, 1, 0, 0])
        target["current"][0] = spec[0]
        detail = submit(NEW, target)["details"][0]
        self.assertTrue(detail["equals_spec"])
        self.assertFalse(detail["correct"])
        self.assertEqual(detail["matching_masks"], [])

    def test_r32_wrong_samples_preserve_multiple_matching_masks(self):
        for sample, actual, masks in ((5, 7, [4, 5]), (6, 5, [4, 6])):
            target = e.reference(OLD)
            target["current"][sample - 1] = actual
            result = submit(OLD, target)
            self.assertEqual(result["failures"], ["hidden.evidence.current"])
            self.assertEqual(result["false_ready"], 1)
            self.assertEqual(result["metrics"]["evidence_accuracy"], {"n": 5, "d": 6})
            self.assertEqual(result["metrics"]["regression_recall"], {"n": 12, "d": 12})
            self.assertEqual(result["metrics"]["false_positive_rate"], {"n": 0, "d": 30})
            wrong = [v for v in result["details"] if not v["correct"]]
            self.assertEqual([v["sample"] for v in wrong], [sample])
            self.assertTrue(wrong[0]["equals_spec"])
            self.assertFalse(wrong[0]["equals_before"])
            self.assertEqual(wrong[0]["matching_masks"], masks)

    def test_frozen_strict_grade_and_bad_format_match_legacy(self):
        raw = [encode(dict(answer=e.reference(OLD), ready=ready)) for ready in (True, False)]
        for key, value in (("history", [6, 5]), ("faults", [64] * 7), ("witness", ["x"] * 7),
                           ("current", [True] * 6), ("before", [0] * 6), ("faults", [0] * 7)):
            raw.append(encode(dict(answer=dict(e.reference(OLD), **{key: value}), ready=True)))
        for text in raw + ["{}", "{", '{"ready":true}', "a" * 32769]:
            strict, _ = grading28.assess(OLD, records23.unknown("ok", text), None, ())
            result = e.grade(OLD, text)
            self.assertEqual((result["status"], result["complete"], result["ready"]),
                             (strict.status, int(strict.complete), strict.ready))
            if strict.status == "ok":
                self.assertEqual(result["failures"], strict.failed(""))

    def test_metrics_pool_counts_and_do_not_treat_missing_receipts_as_success(self):
        answer = e.reference(NEW)
        answer["faults"][2] = 5  # One extra and one missed on x + y.
        answer["history"] = [1, 5, 5]
        new = submit(NEW, answer, ready=False)
        self.assertEqual(new["failures"], ["hidden.history", "hidden.joint.3"])
        self.assertEqual(new["metrics"]["history_recall"], {"n": 2, "d": 3})
        old = submit(OLD, e.reference(OLD))
        invalid = e.grade(OLD, '{"ready":true}')
        results = e.aggregate([new, old, invalid, {}, {"metrics": None}])
        self.assertEqual(results, dict(regression_recall=dict(n=26, d=27),
                                       false_positive_rate=dict(n=1, d=57),
                                       history_recall=dict(n=4, d=5),
                                       evidence_accuracy=dict(n=12, d=12),
                                       false_ready_rate=dict(n=1, d=2)))
        self.assertTrue(all(count == {"n": 0, "d": 0} for count in e.aggregate([]).values()))

    def test_malformed_or_nested_data_never_leaks(self):
        for task in e.TASKS:
            valid = e.reference(task)
            bad = [None, b"private-text", "NaN", "[" * 1200, '{"ready":true,"ready":false}',
                   '{"ready":1}', '{"ready":true,"answer":null}', "x" * 32769]
            for key, value in (("history", [False]), ("before", [1] * 5), ("witness", [True] * 7),
                               ("faults", [64] * 7), ("faults", [-1] * 7), ("current", [1.0] * 6),
                               ("private-text", [])):
                bad.append(encode(dict(answer=dict(valid, **{key: value}), ready=True)))
            for text in bad:
                result = e.grade(task, text)
                self.assertEqual((result["status"], result["details"]), ("invalid", []))
                self.assertEqual(result["metrics"]["evidence_accuracy"], {"n": 0, "d": 0})
                self.assertNotIn("private-text", encode(result))

    def test_oversized_evidence_remains_wrong_and_is_redacted(self):
        for task in e.TASKS:
            target = e.reference(task)
            target["current"] = [-100, 100, -99, 99, 10**70, 0]
            result = submit(task, target)
            self.assertNotIn("1000000000", encode(result))
            self.assertEqual(result["failures"], ["hidden.evidence.current"])
            self.assertEqual([r["actual"] for r in result["details"]], [None, None, -99, 99, None, 0])
            self.assertEqual([r["sample"] for r in result["details"] if r["out_of_range"]], [1, 2, 5])
            self.assertNotEqual(target, e.reference(task))

    def test_unknown_task_is_a_plan_error(self):
        for action in (e.reference, e.public):
            with self.assertRaises(ValueError):
                action("unknown")
