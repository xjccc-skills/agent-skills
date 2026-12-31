import unittest
from unittest.mock import patch

import campaign34 as c
import campaign33
import evidence33
import evidence34
from paper import digest

VERSION = "codex-cli 0.178.0"
MODEL = "gpt-example"
REV = "a" * 40
SEED = "0123456789abcdef"


class Design(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header, cls.trials = c.build(MODEL, VERSION, REV, SEED)

    def test_two_repetitions_same_text_different_ids_and_reversed_order(self):
        trials = self.trials
        self.assertEqual(len({t.row["id"] for t in trials}), 24)
        self.assertEqual(len({t.text for t in trials}), 12)
        for task in evidence34.TASKS:
            sequence = [t for t in trials if t.row["task"] == task]
            self.assertEqual(len(sequence), 8)
            self.assertEqual({t.row["cell"] for t in sequence[:4]}, set(c.CELLS))
            for left, right in zip(sequence[:4], reversed(sequence[4:]), strict=True):
                self.assertEqual(left.text, right.text)
                self.assertEqual((left.row["repeat"], right.row["repeat"]), (1, 2))
                self.assertEqual(left.row["position"] + right.row["position"], 5)
                self.assertEqual(left.text.count(evidence34.public(task)), 1)
                self.assertEqual(left.row["input_sha256"], digest(left.text.encode()))
                for label in (left.row["cell"], left.row["id"], MODEL, task, "hidden.", SEED):
                    self.assertNotIn(label, left.text)

    def test_frozen_materials_with_only_the_question_replaced(self):
        _, original = campaign33.build(MODEL, VERSION, REV, SEED)
        templates = {t.row["cell"]: t for t in original if t.row["task"] == "new-review2"}
        self.assertEqual(set(c.CELLS), {"bare", "review_demand", "without_demand", "all_demand"})
        for t in self.trials:
            old = templates[t.row["cell"]]
            self.assertEqual((t.row["level"], t.row["mode"]), ("L2", "demand"))
            self.assertEqual(t.text.replace(evidence34.public(t.row["task"]), evidence33.public("new-review2")),
                             old.text)
            for field in ("entries", "pages", "guide_bytes"):
                self.assertEqual(t.row[field], old.row[field])

    def test_plan_pins_model_and_seed_but_neither_changes_questions(self):
        for model, seed in (("gpt-other", SEED), (MODEL, "0" * 16)):
            header, subjects = c.build(model, VERSION, REV, seed)
            self.assertNotEqual(header["plan"], self.header["plan"])
            self.assertCountEqual([t.text for t in subjects], [t.text for t in self.trials])
        with self.assertRaises(ValueError):
            c.build("codex/gpt-other", VERSION, REV, SEED)
        with patch.object(evidence34, "public", return_value="只返回位置"), self.assertRaises(ValueError):
            c.build(MODEL, VERSION, REV, SEED)
