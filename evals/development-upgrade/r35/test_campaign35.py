from collections import Counter
from unittest import TestCase
from unittest.mock import patch

import campaign35 as campaign
import campaign34
import evidence34
import evidence35
from paper import digest

VERSION = "codex-cli 0.178.0"
REV = "ba" * 20
SEED = "123456789abcdef0"


class Design(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header, cls.trials = campaign.build("gpt-example", VERSION, REV, SEED)

    def test_every_seed_rotation_balances_menu_and_position(self):
        self.assertEqual(campaign.CELLS, ("bare", "review_demand", "without_demand", "all_demand"))
        for i in range(4):
            schedule = list(campaign._schedule(f"{i:016x}"))
            self.assertEqual(len(schedule), 24)
            for start in range(0, 24, 4):
                block = schedule[start:start+4]
                self.assertEqual({x[1] for x in block}, set(campaign.CELLS))
                self.assertEqual([x[3] for x in block], [1, 2, 3, 4])
                if start < 16:
                    self.assertEqual({x[0] for x in block}, set(evidence35.TASKS))
            for index in (0, 1):
                self.assertEqual(len({(x[index], x[3]) for x in schedule[:16]}), 16)
            for cell in campaign.CELLS:
                first = [x[0] for x in schedule if x[1:3] == (cell, 1)]
                again = [x[0] for x in schedule if x[1:3] == (cell, 2)]
                self.assertCountEqual(first, evidence35.TASKS)
                self.assertEqual(again, [v for v in reversed(first) if v.endswith("3")])

    def test_unchanged_template_and_blinding(self):
        _, old = campaign34.build("gpt-example", VERSION, REV, SEED)
        menus = {t.row["cell"]: t for t in old if t.row["task"] == "transfer34"}
        self.assertEqual(Counter(Counter(t.text for t in self.trials).values()), {1: 8, 2: 8})
        self.assertEqual(len({t.row["id"] for t in self.trials}), 24)
        for t in self.trials:
            row = t.row
            original = menus[row["cell"]]
            body = evidence35.public(row["task"])
            self.assertEqual(t.text.replace(body, evidence34.public("transfer34")), original.text)
            self.assertEqual(row["input_sha256"], digest(t.text.encode()))
            self.assertEqual(row["body_sha256"], digest(body.encode()))
            self.assertEqual(row["prompt_bytes"], len(t.text.encode()))
            self.assertEqual((row["level"], row["mode"]), ("L2", "demand"))
            for key in ("entries", "pages", "guide_bytes"):
                self.assertEqual(row[key], original.row[key])
            for secret in (row["id"], row["cell"], row["task"], SEED, "gpt-example", "hidden."):
                self.assertNotIn(secret, t.text)
            if row["repeat"] == 2:
                first, = [s for s in self.trials[:16] if t.text == s.text]
                self.assertGreaterEqual(row["ordinal"] - first.row["ordinal"], 5)

    def test_model_not_used_as_prompt_or_menu_input(self):
        for seed, model in ((SEED, "gpt-other"), ("f" * 16, "gpt-example")):
            header, trials = campaign.build(model, VERSION, REV, seed)
            self.assertNotEqual(header["plan"], self.header["plan"])
            self.assertCountEqual([t.text for t in trials], [t.text for t in self.trials])
        with self.assertRaises(ValueError):
            campaign.build("codex/gpt-other", VERSION, REV, SEED)
        with patch.object(evidence35, "public", return_value="只返回位置"), self.assertRaises(ValueError):
            campaign.build("gpt-example", VERSION, REV, SEED)
