"""Recompute quality and usage without sending requests or reading private logs."""
import csv
from pathlib import Path

TASKS = {'cache': 'clean-code', 'channels': 'development-delivery', 'join': 'development-team'}
USAGE = ('requests', 'first', 'input', 'cached', 'output')


# Closed list of documents present in the audited R52 tool outputs.
DOCUMENTS = {
    'clean-code/SKILL.md', 'code-reviewer/SKILL.md', 'development-team/SKILL.md',
    'clean-code/references/concurrency.md', 'clean-code/references/regressions.md',
    'clean-code/references/principles.md', 'clean-code/references/decision-examples.md',
    'clean-code/references/refactoring.md', 'development-delivery/references/decisions.md',
    'development-delivery/references/phase-checks.md',
}


def returns(row):
    return row['returned'].split('|') if row['returned'] else []


def validate(rows):
    slots = {(task, arm) for task in TASKS for arm in 'ABCDE'}
    if len(rows) != len(slots) or {(x['task'], x['arm']) for x in rows} != slots:
        raise ValueError('trial inventory')
    ids = []
    for row in rows:
        arm, task = row['arm'], row['task']
        if (task, arm) == ('join', 'A'):
            if row['status'] != 'interrupted' or any(row[k] for k in (*USAGE, 'id', 'decision', 'qa', 'returned', 'injected', 'calls')):
                raise ValueError('incomplete trial must be unscored and unmetered')
            continue
        ids.append(int(row['id']))
        if row['status'] != 'complete' or row['qa'] not in ('pass', 'fail'):
            raise ValueError('unscored trial')
        if row['decision'] not in ('0', '1') or (row['qa'] == 'pass' and row['decision'] != '1'):
            raise ValueError('decision')
        requests, first, inputs, cached, output = (int(row[k]) for k in USAGE)
        if not (requests > 0 and 0 < first <= inputs and 0 <= cached <= inputs and output > 0):
            raise ValueError('usage')
        calls = int(row['calls'])
        if calls < 0 or (requests == 1) != (calls == 0) or (first == inputs) != (requests == 1):
            raise ValueError('requests')
        if row['injected'] != str(int(arm in 'CE')):
            raise ValueError('host injection')
        docs = returns(row)
        if not set(docs) <= DOCUMENTS:
            raise ValueError('unknown document')
        if (arm == 'A' and docs) or len(docs) < calls or (docs and not calls):
            raise ValueError('inconsistent document count')
    if sorted(ids) != list(range(1, len(rows))):
        raise ValueError('blind IDs')


def report(label, rows):
    observed = [r for r in rows if r['status'] == 'complete']
    counts = [sum(int(r[k]) for r in observed) for k in USAGE]
    targets = [returns(r).count(TASKS[r['task']] + '/SKILL.md') for r in observed]
    repeated = sum(max(0, n + int(r['injected']) - 1)
                   for r, n in zip(observed, targets, strict=True))
    print(label, len(rows), len(observed), sum(int(r['decision']) for r in observed),
          sum(r['qa'] == 'pass' for r in observed), sum(int(r['injected']) for r in observed),
          sum(n > 0 for n in targets), sum(targets), repeated, sum(len(returns(r)) for r in observed),
          *counts, counts[2] + counts[4])


def main():
    with Path(__file__).with_name('trials.csv').open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    validate(rows)
    print('arm planned complete correct passed injected entry_trials entry_reads repeats docs requests first input cached output total')
    report('all', rows)
    for arm in 'ABCDE':
        group = [r for r in rows if r['arm'] == arm]
        report(arm, group)
        report(arm + '-paired', [r for r in group if r['task'] != 'join'])


if __name__ == '__main__':
    main()
