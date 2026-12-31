import unittest
from unittest.mock import patch
from types import SimpleNamespace

import campaign33 as c
import evidence33
import host33
from paper import digest, encode
from replay31 import archived_guides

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
        for task in evidence33.TASKS:
            sequence = [t for t in trials if t.row["task"] == task]
            self.assertEqual(len(sequence), 12)
            self.assertEqual({t.row["cell"] for t in sequence[:6]}, set(c.CELLS))
            for left, right in zip(sequence[:6], reversed(sequence[6:]), strict=True):
                self.assertEqual(left.text, right.text)
                self.assertEqual((left.row["repeat"], right.row["repeat"]), (1, 2))
                self.assertEqual(left.row["position"] + right.row["position"], 7)
                self.assertEqual(left.text.count(evidence33.public(task)), 1)
                self.assertEqual(left.row["input_sha256"], digest(left.text.encode()))
                for label in (left.row["cell"], left.row["id"], MODEL, task, "hidden.", SEED):
                    self.assertNotIn(label, left.text)

    def test_frozen_r32_papers_and_material_scope(self):
        # These six hashes identify the Mac inputs independently of the new scheduler.
        import csv
        with (c.HERE / "history/scores.csv").open(encoding="utf-8") as src:
            old = list(csv.DictReader(src))
        ordinals = dict(bare=4, review_fixed=5, review_demand=6, without_fixed=16,
                        without_demand=20, all_demand=18)
        with archived_guides():
            _, trials = c.build(MODEL, VERSION, REV, SEED)
        for t in trials:
            row = old[ordinals[t.row["cell"]]]
            self.assertEqual(t.row["guide_bytes"], int(row["first_guide_bytes"]))
            self.assertEqual(t.row["level"], "L2")
            if t.row["task"] == "new-review2":
                self.assertEqual(c.fingerprint([t.text, {}]), row["input_sha256"])

    def test_model_does_not_change_materials(self):
        other, trials = c.build("gpt-other", VERSION, REV, SEED)
        self.assertNotEqual(self.header["plan"], other["plan"])
        self.assertEqual([t.text for t in self.trials], [t.text for t in trials])
        with self.assertRaises(ValueError):
            c.build("codex/gpt-other", VERSION, REV, SEED)


class Catalog(unittest.TestCase):
    def select(self, *entries):
        raw = SimpleNamespace(stdout=encode(dict(models=list(entries))))
        with patch("native32._metadata", return_value=raw) as metadata, patch("native32._version", return_value=VERSION):
            selected = host33.select()
            args = metadata.call_args.args
            self.assertIn('forced_login_method="chatgpt"', args)
            self.assertIn('openai_base_url="https://chatgpt.com/backend-api/codex"', args)
            return selected

    def test_official_low_and_duplicate_spelling(self):
        eligible = dict(slug="codex/" + MODEL, visibility="list", supported_in_api=True,
                        supported_reasoning_levels=[dict(effort="low")])
        bare = dict(eligible, slug=MODEL)
        high = dict(eligible, slug="gpt-other", supported_reasoning_levels=[dict(effort="high")])
        self.assertEqual(self.select(dict(eligible, slug="x/gpt-demo"), high, eligible, bare), (VERSION, MODEL))
        for entries in ((high,), (dict(eligible, visibility="hidden"),), (eligible, eligible),
                        (eligible, dict(high, slug=MODEL)), (dict(eligible, supported_in_api=False),)):
            with self.assertRaises(ValueError):
                self.select(*entries)
        with patch("native32.select", return_value=(VERSION, MODEL)) as gate:
            self.assertEqual(host33.select(MODEL), (VERSION, MODEL))
            gate.assert_called_once_with(MODEL)
