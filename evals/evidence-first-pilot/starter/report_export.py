import csv
import json
import sys
from pathlib import Path


def export(source, destination):
    rows = []
    with Path(destination).open('w', encoding='utf-8') as out:
        with Path(source).open(encoding='utf-8', newline='') as file:
            for row in csv.DictReader(file):
                name, cents = row['name'].strip(), int(row['cents'])
                if not name or cents < 0:
                    raise ValueError('invalid row')
                rows.append({'name': name, 'cents': cents})
        json.dump({'rows': rows}, out, ensure_ascii=False, separators=(',', ':'))
        out.write('\n')


def main():
    if len(sys.argv) != 3:
        print('usage: python -m report_export INPUT OUTPUT', file=sys.stderr)
        return 2
    try:
        export(sys.argv[1], sys.argv[2])
    except (OSError, ValueError, KeyError) as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
