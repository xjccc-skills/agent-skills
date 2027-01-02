"""Check and summarize the redacted trials. No private data or model access."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NEW = ('reuse', 'rollout')
PRIOR = ('delivery', 'handoff', 'review', 'transfer')
FIELDS = ('requests', 'first', 'input', 'cached', 'output')


def load(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def validate(rows):
    expected = {(a, t) for a in ('pilot', 'compact', 'final') for t in NEW + PRIOR}
    expected.update(('base', t) for t in NEW)
    if len(rows) != len(expected) or {(r['arm'], r['task']) for r in rows} != expected:
        raise ValueError('unpaired task')
    if sorted(int(r['id']) for r in rows) != list(range(1, len(rows) + 1)):
        raise ValueError('blind IDs')
    for r in rows:
        requests, first, inputs, cached, output = (int(r[k]) for k in FIELDS)
        if not (0 < first <= inputs and 0 <= cached <= inputs and output > 0 and requests > 0):
            raise ValueError('usage')
        if (requests == 1) != (first == inputs) or (r['returned'] and requests == 1):
            raise ValueError('tool evidence')
        if r['qa'] not in ('pass', 'fail'):
            raise ValueError('missing verdict')


def summary(rows):
    totals = [sum(int(r[k]) for r in rows) for k in FIELDS]
    return [sum(r['qa'] == 'pass' for r in rows), len(rows), *totals, totals[2] + totals[4]]


def main():
    rows = load(ROOT / 'trials.csv')
    validate(rows)
    prior = [r for r in load(ROOT.parent / 'r50/trials.csv') if r['arm'] in ('I', 'K')]
    if sorted((r['arm'], r['task']) for r in prior) != [('I', 'delivery'), ('I', 'handoff'),
                                                       ('I', 'review'), ('K', 'transfer')]:
        raise ValueError('historical comparison')
    print('group pass n requests first input cached output total')
    print('R51', *summary(rows))
    for suite, tasks in [('new', NEW), ('historical', PRIOR)]:
        for arm in ('base', 'pilot', 'compact', 'final'):
            group = [r for r in rows if r['arm'] == arm and r['task'] in tasks]
            if arm == 'base' and suite == 'historical':
                group = prior
            print(suite + '/' + arm, *summary(group))


if __name__ == '__main__':
    main()
