import unittest
import json
from pathlib import Path
from presets import count
from card import label
from store import seeds


class Check(unittest.TestCase):
    def verify(self, row, expected):
        self.assertIs(type(count(row)), int)
        self.assertEqual(count(row), expected)
        raw = json.dumps(row)
        self.assertEqual(label(raw), f"T{expected:02d}")
        self.assertEqual(seeds(raw), 8 * expected)

    def test_valid(self):
        for n in range(25):
            with self.subTest(n=n):
                self.verify({"trays": n, "id": 7}, n)

    def test_default(self):
        self.verify({"id": 6}, 6)
        self.verify({"trays": None}, 6)

    def test_invalid(self):
        for n in (-1, 25, False, True, 1.0, "1", {}, []):
            row = {"trays": n}
            for fn in (count, label, seeds):
                with self.subTest(n=n, fn=fn.__name__):
                    with self.assertRaisesRegex(ValueError, "^trays$"):
                        fn(row if fn is count else json.dumps(row))

    def test_examples(self):
        rows = json.loads(Path("examples.json").read_text(encoding="utf-8"))
        self.assertIsInstance(rows, list)
        self.assertTrue(all(isinstance(row, dict) for row in rows))
        self.assertTrue(any(type(r.get("trays")) is int and r["trays"] == 0 for r in rows))
        self.assertTrue(any(r.get("trays") is None for r in rows))
        for row in rows:
            count(row)
