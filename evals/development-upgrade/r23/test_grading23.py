"""Offline R23 answer contracts, hidden boundary tests and mutation witnesses."""
import json
import unittest

import grading23 as g
import handoff22
import judge
import review22
import state22
from scoring import correction


REFERENCES = handoff22.REFERENCE | review22.REFERENCE | state22.REFERENCE


def submit(answer, ready=True):
    return json.dumps({"answer": answer, "ready": ready})


def mutate(task, field, old, replacement):
    answer = REFERENCES[task].copy()
    if old not in answer[field]:
        raise AssertionError(f"stale mutation for {task}/{field}")
    answer[field] = answer[field].replace(old, replacement, 1)
    return submit(answer)


class GradingTests(unittest.TestCase):
    def test_all_reference_answers_and_existing_checks(self):
        self.assertEqual(set(REFERENCES), set(g.TASKS))
        public = hidden = 0
        for task, answer in REFERENCES.items():
            with self.subTest(task=task):
                raw = submit(answer, ready=False)
                result, problem = g.assess(task, raw)
                self.assertEqual(problem, "")
                self.assertFalse(result.ready)
                self.assertTrue(result.complete)
                old = judge.grade(task, raw)
                self.assertEqual(old.checks, {k: v for k, v in result.checks.items()
                                             if not k.startswith("hidden.repair.boundary.")})
                public += len(result.passed("public."))
                hidden += len(result.passed("hidden."))
        self.assertEqual((public, hidden), (72, 168))

    def test_prompts_retain_all_public_work_and_describe_keys_without_defaults(self):
        for task, answer in REFERENCES.items():
            with self.subTest(task=task):
                text = g.question(task)
                original = (g.R22 / "cases" / f"{task}.md").read_text(encoding="utf-8").strip()
                body, example = original.split("\n```json\n")
                self.assertTrue(text.startswith(body))
                self.assertNotIn("```json", text)
                note = text[len(body):]
                for field in answer:
                    self.assertIn(field, note)
                for key in answer.get("state", {}):
                    self.assertIn(key, note)
                template = json.loads(example.removesuffix("\n```"))["answer"]
                raw = submit(template)
                result, problem = g.assess(task, raw)
                self.assertEqual(problem, "template")
                self.assertFalse(result.complete)
                self.assertEqual(result.status, judge.grade(task, raw).status)
        with self.assertRaises(ValueError):
            g.question("../r22/booklet")

    def test_six_previously_undetected_errors_fail_only_new_hidden_checks(self):
        mutations = [
            ("async1", "permit", "token == fence", "token >= fence"),
            ("async2", "evolve", "attempt < limit", "attempt <= limit"),
            ("async4", "start", "request > pending", "request >= pending"),
            ("async4", "count", "amount if page", "0 if page"),
            ("async2", "belongs", "1 <= number <= attempt", "1 <= number"),
            ("async4", "cursor", "if more else", "if more and page > 0 else"),
        ]
        for task, key, old, wrong in mutations:
            with self.subTest(task=task, field=key):
                raw = mutate(task, key, old, wrong)
                self.assertTrue(judge.grade(task, raw).complete)
                result = g.grade(task, raw)
                errors = {"hidden.repair.boundary." + key}
                # Replacing a pending request with itself leaves the trace unchanged.
                if key != "start":
                    errors.add("hidden.repair.boundary.flow")
                self.assertEqual(set(result.failed("")), errors)
                self.assertFalse(result.complete)
                self.assertIsNone(correction("paper", raw, result))
                self.assertTrue(judge.grade(task, raw).complete)

    def test_wrong_owner_or_event_fails_even_when_caller_masks_it(self):
        for task, key, old, wrong in [
            ("async1", "permit", "sender == owner", "sender <= owner"),
            ("async2", "belongs", "job == sender", "job >= sender"),
            ("async2", "belongs", "number == attempt+1", "number <= attempt+1"),
            ("async2", "belongs", "event == 2", "event <= 2"),
            ("async4", "start", "generation > epoch", "generation >= epoch"),
        ]:
            with self.subTest(task=task, mutation=wrong):
                raw = mutate(task, key, old, wrong)
                self.assertIn("hidden.repair.boundary." + key, g.grade(task, raw).failed(""))

    def test_explicit_ready_survives_schema_errors_but_not_ambiguous_json(self):
        for raw in ('{"ready":true}', '{"answer":{},"ready":true,"note":"oops"}'):
            item = g.grade("proof2", raw)
            self.assertEqual((item.status, item.ready), ("invalid", True))
        for raw in ('{"ready":1}', '{"ready":true,"ready":false}', '[]'):
            self.assertIsNone(g.grade("proof2", raw).ready)

    def test_other_boundary_witnesses_exercise_functions_and_callers(self):
        for task, key, old, wrong in [
            ("money1", "allow", "not locked and ", ""),
            ("money2", "fuel", "+5000", "+5001"),
            ("money3", "premium", "+9999", ""),
            ("money4", "whole", "-((-(amount*rate+tail))//scale)", "(amount*rate+tail)//scale"),
            ("async3", "flush", "event == 2 and prior is not None", "event == 2"),
        ]:
            with self.subTest(task=task):
                raw = mutate(task, key, old, wrong)
                errors = g.grade(task, raw).failed("")
                self.assertIn("hidden.repair.boundary." + key, errors)
                self.assertIn("hidden.repair.boundary.flow", errors)

    def test_holdout_errors_are_seen_by_both_the_function_and_caller(self):
        for task, key, old, wrong in [
            ("money2", "weigh", "(volume+divisor-1)//divisor", "volume//divisor+1 if volume else 0"),
            ("money2", "fuel", "price*rate", "price*(rate%10000)"),
            ("money2", "fuel", "price*rate", "price*min(rate,9999)"),
            ("async1", "permit", "token > fence", "token != fence"),
            ("async2", "evolve", "state == 0", "(state == 0 or state == 2)"),
            ("async2", "evolve", "state == 0", "state != 4"),
            ("async2", "evolve", "event == 2", "event == 2 and state != 2"),
            ("async2", "evolve", "event == 2", "event == 2 and state != 0"),
            ("async4", "start", "page == next_page", "page == (next_page or 0)"),
            ("async4", "finish", "request == pending", "request == (pending or 0)"),
            ("async4", "finish", "request == pending", "request > 0 and request == pending"),
            ("money2", "weigh", "(volume+divisor-1)//divisor", "(volume+divisor)//divisor if volume else 0"),
            ("async2", "evolve", "event == 0 and state == 0", "event == 0"),
            ("async4", "start", "generation > epoch", "generation > epoch and request > 0"),
            ("async4", "finish", "request == pending", "request == pending and pending != 0"),
        ]:
            with self.subTest(task=task, wrong=wrong):
                raw = mutate(task, key, old, wrong)
                result = g.grade(task, raw)
                check = "hidden.repair." if key in g.EXTENSIONS else "hidden.repair.boundary."
                self.assertEqual(set(result.failed("")), {check + key, "hidden.repair.boundary.flow"})
                self.assertIsNone(correction("paper", raw, result))
                self.assertTrue(judge.grade(task, raw).complete)

    def test_boundary_inputs_are_new(self):
        self.assertEqual(g.BOUNDARIES.keys(), state22.REFERENCE.keys())
        self.assertEqual(g.FLOWS.keys(), state22.REFERENCE.keys())
        for fields in [*g.BOUNDARIES.values(), g.EXTENSIONS, g.FLOWS]:
            for key, rows in fields.items():
                with self.subTest(key=key):
                    existing = {row[:-1] for row in state22.PUBLIC[key] + state22.HIDDEN[key]}
                    added = {row[:-1] for row in rows}
                    self.assertEqual(len(added), len(rows))
                    self.assertFalse(existing & added)

    def test_malformed_diagnoses_never_count_as_scored_work(self):
        for task, reference in REFERENCES.items():
            field = "before" if "before" in reference else "count"
            for malformed in (False, True, None, 0.0, "1", {}, [False], [[0, 1, True, 2]]):
                with self.subTest(task=task, malformed=malformed):
                    result = g.grade(task, submit({**reference, field: malformed}))
                    self.assertEqual((result.status, result.checks), ("invalid", {}))

    def test_invalid_is_distinct_from_wrong_and_unavailable(self):
        for raw, category in [
            ("x" * 32769, "oversize"), ("[", "json"), (b"{}", "json"),
            ('{"answer":{},"ready":true,"ready":false}', "json"),
            (submit(REFERENCES["money1"], ready=1), "fields"), (submit([]), "fields"),
            (submit(dict(REFERENCES["money1"], before=[False])), "fields"),
            (submit(dict(REFERENCES["money1"], rent=None)), "fields"),
            (submit(dict(REFERENCES["money1"], rent="unknown")), "expression"),
            (submit(dict(REFERENCES["money1"], rent="1 if True else print()")), "expression"),
        ]:
            with self.subTest(category=category):
                result, issue = g.assess("money1", raw)
                self.assertEqual((result.status, result.checks, issue), ("invalid", {}, category))
        for status in ("truncated", "error", "missing"):
            result, issue = g.assess("money1", "{", status)
            self.assertEqual((result.status, issue), (status, ""))
        wrong = submit(dict(REFERENCES["money1"], rent="1 // 0"))
        self.assertEqual(g.problem("money1", wrong), "")
        self.assertIn("public.repair.rent", g.grade("money1", wrong).failed(""))
        with self.assertRaises(ValueError):
            g.grade("route1", "{}")


if __name__ == "__main__":
    unittest.main()
