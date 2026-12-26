import unittest
import json
from wire import FIELDS
from kiosk import display
from server import packet
from panel import lit


class Check(unittest.TestCase):
    def test_wire(self):
        self.assertIn(FIELDS, [("begin", "end"), ("begin", "length")])
        for a, b in [(87, 96), (0, 1440), (1439, 1440)]:
            expected = {"begin": a, FIELDS[1]: b if FIELDS[1] == "end" else b - a}
            self.assertEqual(json.loads(packet(a, b)), expected)
            for now in [a, b - 1, b] if b < 1440 else [a, b - 1]:
                self.assertIs(lit(json.dumps(expected), now), now < b)

    def test_screen(self):
        for a, b in [(60, 90), (313, 314), (0, 1440), (17, 1411)]:
            for now in {a, b, a - 1, b - 1, (a + b) // 2} & set(range(1440)):
                with self.subTest(a=a, b=b, now=now):
                    self.assertEqual(display(a, b, now), "ON" if a <= now < b else "OFF")
