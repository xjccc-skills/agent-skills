from unittest import TestCase

from verify import compare, read_trials


class PairedTrials(TestCase):
    def setUp(self):
        self.rows = read_trials()

    def trial(self, model, arm='B', task='release'):
        return next(r for r in self.rows if r['version'] == 'R55' and r['arm'] == arm
                    and r['model'] == model and r['task'] == task)

    def test_archived_totals_include_cached_input_once(self):
        stats = compare(self.rows)
        self.assertEqual([(v['passed'], v['tokens']) for v in stats.values()],
                         [(30, 335054), (31, 427132), (31, 377156), (31, 550652), (32, 405092)])

    def test_improving_one_trial_cannot_hide_another_regression(self):
        self.trial('gpt-6-luna').update(decision='1', evidence='1')
        self.trial('gpt-6-sol').update(decision='0', evidence='0')
        with self.assertRaisesRegex(ValueError, 'regression'):
            compare(self.rows)

    def test_protect_decision_even_when_evidence_previously_failed(self):
        self.trial('gpt-6-luna', 'C', 'team')['decision'] = '0'
        with self.assertRaisesRegex(ValueError, 'decision regression'):
            compare(self.rows)

    def test_each_mode_must_save_tokens(self):
        totals = compare(self.rows)
        savings = totals['R54', 'B']['tokens'] - totals['R55', 'B']['tokens']
        trial = self.trial('gpt-6-sol')
        trial['input'] = str(int(trial['input']) + savings)
        with self.assertRaisesRegex(ValueError, 'no token saving in B'):
            compare(self.rows)

    def test_missing_duplicate_and_corrupt_evidence(self):
        for rows in (self.rows[:-1], self.rows[:-1] + self.rows[:1]):
            with self.assertRaises(ValueError):
                compare(rows)
        for key, value in [('cached', '999999'), ('injected', '3'), ('format', 'yes')]:
            with self.subTest(field=key), self.assertRaises(ValueError):
                compare([dict(self.rows[0], **{key: value}), *self.rows[1:]])
