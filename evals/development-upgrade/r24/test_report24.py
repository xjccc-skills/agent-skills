"""Check reporting across incomplete pairs and retries without issuing requests."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from materials24 import build
from records23 import unknown
from report24 import deliver
from test_runner24 import answer
from trials24 import trial


class ReportTests(unittest.TestCase):
    def test_missing_first_and_recovered_invalid_are_distinct(self):
        plan, book, papers = build(dict(models=["m"], tasks=["proof2"], repeats=2,
                                        mode="both", host="ollama", reader="local", retry=True,
                                        effort=None, max_output=2048, seed="0000000000000000"))

        def ask(row, phase, paper):
            if row["arm"] == "C" and row["mode"] == "demand" and phase == "first":
                if row["repeat"] == 1:
                    return unknown("missing"), []
                return unknown("ok", "{"), []
            return unknown("ok", answer("proof2")), []

        rows = [trial(book, r, papers[r["id"]], ask) for r in plan["trials"]]
        out = Path(self.enterContext(TemporaryDirectory()))
        deliver(out, plan, rows, "root")
        with (out / "totals.csv").open(encoding="utf-8", newline="") as stream:
            candidate, = [r for r in csv.DictReader(stream) if r["dimension"] == "all"
                          and r["mode"] == "demand" and r["arm"] == "C"]
        self.assertEqual((candidate["planned"], candidate["first_sent"], candidate["retry"]), ("2", "1", "1"))
        self.assertEqual((candidate["retry_rate"], candidate["dev_retry_rate"]), ("0.5", "1.0"))
        self.assertEqual((candidate["recovered"], candidate["tokens_per_success"]), ("1", ""))
        report = (out / "REPORT.md").read_text(encoding="utf-8")
        self.assertIn("原题（1/6 题）", report)
        self.assertIn("完整配对 1/2", report)
        self.assertIn("首答无效 1", report)
        self.assertIn("末次无效 0", report)
        self.assertIn("| demand C | 0/1 | 1/1 | 100.00% | 1/1 |", report)
