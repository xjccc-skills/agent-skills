import csv
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

import compare


class Archive(unittest.TestCase):
    def setUp(self):
        data = (compare.HERE / "results.jsonl").read_text(encoding="utf8")
        self.records = [json.loads(line) for line in data.splitlines()]

    def test_totals(self):
        out = StringIO()
        compare.write_csv(compare.read(), out)
        self.assertEqual(out.getvalue(), (compare.HERE / "summary.csv").read_text(encoding="utf8"))
        out.seek(0)
        for row in csv.DictReader(out):
            if row["task"] != "total":
                continue
            turns = [t for r in self.records if r["arm"] == row["arm"] for t in r["turns"]]
            tokens = sum(c["response"][k] for t in turns for c in t["calls"]
                         for k in ("prompt_eval_count", "eval_count"))
            self.assertEqual(int(row["total_tokens"]), tokens)
            self.assertEqual(float(row["total_seconds"]), round(sum(t["elapsed_ns"] for t in turns)/1e9, 3))
            self.assertEqual(int(row["repairs"]), len(turns)-5)

    def test_duplicate_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"broken"
            for rows in (self.records[:-1], self.records + self.records[:1]):
                path.write_text("".join(json.dumps(r)+"\n" for r in rows), encoding="utf8")
                with self.assertRaises(ValueError):
                    compare.read(path)

    def test_bad_receipt(self):
        row = self.records[0]
        row["turns"][0]["receipts"]["unknown"] = {}
        with self.assertRaisesRegex(ValueError, "replay mismatch"):
            compare.validate(row)

    def test_unmeasured_and_wrong_prompt(self):
        row = self.records[0]
        call = row["turns"][0]["calls"][0]
        call["response"]["eval_count"] = 0
        with self.assertRaisesRegex(ValueError, "measurement"):
            compare.validate(row)
        call["response"]["eval_count"] = 1
        call["request"] = ""
        with self.assertRaisesRegex(ValueError, "request"):
            compare.validate(row)

    def test_inventory_diagnostic(self):
        """Secondary count of affected inputs. Never changes the three frozen risk groups."""
        from itertools import product
        from project import result

        for record in self.records:
            if record["task"] != "D":
                continue
            for turn in record["turns"]:
                errors = 0
                for old, new, done, version in product((None, 0, 13), (None, 0, 9), (False, True), (4, 5, 6)):
                    stock = new if done and version > 5 and new is not None else old
                    expected = -1 if stock is None else stock
                    actual = result(turn["files"], "D", (old, new, done, version, 5))
                    errors += actual != expected
                self.assertEqual(errors, {"before": 19, "after": 29}[record["arm"]])
