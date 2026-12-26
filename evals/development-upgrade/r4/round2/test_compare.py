"""Archive integrity checks. Never execute submitted answers."""
import csv
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

import compare


class R4Comparison(unittest.TestCase):
    def setUp(self):
        self.rows = [[json.loads(line) for line in (compare.HERE / name).read_text(encoding="utf8").splitlines()]
                     for name in ("first.jsonl", "repair.jsonl")]

    def rejects(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, rows in zip(("first.jsonl", "repair.jsonl"), self.rows):
                (Path(tmp) / name).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf8")
            with self.assertRaises(ValueError):
                compare.read(Path(tmp))

    def test_missing_or_duplicate(self):
        self.rows[0].append(self.rows[0][0])
        self.rejects()
        self.rows[0].pop()
        self.rows[1].pop()
        self.rejects()

    def test_mismatched_weights(self):
        self.rows[1][0]["digest"] = compare.DIGEST[:12] + "0" * 52
        self.rejects()

    def test_feedback_eligibility(self):
        original = next(r for r in self.rows[0] if r["verdict"] == "veto")
        original["feedback"] = "unexpected"
        self.rejects()

    def test_wrong_prompt(self):
        self.rows[1][0]["prompt_sha256"] = "changed"
        self.rejects()

    def test_wrong_result(self):
        self.rows[0][0]["pass"] = not self.rows[0][0]["pass"]
        self.rejects()

    def test_missing_tokens(self):
        self.rows[0][0]["receipt"]["eval_count"] = None
        self.rejects()

    def test_results_and_costs(self):
        output = StringIO()
        compare.write_csv(compare.read(), output)
        self.assertEqual(output.getvalue(), (compare.HERE / "summary.csv").read_text(encoding="utf8"))
        output.seek(0)
        for total in csv.DictReader(output):
            if total["task"] != "attempted":
                continue
            records = [r for turn in self.rows for r in turn if r["arm"] == total["arm"]]
            tokens = sum(r["receipt"]["prompt_eval_count"] + r["receipt"]["eval_count"] for r in records)
            seconds = sum(r["elapsed_ns"] for r in records) / 1e9
            self.assertEqual(int(total["total_tokens"]), tokens)
            self.assertEqual(float(total["total_seconds"]), round(seconds, 3))
            self.assertEqual(int(total["repairs"]), len(records) - 5)
