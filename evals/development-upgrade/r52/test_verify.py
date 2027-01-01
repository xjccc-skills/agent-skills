import csv
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import verify


class Checks(unittest.TestCase):
    def setUp(self):
        with Path(__file__).with_name('trials.csv').open(encoding='utf-8', newline='') as f:
            self.rows = list(csv.DictReader(f))
        self.cache = next(r for r in self.rows if r['task'] == 'cache' and r['arm'] == 'C')

    def test_recorded_trials(self):
        verify.validate(self.rows)

    def test_missing_or_replaced_slot(self):
        with self.assertRaises(ValueError):
            verify.validate(self.rows[:-1])
        with self.assertRaises(ValueError):
            verify.validate(self.rows[:-1] + self.rows[1:2])

    def test_interrupted_is_not_zero(self):
        row = next(r for r in self.rows if r['status'] == 'interrupted')
        row['output'] = '0'
        with self.assertRaises(ValueError):
            verify.validate(self.rows)

    def test_corrupt_evidence(self):
        for field, value in [('injected', '0'), ('cached', '999999'), ('decision', '0'),
                             ('returned', 'clean-code/skills.md'), ('returned', '')]:
            with self.subTest(field=field, value=value):
                rows = [dict(r, **{field: value}) if r is self.cache else r for r in self.rows]
                with self.assertRaises(ValueError):
                    verify.validate(rows)

    def test_repeated_entries_count_separately(self):
        self.cache['returned'] = 'clean-code/SKILL.md|clean-code/SKILL.md'
        verify.validate(self.rows)
        output = StringIO()
        with redirect_stdout(output):
            verify.report('C', [self.cache])
        # One host injection plus two tool returns of the same entry.
        injected, covered, reads, repeats, docs = map(int, output.getvalue().split()[5:10])
        self.assertEqual((injected, covered, reads, repeats, docs), (1, 1, 2, 2, 2))
