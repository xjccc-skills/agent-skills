import unittest

from scoring45 import score, EXTRA, repairs37
from paper import encode
from test_runner28 import answer
from verify import TASKS


class Scoring(unittest.TestCase):
    def test_strict_checks_add_coverage_without_rewriting_r37(self):
        mutations = {
            'resume': ('recorded', 'owner == batch', 'owner <= batch'),
            'stale': ('finish', 'ticket == waiting', 'ticket >= waiting'),
            'zero': ('merge', 'value is None', 'value is None or value == old'),
        }
        for task in EXTRA:
            with self.subTest(task=task):
                edits = repairs37.reference(task)
                valid = score(task, encode(dict(answer=edits, ready=True)))
                self.assertEqual((valid['passed'], valid['extra']), (1, '1'))
                key, old, new = mutations[task]
                edits[key] = edits[key].replace(old, new)
                broken = score(task, encode(dict(answer=edits, ready=True)))
                self.assertEqual((broken['passed'], broken['extra']), (1, '0'))

    def test_invalid_answers_keep_failure_reason(self):
        for task in TASKS:
            result = score(task, '{}')
            self.assertFalse(result['passed'])
            self.assertTrue(result['failures'])
        for task in TASKS[6:]:
            self.assertTrue(score(task, answer(task))['passed'])
