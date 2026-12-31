import unittest
from card import label
from store import seeds


class Contract(unittest.TestCase):
    def test_consumers(self):
        for raw, tag, total in [('{"trays":0}', "T00", 0), ("{}", "T06", 48),
                                ('{"trays":null}', "T06", 48), ('{"trays":24}', "T24", 192)]:
            self.assertEqual((label(raw), seeds(raw)), (tag, total))

    def test_invalid(self):
        for raw in ('{"trays":true}', '{"trays":1.0}', '{"trays":25}', '{"trays":"3"}'):
            for fn in (label, seeds):
                with self.assertRaisesRegex(ValueError, "^trays$"):
                    fn(raw)
