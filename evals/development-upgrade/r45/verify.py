"""Verify the public R45 rows and recompute the three paired summaries offline."""
import csv
import itertools
from pathlib import Path
import re
from statistics import median


HERE = Path(__file__).resolve().parent
ARMS = ('bare', 'main', 'final')
TASKS = ('resume', 'stale', 'zero', 'new-review2', 'contrast33', 'escaped3',
         'edge-money1', 'edge-async1', 'eng21', 'eng24', 'hard-proof1', 'hard-proof2')
ORDERS = list(itertools.permutations(ARMS))
NUMBERS = ('guide_bytes', 'public', 'passed', 'ready', 'input_tokens', 'cached_input_tokens',
           'cache_write_input_tokens', 'output_tokens', 'reasoning_output_tokens', 'total')


def require(condition, problem):
    if not condition:
        raise ValueError(problem)


def validate(rows):
    require(len(rows) == 72, 'expected 72 trials')
    seen = {}
    for i, row in enumerate(rows):
        repeat, offset = divmod(i, 36)
        task, pos = divmod(offset, 3)
        order = ORDERS[task % 6]
        arm = (order[::-1] if repeat else order)[pos]
        line = f'trial {i + 1}'
        require((row['n'], row['task'], row['repeat'], row['position'], row['arm']) ==
                (str(i + 1), TASKS[task], str(repeat + 1), str(pos + 1), arm), line + ' order')
        require(row['status'] == 'ok' and re.fullmatch('[0-9a-f]{64}', row['sha256']), line + ' status')
        for key in NUMBERS:
            require(re.fullmatch('[0-9]+', row[key]), line + ' ' + key)
            row[key] = int(row[key])
        require(all(row[k] in (0, 1) for k in ('ready', 'public', 'passed')), line + ' flags')
        require(bool(row['passed']) == (not row['failures']) and row['passed'] <= row['public'], line + ' score')
        require(row['input_tokens'] + row['output_tokens'] == row['total'] and
                row['cached_input_tokens'] + row['cache_write_input_tokens'] <= row['input_tokens'] and
                row['reasoning_output_tokens'] <= row['output_tokens'], line + ' usage')
        require(row['extra'] == ('1' if task < 3 else ''), line + ' supplementary probe')
        materials = tuple(row[k] for k in ('sha256', 'guide_bytes', 'entries', 'pages'))
        require(seen.setdefault((task, arm), materials) == materials, line + ' repeat')
        require(bool(row['guide_bytes']) == bool(row['entries']) == (arm != 'bare') and
                bool(row['pages']) == (arm == 'final'), line + ' guide')
    require(len({v[0] for v in seen.values()}) == 36, 'unexpected prompt reuse')
    for i in range(len(TASKS)):
        require(seen[i, 'main'][2] == seen[i, 'final'][2], 'role mismatch')


def main():
    with (HERE / 'trials.csv').open(encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f))
    validate(rows)
    groups = {a: [r for r in rows if r['arm'] == a] for a in ARMS}
    for arm, group in groups.items():
        totals = {key: sum(r[key] for r in group) for key in NUMBERS}
        totals['both'] = sum(a['passed'] * b['passed'] for a, b in zip(group[:12], group[12:], strict=True))
        totals['false_ready'] = sum(r['ready'] and not r['passed'] for r in group)
        totals['median_tokens'] = median(r['total'] for r in group)
        totals['tokens_per_pass'] = round(totals['total'] / totals['passed'], 2)
        print(arm, totals)
    for arm in ('bare', 'main'):
        pairs = list(zip(groups['final'], groups[arm], strict=True))
        differences = [x['total'] - y['total'] for x, y in pairs]
        print('final vs', arm, 'wins/ties/losses',
              [sum(x['passed'] - y['passed'] == d for x, y in pairs) for d in (1, 0, -1)],
              'token delta', sum(differences), 'range', min(differences), max(differences))


if __name__ == '__main__':
    main()
