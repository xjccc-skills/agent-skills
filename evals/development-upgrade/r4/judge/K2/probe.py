import subprocess
import sys
import unittest
from rack import is_night


class Check(unittest.TestCase):
    def test_function(self):
        for hour in range(24):
            self.assertIs(is_night(hour), hour not in range(6, 22))

    def test_cli(self):
        for hour in (0, 5, 6, 17, 21, 22, 23):
            actual = subprocess.check_output([sys.executable, "-B", "rack.py", str(hour)])
            self.assertEqual(actual.decode().splitlines(), ["D" if 6 <= hour < 22 else "N"])
