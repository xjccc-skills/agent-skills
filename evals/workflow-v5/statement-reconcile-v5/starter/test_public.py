import unittest
from api import report
from models import Entry


class Public(unittest.TestCase):
    def test_one_positive(self):
        self.assertEqual(report([Entry("1", "A", 123)]), "1 entries\nA: +123")

    def test_empty(self):
        self.assertEqual(report([]), "0 entries")
