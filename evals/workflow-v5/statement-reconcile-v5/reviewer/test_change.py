import unittest
from api import report
from models import Entry


class Maintenance(unittest.TestCase):
    def test_zero_visibility(self):
        rows = [Entry("1", "A", 10), Entry("2", "A", -10), Entry("3", "B", 1)]
        self.assertEqual(report(rows, include_zero=False), "3 entries\nB: +1")
        self.assertEqual(report(rows), "3 entries\nA: 0\nB: +1")

    def test_validation_kept(self):
        with self.assertRaises(ValueError):
            report([Entry("1", "A", True)], include_zero=False)
