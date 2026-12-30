from collections import Counter
from dataclasses import replace
from itertools import pairwise, product
from unittest import TestCase
from unittest.mock import patch

import campaign37 as campaign
import repairs37
from cases37 import PAPERS
from paper import digest

VERSION = "codex-cli 0.178.0"
REV = "ba" * 20
SEED = "123456789abcdef0"
MODEL = "gpt-example"


class Campaign(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header, cls.trials = campaign.build(MODEL, VERSION, REV, SEED)

    def test_all_rotations_cross_each_task_and_reverse_every_comparison(self):
        self.assertEqual(campaign.TASKS, ("resume", "stale", "zero"))
        self.assertEqual(campaign.CELLS, ("bare", "review_demand", "without_demand", "all_demand"))
        inputs = set(product(campaign.TASKS, campaign.CELLS))
        starts = set()
        for n in range(12):
            plan = list(campaign._schedule(f"{n:016x}"))
            starts.add(plan[0][:2])
            self.assertEqual(len(plan), 24)
            for i in range(2):
                rows = plan[12*i:12*i+12]
                self.assertEqual({r[:2] for r in rows}, inputs)
                self.assertEqual([r[2:] for r in rows], [(i + 1, p) for p in range(1, 13)])
            for task in campaign.TASKS:
                menus = [r[1] for r in plan if r[0] == task]
                self.assertEqual(menus[:4], menus[4:][::-1])
            self.assertTrue(all(a[0] != b[0] for a, b in pairwise(plan)))
            for key in inputs:
                first, second = [i for i, r in enumerate(plan) if r[:2] == key]
                self.assertGreaterEqual(second - first, 3)
        self.assertEqual(starts, inputs)

    def test_same_starter_route_and_blind_prompts(self):
        self.assertEqual(Counter(Counter(t.text for t in self.trials).values()), {2: 12})
        self.assertEqual(len({t.row["id"] for t in self.trials}), 24)
        for ordinal, t in enumerate(self.trials, 1):
            row = t.row
            task, cell = row["task"], row["cell"]
            body = repairs37.public(task)
            self.assertEqual(row["ordinal"], ordinal)
            self.assertEqual(row["starter_sha256"], campaign.fingerprint(repairs37.starter(task)))
            self.assertEqual(t.text.count(body), 1)
            self.assertEqual(row["body_sha256"], digest(body.encode()))
            self.assertEqual(row["input_sha256"], digest(t.text.encode()))
            self.assertEqual(row["entries"], list(campaign.MENUS[cell]))
            self.assertEqual(row["level"], "L2")
            self.assertEqual(row["mode"], "demand")
            self.assertEqual(not row["guide_bytes"], cell == "bare")
            self.assertEqual("regression" in row["pages"], cell in ("review_demand", "all_demand"))
            self.assertEqual(("limits" if task == "zero" else "state") in row["pages"],
                             cell in ("without_demand", "all_demand"))
            for private in (row["id"], row["cell"], row["input_sha256"], SEED, MODEL, "R37"):
                self.assertNotIn(private, t.text)

    def test_hidden_examples_and_solution_do_not_affect_prompt(self):
        stripped = {k: replace(case, correct={}, fixes=(), guards=(), equivalent={}, regressive={})
                    for k, case in PAPERS.items()}
        with patch.dict(PAPERS, stripped):
            _, other = campaign.build(MODEL, VERSION, REV, SEED)
        self.assertEqual([t.text for t in other], [t.text for t in self.trials])

    def test_model_and_revision_pin_batch_but_do_not_change_materials(self):
        self.assertEqual(campaign.build(MODEL, VERSION, REV, SEED), (self.header, self.trials))
        for name, revision in (("gpt-other", REV), (MODEL, "1" * 40)):
            other, trials = campaign.build(name, VERSION, revision, SEED)
            self.assertNotEqual(other["plan"], self.header["plan"])
            self.assertEqual([t.text for t in trials], [t.text for t in self.trials])
        with self.assertRaises(ValueError):
            campaign.build(MODEL, VERSION, REV, "malformed")
        with patch.dict(campaign.MENUS, review_demand=()):
            with self.assertRaises(ValueError):
                campaign.build(MODEL, VERSION, REV, SEED)
