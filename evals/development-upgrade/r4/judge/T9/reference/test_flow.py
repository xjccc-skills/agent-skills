import unittest
from kiosk import display


class Journey(unittest.TestCase):
    def test_edges(self):
        for minute, expected in [(59, "OFF"), (60, "ON"), (89, "ON"), (90, "OFF")]:
            self.assertEqual(display(60, 90, minute), expected)
