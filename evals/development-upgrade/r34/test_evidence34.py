"""Independent checks of the printed programs and bounded answer diagnostics."""
from ast import literal_eval
import inspect
from unittest import TestCase

import evidence34 as e
import evidence24
import evidence33
from paper import encode
import routing30

LITERAL, ESCAPED, TRANSFER = e.TASKS


def inputs(task):
    return literal_eval(e.public(task).split("samples = ")[1].splitlines()[0])


def run(sample, mask, start=0):
    # Resolve the slice and weights separately from the printed implementation.
    path, width = sample
    sizes = []
    for raw in path.split("/"):
        segment = raw.strip()
        if not raw or (mask & 2 and segment == "0") or (mask & 4 and not segment):
            continue
        sizes.append(len(segment))
    offset = max(0, len(sizes) - width) if mask & 1 else 0
    return sum((i - offset + start) * sizes[i] for i in range(offset, min(len(sizes), offset + width)))


def submit(answer, task=LITERAL):
    return e.grade(task, encode(dict(answer=answer, ready=True)))


class Paper(TestCase):
    def test_all_three_printed_programs_match_the_frozen_observations(self):
        body = inspect.getsource(evidence24.letters).strip().replace("[:size], 1", "[:size]")
        old_route = routing30.select(evidence33.public("contrast33"))
        self.assertEqual(old_route.level, "L2")
        for task in e.TASKS:
            text = e.public(task)
            self.assertEqual(routing30.select(text), old_route)
            self.assertEqual(text.split("```python\n")[1].split("\n\nsamples = ")[0], body)
            self.assertIn("六个数组", text)
            self.assertIn("singles", text)
            samples = inputs(task)
            self.assertEqual(len(samples), 6)
            data = e._paper(task)[0]
            for (path, n), fixture in zip(samples, data, strict=True):
                nonempty = [part.strip() for part in path.split("/") if part.strip()]
                spec = sum(i * len(part) for i, part in enumerate(nonempty[:n], 1))
                matrix = tuple(run((path, n), mask) for mask in range(8))
                self.assertEqual(fixture, (path, n, spec, matrix))
            reference = e.reference(task)
            result = submit(reference, task)
            self.assertEqual((result["complete"], result["failures"]), (1, []))
            self.assertEqual(result["diagnostics"]["correct"], True)
            self.assertEqual(len(result["diagnostics"]["singles"]), 18)
            for change in range(1, 8):
                hits = [i for i, (_, _, spec, row) in enumerate(data) if row[0] == spec != row[change]]
                self.assertEqual(reference["faults"][change - 1], sum(2 ** i for i in hits))
                expected = run(samples[hits[0]], change) if hits else None
                self.assertEqual(reference["witness"][change - 1], expected)
                row = result["diagnostics"]["changes"][change - 1]
                self.assertTrue(row["matches_reported_first"])
                self.assertEqual(row["matches_single"], True if hits and change in (1, 2, 4) else None)

    def test_pair_signatures_and_reversed_regression(self):
        literal, escaped = inputs(LITERAL), inputs(ESCAPED)
        self.assertCountEqual(literal, escaped)
        self.assertTrue(all(a != b for a, b in zip(literal, escaped, strict=True)))
        self.assertIn(r"\x20", e.public(ESCAPED))
        self.assertNotIn(r"\x20", e.public(LITERAL))
        self.assertEqual(literal[1], evidence33._SAMPLES[1])
        for task in e.TASKS:
            positions = e.pair(task)
            rows = [inputs(task)[i - 1] for i in positions]
            self.assertEqual(rows[0], (rows[1][0] + " ", rows[1][1]))
            signatures = tuple(tuple(run(row, 1, base) for row in rows) for base in (0, 1))
            self.assertEqual(signatures, ((7, 10), (10, 16)) if task == TRANSFER else ((3, 5), (5, 7)))
            self.assertNotIn((signatures[0][1],) * 2, signatures)
            hits = tuple(bool(e.reference(task)["faults"][0] & (1 << (i - 1))) for i in positions)
            self.assertEqual(hits, (True, False) if task == TRANSFER else (False, True))

    def test_unknown_task_is_a_plan_error(self):
        for method in (e.reference, e.public, e.pair):
            with self.assertRaises(ValueError):
                method("invalid")


class Evidence(TestCase):
    def test_each_possible_regression_set_decodes_in_sample_order(self):
        def samples(bits):
            return {i + 1 for i in range(6) if bits & (1 << i)}

        for task in e.TASKS:
            for i, expected in enumerate(e.reference(task)["faults"]):
                answer = e.reference(task)
                for mask in range(64):
                    answer["faults"][i] = mask
                    result = submit(answer, task)
                    self.assertEqual(result["complete"], int(mask == expected))
                    change = result["diagnostics"]["changes"][i]
                    self.assertEqual(change["first_reported"], min(samples(mask), default=None))
                    self.assertEqual([s["sample"] for s in change["extra_samples"]],
                                     sorted(samples(mask) - samples(expected)))
                    self.assertEqual([s["sample"] for s in change["missed_samples"]],
                                     sorted(samples(expected) - samples(mask)))

    def test_before_and_history_diagnostics_only_expose_valid_locations(self):
        answer = e.reference(LITERAL)
        answer["before"][1], answer["before"][5] = 10**80, 7
        for history, differing, malformed in (([1, 5, 6], [], False), ([2, 6], [1, 2, 5], False),
                                             ([6, 5, 1], [], True), ([1, 5, 6, 6], [], True),
                                             ([-2, 1, 5, 10**80], [6], True)):
            result = submit(dict(answer, history=history))
            self.assertNotIn("1000000000", encode(result))
            diag = result["diagnostics"]
            self.assertEqual(diag["before_error_samples"], [2, 6])
            self.assertEqual(diag["history_error_samples"], differing)
            self.assertEqual(diag["history_invalid_order"], malformed)

    def test_correct_witness_can_still_disagree_with_reported_mask(self):
        answer = e.reference(LITERAL)
        answer["faults"][0] |= 2
        answer["singles"][0][1] = 5
        result = submit(answer)
        self.assertEqual(result["failures"], ["hidden.hit.1"])
        self.assertEqual(result["metrics"]["false_positive_rate"]["n"], 1)
        diag = result["diagnostics"]
        self.assertFalse(diag["correct"])
        self.assertEqual(diag["singles"][1], dict(change=1, sample=2, expected=3,
                                                 actual=5, out_of_range=False, correct=False))
        change = diag["changes"][0]
        self.assertEqual((change["expected_mask"], change["actual_mask"]), (8, 10))
        self.assertEqual(change["expected_witness"], change["actual_witness"])
        self.assertEqual((change["first_reported"], change["reported_first_output"]), (2, 3))
        self.assertFalse(change["matches_reported_first"])
        self.assertTrue(change["matches_single"])
        self.assertEqual(change["extra_samples"], [dict(sample=2, category="preserved", before=3,
                                                        spec=3, changed=3)])
        self.assertEqual(change["missed_samples"], [])

    def test_classification_error_with_correct_single_output(self):
        answer = e.reference(LITERAL)
        answer["faults"][1], answer["witness"][1] = 6, 0
        diag = submit(answer)["diagnostics"]
        self.assertTrue(diag["correct"])
        change = diag["changes"][1]
        self.assertFalse(change["matches_single"])
        self.assertFalse(change["matches_reported_first"])
        self.assertEqual(change["expected_witness"], 1)
        self.assertEqual(change["extra_samples"][0]["sample"], 2)

    def test_empty_claim_and_preexisting_defect_are_distinct(self):
        answer = e.reference(LITERAL)
        answer["faults"][0], answer["witness"][0] = 0, None
        answer["faults"][1] = 1
        changes = submit(answer)["diagnostics"]["changes"]
        self.assertIsNone(changes[0]["first_reported"])
        self.assertIsNone(changes[0]["matches_single"])
        self.assertTrue(changes[0]["matches_reported_first"])
        self.assertEqual(changes[0]["missed_samples"][0]["category"], "regression")
        self.assertEqual(changes[1]["extra_samples"][0]["category"], "preexisting")
        self.assertEqual(changes[1]["missed_samples"][0]["sample"], 3)
        answer["witness"][0] = 0
        self.assertFalse(submit(answer)["diagnostics"]["changes"][0]["matches_reported_first"])

    def test_empty_reference_uses_null_and_checks_a_new_false_positive(self):
        answer = e.reference(TRANSFER)
        self.assertEqual(answer["faults"][1], 0)
        self.assertIsNone(answer["witness"][1])
        answer["faults"][1], answer["witness"][1] = 4, 10
        result = submit(answer, TRANSFER)
        self.assertEqual(result["failures"], ["hidden.clean.2", "hidden.evidence.2"])
        change = result["diagnostics"]["changes"][1]
        self.assertTrue(change["matches_reported_first"])
        self.assertTrue(change["matches_single"])
        self.assertEqual(change["extra_samples"][0]["category"], "preserved")

    def test_missing_or_bad_singles_leave_the_five_field_score_intact(self):
        answer = e.reference(LITERAL)
        singles = answer.pop("singles")
        baseline = submit(answer)
        missing = baseline.pop("diagnostics")
        self.assertEqual((missing["status"], missing["correct"]), ("missing", None))
        self.assertEqual(len(missing["changes"]), 7)
        for rows in (None, "private", [True], singles[:2], singles + [[]], [[True] * 6] * 3,
                     [[0.5] * 6] * 3, [[None] * 6] * 3, [[0] * 7] * 3, [[["private"]] * 6] * 3):
            result = submit(dict(answer, singles=rows))
            self.assertNotIn("private", encode(result))
            diag = result.pop("diagnostics")
            self.assertEqual(result, baseline)
            self.assertEqual(diag, dict(missing, status="invalid"))
        wrong = submit(dict(answer, singles=[[0] * 6] * 3))
        diag = wrong.pop("diagnostics")
        self.assertEqual(wrong, baseline)
        self.assertEqual((diag["status"], diag["correct"]), ("ok", False))

    def test_bad_main_fields_stop_diagnosis_and_do_not_leak_data(self):
        raw = [None, b"private", '["private"]', '["private",' + "[" * 1200,
               '{"ready":true,"ready":false}', '{"answer":NaN}', "x" * 32769]
        for key, value in (("faults", [True] * 7), ("faults", [64] * 7), ("faults", [-1] * 7),
                           ("history", [None]), ("current", [1.0] * 6), ("witness", [False] * 7),
                           ("extra", "private"), ("before", [1] * 7)):
            raw.append(encode(dict(answer=dict(e.reference(LITERAL), **{key: value}), ready=True)))
        for text in raw:
            result = e.grade(LITERAL, text)
            self.assertEqual((result["status"], result["complete"]), ("invalid", 0))
            self.assertEqual(result["diagnostics"],
                             dict(status="unavailable", correct=None, singles=[], changes=[],
                                  before_error_samples=[], history_error_samples=[], history_invalid_order=False))
            self.assertNotIn("private", encode(result))

    def test_large_observations_are_graded_before_redaction(self):
        answer = e.reference(LITERAL)
        answer["singles"][0] = [-99, 99, 100, 10**100, -100, 1]
        answer["witness"][0] = 10**100
        answer["current"][1] = -(10**100)
        result = submit(answer)
        self.assertNotIn("1000000000", encode(result))
        self.assertEqual(result["failures"], ["hidden.evidence.current", "hidden.evidence.1"])
        diag = result["diagnostics"]
        self.assertEqual([r["actual"] for r in diag["singles"][:6]], [-99, 99, None, None, None, 1])
        self.assertEqual([r["sample"] for r in diag["singles"] if r["out_of_range"]], [3, 4, 5])
        change = diag["changes"][0]
        self.assertIsNone(change["actual_witness"])
        self.assertTrue(change["out_of_range"])
        self.assertTrue(change["matches_single"])
        self.assertFalse(change["matches_reported_first"])
        self.assertNotEqual(answer, e.reference(LITERAL))
