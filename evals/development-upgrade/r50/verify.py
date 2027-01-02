"""Offline consistency checks for the published R50 observations."""
import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent
TASKS = ('review', 'delivery', 'handoff')


def verify(rows):
    expected = {(arm, task) for arm in 'ABCDEGI' for task in TASKS}
    expected.update({('F', 'review'), ('H', 'review'), ('J', 'transfer'), ('K', 'transfer')})
    if len(rows) != len(expected) or {(r['arm'], r['task']) for r in rows} != expected:
        raise ValueError('missing or duplicate trial')
    if sorted(int(r['id']) for r in rows) != list(range(1, len(rows) + 1)):
        raise ValueError('invalid blind ID')
    for row in rows:
        first, inputs, cached, output, requests = (
            int(row[k]) for k in ('first', 'input', 'cached', 'output', 'requests')
        )
        if not (0 < first <= inputs and 0 <= cached <= inputs and output > 0
                and requests > 0 and (requests == 1) == (first == inputs)):
            raise ValueError('invalid usage')
        if row['qa'] not in ('pass', 'fail'):
            raise ValueError('unscored')
        if row['arm'] == 'A' and row['returned']:
            raise ValueError('unexpected skill return')
        calls = int(row['calls'])
        if calls < 0 or (calls == 0) != (requests == 1):
            raise ValueError('inconsistent call count')
        if row['returned'] and requests < 2:
            raise ValueError('missing post-read request')


def main():
    with (HERE / 'trials.csv').open(encoding='utf8', newline='') as stream:
        rows = list(csv.DictReader(stream))
    verify(rows)
    print('arm QA tool_reads requests first input cached output total')
    for arm in sorted({r['arm'] for r in rows}):
        group = [r for r in rows if r['arm'] == arm]
        counts = [sum(int(r[k]) for r in group)
                  for k in ('requests', 'first', 'input', 'cached', 'output')]
        print(arm, sum(r['qa'] == 'pass' for r in group),
              sum(bool(r['returned']) for r in group), *counts, counts[2] + counts[4])


if __name__ == '__main__':
    main()
