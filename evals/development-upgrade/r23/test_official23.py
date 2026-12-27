"""Check the published R22 aggregate tables. No model calls or raw answers."""
import unittest

from bootstrap23 import HERE
from selection import SCENARIOS


def rows(first_column):
    report = (HERE / "R22-OFFICIAL.md").read_text(encoding="utf-8")
    table = report.split(f"| {first_column} |", 1)[1].split("\n\n", 1)[0]
    return [[cell.strip().replace(",", "") for cell in line.strip("|").split("|")]
            for line in table.splitlines()[2:]]


def counts(pair):
    passed, total = pair.split("/")
    return int(passed), int(total)


class OfficialArchive(unittest.TestCase):
    def test_batches(self):
        batches = rows("批次")
        self.assertEqual(len(batches), 3)
        for _, tasks, issued, _, _, excluded, pairs, _ in batches:
            kept, planned = counts(pairs)
            self.assertEqual(planned, 9 * int(tasks))
            self.assertEqual(int(issued), 3 * planned)
            self.assertEqual(kept + int(excluded), planned)
        for column, total in ((2, 513), (3, 3), (4, 25), (7, 2)):
            self.assertEqual(sum(int(row[column]) for row in batches), total)

    def test_development(self):
        cases = rows("原题")
        arms = rows("开发组")
        self.assertEqual(len(cases), 6)
        self.assertEqual([row[0] for row in arms], list("ABC"))
        for index, row in enumerate(arms, 1):
            _, first, final, rate, retries, retry_rate, _, evidence, initial, cost, unit = row
            passed, total = counts(final)
            results = [counts(case[index]) for case in cases]
            self.assertEqual((passed, total), tuple(map(sum, zip(*results))))
            self.assertEqual(counts(evidence), tuple(map(sum, zip(results[0], results[4], results[5]))))
            self.assertEqual(total, counts(rows("批次")[1][6])[0])
            self.assertEqual(first, final)
            self.assertEqual(rate, f"{passed / total:.2%}")
            self.assertEqual(retry_rate, f"{int(retries) / total:.2%}")
            self.assertEqual(int(unit), round(int(cost) / passed))
            self.assertEqual(initial == cost, retries == "0")
        self.assertEqual(sum(int(row[4]) for row in arms), 3)
        self.assertEqual(int(arms[2][8]) - int(arms[1][8]), 3219)
        self.assertEqual(int(arms[2][9]) - int(arms[1][9]), -15923)

    def test_selection(self):
        arms = rows("选读组")
        self.assertEqual([row[0] for row in arms], list("ABC"))
        required = 8 * sum(len(pages) for _, pages in SCENARIOS)
        for _, exact, rate, missed, extra, chosen, precision, needed, recall, cost, unit in arms:
            passed, total = counts(exact)
            self.assertEqual(total, 8 * len(SCENARIOS))
            self.assertEqual(total, counts(rows("批次")[2][6])[0])
            self.assertEqual(rate, f"{passed / total:.2%}")
            hits = required - int(missed)
            selected = hits + int(extra)
            self.assertEqual(counts(chosen), (hits, selected))
            self.assertEqual(counts(needed), (hits, required))
            self.assertEqual(precision, f"{hits / selected:.2%}")
            self.assertEqual(recall, f"{hits / required:.2%}")
            self.assertEqual(int(unit), round(int(cost) / passed))
        self.assertEqual(arms[1][1:9], arms[2][1:9])
        self.assertEqual(int(arms[2][9]) - int(arms[1][9]), 9599)
