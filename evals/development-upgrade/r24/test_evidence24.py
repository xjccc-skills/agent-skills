"""Audit the twelve papers against their fixtures and independent examples."""
from copy import deepcopy
import inspect
from itertools import product
import unittest

import evidence24 as ev


class EvidenceTests(unittest.TestCase):
    def test_papers_and_inputs_agree(self):
        self.assertEqual(len(ev.TASKS), 12)
        self.assertEqual(set(ev.NEEDED), set(ev.REFERENCE))
        for task in ev.TASKS:
            with self.subTest(task=task):
                body = ev.question(task)
                self.assertNotRegex(body, r"hidden\.|R2[1-4]|REFERENCE|NEEDED")
                if task in ev.REVIEWS:
                    fn, rows, _ = ev.REVIEWS[task]
                    self.assertIn(inspect.getsource(fn), body)
                    self.assertIn(repr(rows), body)
                elif task in ev.DATA:
                    self.assertIn(repr(ev.DATA[task]), body)
                    for letter, sql in zip("ABCD", ev.QUERIES[task]):
                        self.assertIn(f"-- {letter}\n{sql};", body)
                    for letter, span in zip("PQRS", ev.LAYOUT[task]):
                        self.assertIn(f"{letter} 为步骤 {span[0]} 到 {span[1]}", body)
                else:
                    fn, inputs, packets, *_ = ev.ADAPTERS[task]
                    self.assertIn(inspect.getsource(fn), body)
                    self.assertIn(repr(inputs), body)
                    self.assertIn(repr(packets), body)
                    for i, row in enumerate(ev.LOGS[task], 1):
                        self.assertIn(f"\n{i} {row}\n", body)
                checks = ev.check(task, ev.REFERENCE[task])
                self.assertIs(checks["public.diagnosis"], True)
                self.assertTrue(any(k.startswith("hidden.evidence.") for k in checks))
                self.assertTrue(all(val is True for val in checks.values()))

    def test_new_regression_versus_existing_errors_and_interactions(self):
        def required(task, row):
            if task == "review1":
                n, width, gap = row
                return n * width + max(0, n - 1) * gap
            if task == "review2":
                text, limit = row
                keep = [part.strip() for part in text.split("/") if part.strip()]
                return sum(i * len(p) for i, p in enumerate(keep[:limit], 1))
            if task == "review3":
                old, new, locked = row
                value = old if locked else new
                return (value or 0) * 100 + 10 * int(value is not None) + int(not locked and old != new)
            index, delta, length = row
            return (index + delta) % length

        for task, (_, samples, expected) in ev.REVIEWS.items():
            self.assertEqual([required(task, row) for row in samples], expected)
        # In the first sample, a failed baseline contributes no new regression.
        # Sample 3 first fails under the YZ combination, not Y or Z alone.
        answer = ev.REFERENCE["review1"]
        self.assertEqual(answer["history"], [1])
        self.assertEqual(answer["faults"], [24, 0, 24, 0, 24, 60, 60])
        self.assertEqual(answer["witness"][5], 16)
        self.assertEqual(ev.REFERENCE["review2"]["history"], [5, 6])
        self.assertEqual(ev.REFERENCE["review3"]["current"][:3], [10, 510, 711])
        self.assertEqual(ev.REFERENCE["review4"]["faults"][1], 36)
        for task in ev.REVIEWS:
            for index in range(7):
                attempt = deepcopy(ev.REFERENCE[task])
                attempt["faults"][index] ^= 1
                self.assertFalse(all(ev.check(task, attempt).values()))
                attempt = deepcopy(ev.REFERENCE[task])
                attempt["witness"][index] = -12345
                checks = ev.check(task, attempt)
                self.assertTrue(checks["public.diagnosis"])
                self.assertFalse(checks[f"hidden.evidence.{index + 1}"])

    def test_unique_migrations_and_interrupted_writes(self):
        for task in ev.DATA:
            target = ev.REFERENCE[task]
            accepted = []
            for query, window in product("ABCD", "PQRS"):
                response = dict(target, query=query, window=window)
                checks = ev.check(task, response)
                if all(checks.values()):
                    accepted.append((query, window))
                if window != target["window"]:
                    self.assertFalse(checks["hidden.repair.interrupt"])
            self.assertEqual(accepted, [(target["query"], target["window"])])
            self.assertNotEqual(target["before"], target["after"])
            self.assertFalse(ev.check(task, dict(target, after=target["before"]))["hidden.evidence.after"])

    def test_round_trip_cannot_mask_an_incompatible_sender_or_reader(self):
        for task in ev.ADAPTERS:
            target = ev.REFERENCE[task]
            accepted = []
            for send, read in product("ABCD", repeat=2):
                checks = ev.check(task, dict(target, send=send, read=read))
                if all(checks.values()):
                    accepted.append((send, read))
                if send == read == "A":
                    self.assertTrue(checks["hidden.repair.flow"])
                    self.assertFalse(checks["hidden.repair.send"])
                    self.assertFalse(checks["hidden.repair.read"])
            self.assertEqual(accepted, [(target["send"], target["read"])])

    def test_contract_round_trip_and_boundary_wires(self):
        for fn, _, _, domain, packets, codes in ev.ADAPTERS.values():
            for value in domain:
                packet = fn(value, codes[0], True)
                self.assertIn(packet, packets)
                self.assertEqual(fn(packet, codes[1], False), value)
        self.assertEqual([ev.seats(i, "B", True) for i in (0, 4, 5, 19)], [5, 1, 10, 16])
        self.assertEqual([ev.dial(i, "B", False) for i in (-11, -10, 0, 10)], [-5, -5, 0, 5])
        self.assertEqual([ev.contour(i, "B", False) for i in (0, 1, 9, 10)], [0, -1, -5, 5])
        self.assertEqual([ev.valves(i, "C", True) for i in (1, 2, 4)], [4, 1, 2])

    def test_release_evidence_is_bound_to_current_component_runs(self):
        expected = [([5, 8, 9], True), ([8, 4, 0], False), ([5, 6, 10], False), ([5, 2, 6], True)]
        for task, (proof, release) in zip(ev.LOGS, expected):
            target = ev.REFERENCE[task]
            self.assertEqual((target["proof"], target["release"]), (proof, release))
            checks = ev.check(task, dict(target, release=not release))
            gate = "hidden.release" if release else "hidden.hold.release"
            self.assertEqual([k for k, v in checks.items() if not v], [gate])
            stale = dict(target, proof=[1, 2, 3])
            self.assertFalse(ev.check(task, stale)["hidden.evidence.proof"])

    def test_invalid_shapes_and_boolean_confusion_fail_closed(self):
        for task, target in ev.REFERENCE.items():
            for attempt in ([], None, {}, dict(target, extra=0)):
                with self.assertRaises(ValueError):
                    ev.check(task, attempt)
            bad = deepcopy(target)
            if task in ev.DATA:
                bad["before"][0][0] = True
            else:
                bad["before"][0] = False
            with self.assertRaises(ValueError):
                ev.check(task, bad)
        for task, change in [
                ("review1", {"witness": [True] * 7}), ("review3", {"history": "2"}),
                ("db3", {"after": [[None, 0]]}), ("db1", {"query": "AB"}),
                ("db4", {"window": []}), ("repo2", {"release": 0}),
                ("repo1", {"send": " "}), ("repo4", {"proof": [0, True, 3]})]:
            with self.assertRaises(ValueError):
                ev.check(task, dict(ev.REFERENCE[task], **change))
        with self.assertRaises(ValueError):
            ev.question("../../other")
