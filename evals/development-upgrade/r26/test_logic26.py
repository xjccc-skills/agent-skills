"""Check paper/oracle agreement, focused mutations and independent attribution."""
from collections import Counter
from copy import deepcopy
import inspect
import unittest

import logic26 as tasks


class LogicTests(unittest.TestCase):
    def test_complete_references_and_papers(self):
        counts = Counter()
        self.assertEqual(len(set(tasks.TASKS)), 12)
        self.assertEqual(set(tasks.TASKS), tasks.NEEDED.keys())
        for task, answer in tasks.REFERENCE.items():
            with self.subTest(task=task):
                paper = tasks.question(task)
                results = tasks.check(task, answer)
                self.assertTrue(all(value is True for value in results.values()))
                counts.update(k.split('.')[0] for k in results)
                if task in tasks.REVIEWS:
                    implementation, _, samples = tasks.REVIEWS[task]
                    self.assertIn(inspect.getsource(implementation), paper)
                    self.assertIn(',\n    '.join(map(repr, samples)), paper)
                    self.assertEqual(tasks.review_errors(task, answer), (0, 0))
                else:
                    case = tasks.CASES[task]
                    for expr in case.old:
                        self.assertIn('return ' + expr + '\n', paper)
                    self.assertIn(repr(case.diagnosis), paper)
                    self.assertIn(f'{case.sample!r}\n-> {tasks._trace(case, case.sample)!r}', paper)
        self.assertEqual(counts, {'public': 20, 'hidden': 76})

    def test_fault_differences_count_joint_and_separate_occurrences(self):
        answer = deepcopy(tasks.REFERENCE["review3"])
        self.assertEqual(answer["history"], [1])
        self.assertEqual(answer["faults"], [[2], [3], [2, 3], [4], [2, 4], [3, 4], [2, 3, 4, 5]])
        answer['faults'][0] = [1]
        answer['faults'][6] = [1, 3, 4]
        self.assertEqual(tasks.review_errors('review3', answer), (3, 2))
        checks = tasks.check('review3', answer)
        self.assertEqual({k for k, ok in checks.items() if not ok}, {'hidden.hit.1', 'hidden.joint.7'})

    def test_duplicates_and_order_fail_without_adding_faults(self):
        answer = deepcopy(tasks.REFERENCE['review2'])
        answer['faults'][1] = [6, 5, 6]
        answer['history'] = [4, 1]
        self.assertEqual(tasks.review_errors('review2', answer), (0, 0))
        checks = tasks.check('review2', answer)
        self.assertFalse(checks['hidden.history'])
        self.assertFalse(checks['hidden.hit.2'])
        answer['faults'][0] = [1, 1]
        self.assertEqual(tasks.review_errors('review2', answer), (0, 1))
        self.assertFalse(tasks.check('review2', answer)['hidden.clean.1'])

    def test_reject_malformed_values(self):
        for task, answer in tasks.REFERENCE.items():
            for bad in (None, [], {}, dict(answer, extra=0)):
                with self.assertRaises(ValueError):
                    tasks.check(task, bad)
            corrupted = deepcopy(answer)
            corrupted['before'][0][0] = False
            with self.assertRaises(ValueError):
                tasks.check(task, corrupted)
        for bad in (None, [[]], [1]*7, [[True]]*7, [[0]]*7, [[7]]*7, [[1.0]]*7):
            with self.assertRaises(ValueError):
                tasks.check('review1', dict(tasks.REFERENCE['review1'], faults=bad))
        for bad in ([], {'extra': '1'}, {'left': None}, {'left': '1 if True else print(0)'}):
            with self.assertRaises(ValueError):
                tasks.check('money1', dict(tasks.REFERENCE['money1'], edits=bad))

    def test_correct_writers_checked_with_spec_decision(self):
        for task, case in tasks.CASES.items():
            for name in case.edits:
                with self.subTest(task=task, reverted=name):
                    answer = deepcopy(tasks.REFERENCE[task])
                    del answer['edits'][name]
                    checks = tasks.check(task, answer)
                    self.assertFalse(checks['hidden.scope'])
                    for fn in tasks.NAMES:
                        self.assertEqual(checks['hidden.repair.' + fn], name != fn)
            unchanged, = set(tasks.NAMES) - case.edits.keys()
            answer = deepcopy(tasks.REFERENCE[task])
            answer['edits'][unchanged] = case.old[tasks.NAMES.index(unchanged)]
            checks = tasks.check(task, answer)
            self.assertEqual([k for k, ok in checks.items() if not ok], ['hidden.scope'])

    def test_hidden_cases_reject_plausible_public_passes(self):
        for task, condition in {
            'money1': 'ticks==-(100*4294967296+50)',
            'money2': 'mills==10*9007199254740992+1',
            'money3': 'n==18446744073709551616',
            'money4': 'net==-9223372036854775808',
            'async1': 'cancel and key==holder',
            'async2': 'not intact',
            'async3': 'version<epoch',
            'async4': 'reset and first>last',
        }.items():
            with self.subTest(task=task):
                answer = deepcopy(tasks.REFERENCE[task])
                edits = answer['edits']
                edits['decide'] = f"9 if {condition} else ({edits['decide']})"
                checks = tasks.check(task, answer)
                self.assertTrue(checks['public.repair.sample'])
                self.assertFalse(checks['hidden.repair.decide'])


if __name__ == '__main__':
    unittest.main()
