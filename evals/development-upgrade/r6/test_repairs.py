import csv
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

import verify_repairs as verify


class Archive(unittest.TestCase):
    def setUp(self):
        data = (verify.HERE / "results.jsonl").read_text(encoding="utf8")
        self.rows = [json.loads(line) for line in data.splitlines()]

    def test_complete_replay(self):
        out = StringIO()
        verify.write(verify.load(), out)
        self.assertEqual(out.getvalue(), (verify.HERE / "repairs.csv").read_text(encoding="utf8"))
        out.seek(0)
        for line in csv.DictReader(out):
            if line["task"] != "total":
                continue
            turns = [r["turn"] for r in self.rows if r["arm"] == line["arm"]]
            tokens = sum(c["response"][k] for t in turns for c in t["calls"]
                         for k in ("prompt_eval_count", "eval_count"))
            self.assertEqual(int(line["tokens"]), tokens)
            self.assertEqual(float(line["seconds"]), round(sum(t["elapsed_ns"] for t in turns)/1e9, 3))

    def test_missing_or_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rows in (self.rows[:-1], self.rows + self.rows[:1]):
                path = Path(tmp) / "rows"
                path.write_text("".join(json.dumps(r)+"\n" for r in rows), encoding="utf8")
                with self.assertRaises(ValueError):
                    verify.load(path)

    def test_forged_grade(self):
        self.rows[0]["turn"]["grade"]["bits"] = "invalid"
        with self.assertRaisesRegex(ValueError, "replay differs"):
            verify.validate(self.rows[0])

    def test_missing_usage(self):
        self.rows[0]["turn"]["calls"][0]["response"]["prompt_eval_count"] = None
        with self.assertRaisesRegex(ValueError, "measurement"):
            verify.validate(self.rows[0])

    def test_post_trial_diagnostic(self):
        import audit
        out = StringIO()
        audit.write(verify.load(), out)
        self.assertEqual(out.getvalue(), (verify.HERE / "audit.csv").read_text(encoding="utf8"))
        out.seek(0)
        zero = [row for row in csv.DictReader(out) if row["task"] == "D"]
        self.assertEqual(len(zero), 2)
        self.assertTrue(all(row["new_zero_check"] == "mismatch" for row in zero))
        self.assertEqual(sum(int(row["original_gate"]) for row in zero), 1)
