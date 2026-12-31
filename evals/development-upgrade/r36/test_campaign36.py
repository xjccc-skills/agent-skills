from collections import Counter
from itertools import pairwise, product
from unittest import TestCase
from unittest.mock import patch

import campaign36 as campaign
import campaign35
from paper import digest

VERSION = "codex-cli 0.178.0"
REV = "ba" * 20
SEED = "123456789abcdef0"
MODEL = "gpt-example"


class Campaign(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header, cls.trials = campaign.build(MODEL, VERSION, REV, SEED)

    def test_all_rotations_cover_the_same_inputs_once_per_round(self):
        self.assertEqual(campaign.CELLS, ("bare", "review_demand", "without_demand", "all_demand"))
        self.assertEqual(campaign.TASKS, ("literal3", "escaped3"))
        inputs = set(product(campaign.TASKS, campaign.CELLS))
        starts = set()
        for number in range(8):
            plan = list(campaign._schedule(f"{number:016x}"))
            starts.add(plan[0][:2])
            self.assertEqual(len(plan), 24)
            for i in range(3):
                rows = plan[8*i:8*i+8]
                self.assertEqual({r[:2] for r in rows}, inputs)
                self.assertEqual([r[2:] for r in rows], [(i + 1, p) for p in range(1, 9)])
                for block in (rows[:4], rows[4:]):
                    self.assertCountEqual([r[1] for r in block], campaign.CELLS)
                    self.assertCountEqual([r[0] for r in block], campaign.TASKS * 2)
            for slot in range(8):
                self.assertEqual(len({r[1] for r in plan[slot::8]}), 3)
                self.assertEqual({r[0] for r in plan[slot::8]}, set(campaign.TASKS))
            self.assertTrue(all(a[1] != b[1] for a, b in pairwise(plan)))
            for start in range(len(plan) - 2):
                self.assertEqual(len({r[0] for r in plan[start:start+3]}), 2)
            for key in inputs:
                indices = [i for i, r in enumerate(plan) if r[:2] == key]
                self.assertEqual({i % 8 < 4 for i in indices}, {True, False})
                self.assertTrue(all(b - a >= 5 for a, b in pairwise(indices)))
        self.assertEqual(starts, inputs)

    def test_identical_r35_prompts_with_fresh_independent_ids(self):
        old, templates = campaign35.build(MODEL, VERSION, REV, SEED)
        originals = {(t.row["task"], t.row["cell"]): t for t in templates if t.row["repeat"] == 1}
        self.assertEqual(self.header["r35_code"], old["code"])
        self.assertEqual(Counter(Counter(t.text for t in self.trials).values()), {3: 8})
        ids = {t.row["id"] for t in self.trials}
        self.assertEqual(len(ids), 24)
        self.assertTrue(ids.isdisjoint(t.row["id"] for t in templates))
        for ordinal, t in enumerate(self.trials, 1):
            row = t.row
            self.assertEqual((row["ordinal"], row["repeat"], row["position"]),
                             (ordinal, (ordinal - 1) // 8 + 1, (ordinal - 1) % 8 + 1))
            original = originals[row["task"], row["cell"]]
            self.assertEqual(t.text, original.text)
            self.assertEqual(row["input_sha256"], digest(t.text.encode()))
            for key in ("level", "mode", "entries", "pages", "body_sha256", "guide_bytes", "prompt_bytes"):
                self.assertEqual(row[key], original.row[key])
            for private in (row["task"], row["cell"], row["id"], row["input_sha256"], SEED, MODEL, "hidden."):
                self.assertNotIn(private, t.text)

    def test_rebuild_is_deterministic_and_a_model_change_never_changes_prompts(self):
        self.assertEqual(campaign.build(MODEL, VERSION, REV, SEED), (self.header, self.trials))
        other, trials = campaign.build("gpt-other", VERSION, REV, SEED)
        self.assertNotEqual(other["plan"], self.header["plan"])
        self.assertEqual([t.text for t in trials], [t.text for t in self.trials])
        with self.assertRaises(ValueError):
            campaign.build(MODEL, VERSION, REV, "malformed")

    def test_incomplete_source_stops_before_issuing(self):
        previous, templates = campaign35.build(MODEL, VERSION, REV, SEED)
        missing = [t for t in templates if (t.row["task"], t.row["cell"]) != ("escaped3", "bare")]
        with patch.object(campaign35, "build", return_value=(previous, missing)):
            with self.assertRaisesRegex(ValueError, "八份"):
                campaign.build(MODEL, VERSION, REV, SEED)
