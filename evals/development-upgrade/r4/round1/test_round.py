"""Check receipt reconciliation and agreement with the frozen first-turn archive."""
import json
from pathlib import Path
import tempfile
import unittest

import summarize


class Recompute(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for name in ("first.jsonl", "repair.jsonl")
                     for line in (summarize.HERE / name).read_text(encoding="utf-8").splitlines()]

    def reject(self, rows):
        with tempfile.TemporaryDirectory() as tmp:
            for batch, name in enumerate(("first.jsonl", "repair.jsonl")):
                content = "".join(json.dumps(r) + "\n" for r in rows if r["turn"] == batch)
                (Path(tmp) / name).write_text(content, encoding="utf-8")
            with self.assertRaises(ValueError):
                summarize.read(Path(tmp))

    def test_missing_or_duplicate(self):
        self.reject(self.rows[1:])
        self.reject(self.rows[:-1])
        self.reject(self.rows + [self.rows[-1]])

    def test_changed_input_or_measurement(self):
        original = self.rows[-1]["prompt_sha256"]
        self.rows[-1]["prompt_sha256"] = "other"
        self.reject(self.rows)
        self.rows[-1]["prompt_sha256"] = original
        self.rows[0]["receipt"]["eval_count"] = None
        self.reject(self.rows)

    def test_comparable_subset_and_attempt_totals(self):
        totals = {(k[0], k[1]): summarize.values(v) for k, v in summarize.report(summarize.read())}
        for arm, tokens, seconds, common in [
                ("空白", 5401, 190.533, 4509), ("R2", 18511, 660.885, 14089),
                ("R3", 13152, 405.176, 10361)]:
            total = totals[arm, "全部尝试"]
            self.assertEqual((total["tokens"], total["seconds"]), (tokens, seconds))
            self.assertEqual(totals[arm, "共同完整题"]["tokens"], common)
            rows = [r for r in self.rows if r["arm"] == arm]
            actual = sum(r["receipt"]["prompt_eval_count"] + r["receipt"]["eval_count"] for r in rows)
            self.assertEqual(total["total_tokens"], actual)
