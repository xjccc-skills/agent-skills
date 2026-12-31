"""Offline, model-free host tests, including regressions from the R6 archive."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / "development-delivery/skills/development-delivery/scripts"),
                str(HERE.parent / "r5")]
from project import compute
from repair_loop import examples, run


class Host(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / "source"
        self.path.write_text("before")
        self.rules = {"test": dict(target="screen", config="v1", files=["source"],
                                   input={"n": 0}, expected=0)}

    def test_incidents_product_types_and_budget(self):
        cases = examples({"n": [False, 0, None, 0], "save": [False, True]},
                         incidents=[dict(n=4, save=True)])
        self.assertEqual(len(cases), 7)
        self.assertEqual(cases[0], {"n": 4, "save": True})
        for kwargs in (dict(axes={}), dict(axes={"n": []}), dict(axes={"n": [1, 2]}, limit=1),
                       dict(axes={"n": [1]}, incidents=[{"x": 0}]),
                       dict(axes={"n": [1]}, incidents=[{"n": 0}], limit=1)):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                examples(**kwargs)

    def test_retry_after_edit_even_when_author_skips(self):
        def read(key, sample):
            self.assertEqual(sample["n"], 0)
            return "pass", 0 if self.path.read_text() == "fixed" else False, "job"

        def repair(errors):
            self.assertEqual(errors["test"]["state"], "mismatch")
            errors["test"]["input"]["n"] = 2
            self.rules.clear()
            self.path.write_text("fixed")
            return {"ready": False}

        outcome = run(self.root, self.rules, read, repair)
        first, last = outcome["history"]
        self.assertEqual(first["failures"]["test"]["input"]["n"], 0)
        self.assertTrue(outcome["ready"])
        self.assertNotEqual(first["receipts"]["test"]["scope"], last["receipts"]["test"]["scope"])

    def test_noop_repair_exhausts_budget(self):
        out = run(self.root, self.rules, lambda *_: ("pass", -1, "log"),
                  lambda _: {"ready": True}, retries=2)
        self.assertFalse(out["ready"])
        self.assertEqual(len(set(h["receipts"]["test"]["scope"] for h in out["history"])), 3)

    def test_invalid_budget_or_invalid_receipt_never_accepts(self):
        for budget in (-1, True, 0.5):
            with self.assertRaises(ValueError):
                run(self.root, self.rules, self.fail, self.fail, retries=budget)
        with self.assertRaises(ValueError):
            run(self.root, self.rules, lambda *_: ("pass", 0, ""), self.fail)

    def test_stale_or_missing_evidence_never_triggers_speculative_edit(self):
        def stale(*_):
            self.path.write_text("updated")
            return "pass", 0, "job"

        for state in ["blocked", "unrun", "skipped", "stale"]:
            read = stale if state == "stale" else lambda *_: None if state == "unrun" else (state, 0, "log")
            out = run(self.root, self.rules, read, self.fail)
            self.assertFalse(out["ready"])
            self.assertEqual(out["history"][0]["failures"]["test"]["state"], state)

    def test_false_claim_does_not_create_evidence(self):
        out = run(self.root, self.rules, lambda *_: None, self.fail, claims=lambda: {"test": "pass"})
        self.assertFalse(out["ready"])
        self.assertEqual(out["history"][0]["report"]["checks"]["test"], "unrun (reported pass)")

    def test_resume_cannot_drop_failed_case(self):
        prior = run(self.root, self.rules, lambda *_: None, self.fail)["history"][0]["report"]
        self.rules["test"]["expected"] = 1
        with self.assertRaises(ValueError):
            run(self.root, self.rules, self.fail, self.fail, previous=prior)

    def test_retest_previously_passing_case_and_new_regression(self):
        self.rules["other"] = dict(self.rules["test"], expected=1)

        def read(*_):
            return "pass", int(self.path.read_text() == "after"), "log"

        out = run(self.root, self.rules, read, lambda _: self.path.write_text("after"))
        self.assertFalse(out["ready"])
        self.assertEqual([list(h["failures"]) for h in out["history"]], [["other"], ["test"]])

    def test_claim_cannot_mask_a_repairable_defect(self):
        def read(*_):
            return "pass", 0 if self.path.read_text() == "fixed" else 1, "job"

        out = run(self.root, self.rules, read, lambda _: self.path.write_text("fixed"),
                  claims=lambda: {"test": "pass"})
        self.assertEqual(out["history"][0]["report"]["checks"]["test"], "mismatch (reported pass)")
        self.assertTrue(out["ready"])

    def test_r6_zero_and_units(self):
        records = [json.loads(line) for line in (HERE.parent / "r6/results.jsonl").read_text().splitlines()]
        seen = set()
        for row in records:
            task, files = row["task"], row["turn"]["files"]
            if task not in ("D", "T"):
                continue
            seen.add((task, row["arm"]))
            if task == "D":
                samples = examples(dict(old=[0, None, 7], incoming=[0, None, 9],
                                        committed=[True, False], rev=[4, 5, 6], last=[5]))
                failures = []
                for sample in samples:
                    chosen = sample["old"]
                    if sample["committed"] and sample["rev"] > sample["last"] and sample["incoming"] is not None:
                        chosen = sample["incoming"]
                    if compute(files["rule.expr"], **sample) != (-1 if chosen is None else chosen):
                        failures.append(sample)
                self.assertIn(dict(old=None, incoming=0, committed=True, rev=6, last=5), failures)
            else:
                field = row["turn"]["action"]["field"]
                expected = {field: 17 if field == "grams" else 17000}
                self.assertNotEqual(compute(files["send.expr"], g=17), expected)
        self.assertEqual(seen, {(t, arm) for t in "DT" for arm in ("baseline", "assisted")})
