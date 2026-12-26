import unittest
from api import report
from models import Entry
from service import summarize
from client import render


class Hidden(unittest.TestCase):
    def test_filter(self):
        self.assertEqual(report([Entry("1", "A", 2), Entry("2", "B", 3)], "B"), "1 entries\nB: +3")

    def test_duplicate_outside_filter(self):
        with self.assertRaises(ValueError):
            report([Entry("1", "A", 2), Entry("1", "B", 3)], "A")

    def test_exact_amount(self):
        for invalid in (True, 1.0, 0):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                summarize([Entry("1", "A", invalid)])

    def test_identifier_and_filter(self):
        for entry in (Entry("", "A", 1), Entry("1", "", 1)):
            with self.assertRaises(ValueError):
                summarize([entry])
        with self.assertRaises(ValueError):
            summarize([], "")

    def test_order_and_zero(self):
        rows = [Entry("1", "B", 1), Entry("2", "A", -1), Entry("3", "B", -1)]
        self.assertEqual(report(rows), "3 entries\nA: -1\nB: 0")

    def test_client_validates(self):
        for summary in ({"count": True, "balances": {}}, {"count": 1, "balances": {"A": True}}):
            with self.assertRaises(ValueError):
                render(summary)

    def test_input_unchanged(self):
        rows = [Entry("1", "A", 1)]
        summary = summarize(rows)
        summary["balances"]["A"] = 2
        self.assertEqual(summarize(rows), {"count": 1, "balances": {"A": 1}})
        self.assertEqual(rows, [Entry("1", "A", 1)])
