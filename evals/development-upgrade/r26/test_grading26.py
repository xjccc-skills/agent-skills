"""Compare the frozen scorer and R26 on identical replies. No model calls."""
from copy import deepcopy
from types import SimpleNamespace
import unittest

import grading26 as grading
import materials26 as materials
from paper import encode
from records23 import unknown


def reply(answer):
    return unknown("ok", encode({"ready": True, "answer": answer}))


class BoundaryTests(unittest.TestCase):
    def test_five_previously_undetected_mutations(self):
        # An unlimited cap is not INT_MAX. A caller-supplied identifier is not uint32.
        mutants = [
            ("money1", "decide", "cap is None or vault+debit <= cap",
             "vault+debit <= (2147483647 if cap is None else cap)"),
            ("money2", "decide", "else used+net+delta", "else 2147483647"),
            ("money3", "decide", "cap is not None and boxes+(pieces+carry)//size>cap",
             "boxes+(pieces+carry)//size>(2147483647 if cap is None else cap)"),
            ("async1", "right", "key if q==1", "key%4294967296 if q==1"),
            ("async4", "left", "pos if q==3", "pos%4294967296 if q==3"),
        ]
        for name, field, source, changed in mutants:
            with self.subTest(task=name):
                task = "plus-" + name
                answer = deepcopy(grading.logic25.REFERENCE[name])
                self.assertTrue(grading.assess(task, reply(answer), None, [])[0].complete)
                edits = answer["edits"]
                self.assertIn(source, edits[field])
                edits[field] = edits[field].replace(source, changed)
                raw = reply(answer)
                old, _ = grading.trials25.assess(task, raw, None, [])
                new, issue = grading.assess(task, raw, None, [])
                self.assertTrue(old.complete)
                self.assertEqual((new.status, issue), ("ok", ""))
                self.assertEqual(new.checks.keys(), old.checks.keys())
                self.assertEqual(new.failed(""), ["hidden.repair." + field])

    def test_new_inputs_cannot_erase_old_failures(self):
        answer = deepcopy(grading.logic25.REFERENCE["async1"])
        answer["edits"]["right"] = "None if key==0 else (" + answer["edits"]["right"] + ")"
        raw = reply(answer)
        task = "plus-async1"
        old = grading.trials25.assess(task, raw, None, [])[0]
        new = grading.assess(task, raw, None, [])[0]
        self.assertIn("hidden.repair.right", old.failed(""))
        self.assertEqual(old.failed(""), new.failed(""))


class ReviewTests(unittest.TestCase):
    def compare(self, task, answer, counts, complete=False):
        grade, _ = grading.assess(task, reply(answer), None, [])
        self.assertEqual(grade.status, "ok")
        self.assertEqual(grade.complete, complete)
        self.assertEqual(grading.review_errors(task, answer), counts)

    def test_original_changes_and_joint_cases_are_separate(self):
        answer = deepcopy(grading.review22.REFERENCE["review2"])
        self.compare("review2", answer, (0, 0), True)
        # A different valid witness for A is still a hit.
        answer["findings"]["A"] = [3, 2, 6, 2]
        self.compare("review2", answer, (0, 0), True)
        answer["findings"]["D"] = answer["findings"].pop("B")
        answer["joint"] = [2, 4]
        self.compare("review2", answer, (1, 3))

    def test_bit_masks_count_samples_not_failed_groups(self):
        answer = deepcopy(grading.evidence24.REFERENCE["review1"])
        answer["faults"][0] = 8  # 24 loses one
        answer["faults"][1] = 5  # 0 gains two
        answer["faults"][6] = 15  # 60 loses two and gains two
        self.compare("new-review1", answer, (3, 4))
        answer["faults"][6] = 63
        self.compare("new-review1", answer, (1, 4))

    def test_masks_have_six_bits(self):
        for bad in (-1, 64, True):
            with self.subTest(value=bad):
                answer = deepcopy(grading.evidence24.REFERENCE["review2"])
                answer["faults"][0] = bad
                self.assertEqual(grading.assess("new-review2", reply(answer), None, [])[0].status,
                                 "invalid")
                with self.assertRaises(ValueError):
                    grading.review_errors("new-review2", answer)

    def test_three_and_seven_groups_count_mixed_errors_per_sample(self):
        for task, reference in (("plus-review1", grading.logic25.REFERENCE["review1"]),
                                ("next-review3", grading.logic26.REFERENCE["review3"])):
            with self.subTest(task=task):
                answer = deepcopy(reference)
                self.compare(task, answer, (0, 0), True)
                rows = answer["faults"]
                rows[-1] = [*reversed(rows[-1]), rows[-1][0]]
                self.compare(task, answer, (0, 0))
                rows[-1] = [1, 1, 2, 6]
                self.compare(task, answer, (len(reference["faults"][-1]) - 1, 2))
                rows[0] = [1]
                self.compare(task, answer, (len(reference["faults"][-1]) - 1
                                            + len(reference["faults"][0]), 3))

    def test_review_evidence_alone_does_not_change_directions(self):
        for task, reference, field in (
            ("new-review4", grading.evidence24.REFERENCE["review4"], "current"),
            ("plus-review3", grading.logic25.REFERENCE["review3"], "after"),
            ("next-review3", grading.logic26.REFERENCE["review3"], "after"),
        ):
            with self.subTest(task=task):
                answer = deepcopy(reference)
                answer[field] = answer["before"]
                self.compare(task, answer, (0, 0))


class EnvelopeTests(unittest.TestCase):
    def test_all_new_development_answers(self):
        self.assertEqual(len(materials.NEW), 24)
        for task, module in materials.NEW.items():
            with self.subTest(task=task):
                grade, issue = grading.assess(task, reply(module.REFERENCE[task[5:]]), None, [])
                self.assertEqual(issue, "")
                self.assertTrue(grade.complete)

    def test_read_and_content_are_independent(self):
        book = SimpleNamespace(stamps={k: "code-" + k for k in materials.MENU})
        self.assertEqual(len(materials.PROBES), 48)
        for task in materials.PROBES:
            with self.subTest(task=task):
                keys = list(materials.expected(task))
                answer = {k: book.stamps[k] for k in keys}
                other = [] if keys else [next(iter(book.stamps))]
                right = reply(answer)
                self.assertTrue(grading.assess(task, right, book, keys)[0].complete)
                self.assertEqual(grading.assess(task, right, book, other)[0].failed(""), ["hidden.read"])
                wrong = reply({} if keys else {"extra": "code"})
                self.assertEqual(grading.assess(task, wrong, book, keys)[0].failed(""), ["hidden.content"])

    def test_parse_failures_and_host_failures(self):
        for task in ("plus-money1", "next-money1", next(iter(materials.PROBES))):
            for raw, issue in (("x"*32769, "oversize"), ("[", "json"), ('{"ready":1}', "fields"),
                               ('{"ready":true,"answer":[]}', "fields")):
                with self.subTest(task=task, issue=issue):
                    grade, reason = grading.assess(task, unknown("ok", raw), None, [])
                    self.assertEqual((grade.status, reason), ("invalid", issue))
            for status in ("missing", "error", "truncated"):
                grade, reason = grading.assess(task, unknown(status), None, [])
                self.assertEqual((grade.status, reason, grade.complete), (status, "", False))


if __name__ == "__main__":
    unittest.main()
