"""Check paired measurements. No inference, access to private logs or external writes."""
import csv
from itertools import product
from pathlib import Path


MODELS = ('gpt-6.3-astra', 'gpt-6.2-astra', 'gpt-6.2-sol', 'gpt-6.1-sol',
          'gpt-6.1-terra', 'gpt-6-astra', 'gpt-6-sol', 'gpt-6-luna')
TASKS = ('review', 'release', 'team', 'sync')
QUALITY = ('format', 'decision', 'evidence')
FILE = Path(__file__).with_name('trials.csv')


def read_trials():
    with FILE.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def compare(rows):
    expected = {(version, arm, model, task) for version, arms in [('R54', 'ABC'), ('R55', 'BC')]
                for arm, model, task in product(arms, MODELS, TASKS)}
    trials = {}
    for r in rows:
        key = r['version'], r['arm'], r['model'], r['task']
        if key not in expected or key in trials:
            raise ValueError(f'unexpected or duplicate trial {key}')
        if any(r[k] not in ('0', '1') for k in (*QUALITY, 'targetRead')):
            raise ValueError(f'invalid flag {key}')
        inputs, cached, outputs, requests = (int(r[k]) for k in ('input', 'cached', 'output', 'requests'))
        if not (0 <= cached <= inputs and min(inputs, outputs, requests) > 0):
            raise ValueError(f'invalid meter {key}')
        injected = (3 if r['task'] == 'sync' else 1) if r['arm'] == 'C' else 0
        if int(r['injected']) != injected or (r['targetRead'] == '1' and (r['arm'] == 'A' or requests < 2)):
            raise ValueError(f'inconsistent skill receipt {key}')
        trials[key] = dict(r, passed=int(all(r[k] == '1' for k in QUALITY)), tokens=inputs + outputs)
    if expected != trials.keys():
        raise ValueError(f'missing trials {expected - trials.keys()}')

    for arm, model, task in product('BC', MODELS, TASKS):
        old, new = (trials[v, arm, model, task] for v in ('R54', 'R55'))
        for field in QUALITY:
            if old[field] == '1' and new[field] == '0':
                raise ValueError(f'{field} regression: {arm} {model} {task}')

    totals = {}
    for version, arm in [('R54', 'A'), ('R54', 'B'), ('R55', 'B'), ('R54', 'C'), ('R55', 'C')]:
        group = [trials[version, arm, m, t] for m, t in product(MODELS, TASKS)]
        totals[version, arm] = {k: sum(int(r[k]) for r in group) for k in
                                ('passed', 'requests', 'targetRead', 'input', 'cached', 'output', 'tokens')}
    for arm in 'BC':
        if totals['R55', arm]['tokens'] >= totals['R54', arm]['tokens']:
            raise ValueError(f'no token saving in {arm}')
    return totals


if __name__ == '__main__':
    for pair, stats in compare(read_trials()).items():
        print(*pair, stats)
