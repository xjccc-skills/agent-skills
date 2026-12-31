"""Reconcile the two R24 main-batch accounts. No receipts or model access required."""
from hashlib import sha256
import unittest

from bootstrap25 import HERE


REPORT = (HERE / "results" / "REPORT.md").read_bytes()
SECTIONS = REPORT.decode().split("\n## ")[1:]
HISTORY = (HERE.parent / "r24" / "R24-RESULTS.md").read_text(encoding="utf-8")
SUMMARY = (HERE / "R24-RESULTS.md").read_text(encoding="utf-8")


def table(section, header):
    body = section.split("| " + header + " |", 1)[1].split("\n\n", 1)[0]
    return [[v.strip().replace(",", "") for v in line.strip("|").split("|")]
            for line in body.splitlines()[2:]]


def scores(section):
    return {key: values for key, *values in table(section, "模式 / 组 | 首答")}


def numerator(value):
    count, denominator = value.split("/")
    if denominator != "6":
        raise ValueError("expected six paired papers")
    return int(count)


class ArchiveTests(unittest.TestCase):
    def test_main_batch_matches_local_review(self):
        self.assertEqual(sha256(REPORT).hexdigest(),
                         "e9a425ac884521fbca4f1721c2d8da57d4aec65abdf675aae35aea381e6fd751")
        self.assertEqual([s.splitlines()[0] for s in SECTIONS], ["原题（6/6 题）", "新题（6/24 题）"])
        for suite, arm, fixed, demand, cost_f, cost_d, change in table(HISTORY, "题集"):
            rows = scores(SECTIONS[{"原六题": 0, "新题抽样": 1}[suite]])
            for mode, passes, cost in [("fixed", fixed, cost_f), ("demand", demand, cost_d)]:
                first, final, _, _, _, _, tokens, _ = rows[mode + " " + arm]
                self.assertEqual(passes, f"{numerator(first)} → {numerator(final)}")
                self.assertEqual(cost, tokens)
            self.assertEqual(change.replace("−", "-"), f"{int(cost_d) / int(cost_f) - 1:+.2%}")

    def test_all_paired_differences(self):
        for section in SECTIONS:
            cells = scores(section)
            pairs = table(section, "左组")
            self.assertEqual(len(pairs), 7)
            for left, right, n, outcomes, delta, change in pairs:
                a, b = (cells[k.replace("-", " ")] for k in (left, right))
                wins, losses, ties = map(int, outcomes.split("/"))
                self.assertEqual(wins + losses + ties, int(n))
                self.assertEqual(wins - losses, numerator(b[1]) - numerator(a[1]))
                self.assertEqual(int(delta), int(b[6]) - int(a[6]))
                self.assertEqual(change, f"{int(delta) / int(a[6]):.2%}")

    def test_combined_costs(self):
        old, sample = map(scores, SECTIONS)
        totals = {}
        for key, *row in table(SUMMARY, "模式与组别"):
            cells = (old[key], sample[key])
            first, passed = [sum(numerator(r[k]) for r in cells) for k in (0, 1)]
            retries = sum(r[3] != "—" for r in cells)
            before, retry, cost = [sum(int(r[k].replace("—", "0")) for r in cells) for k in (4, 5, 6)]
            self.assertEqual(cost, before + retry)
            self.assertEqual(row, [f"{first}/12", f"{passed}/12", f"{retries}/12", str(before),
                                   str(retry or "—"), str(cost), str(round(cost / passed))])
            totals[key] = (first, passed, retries, cost)
        self.assertEqual([sum(v) for v in zip(*totals.values())], [70, 71, 1, 1150502])
        self.assertEqual([sum(int(r[6]) for r in rows.values()) for rows in (old, sample)], [571575, 578927])

        costs = [sum(totals[mode + " " + arm][3] for mode in ("fixed", "demand")) for arm in "ABC"]
        self.assertEqual(costs, [364226, 400992, 385284])
        a, b, c = costs
        saving = 1 - totals["demand C"][3] / totals["fixed C"][3]
        for rate in (1 - c / b, 1 - (c / 24) / (b / 23), c / a - 1, saving):
            self.assertIn(f"{rate:.2%}", SUMMARY)

    def test_observed_reads(self):
        for i, section in enumerate(SECTIONS):
            routes = table(section, "模式 / 组 | 首答指南字节")
            self.assertEqual([int(r[1]) for r in routes], [29245, 29190, 21375, 21320])
            for arm, row in zip("BC", routes[2:]):
                self.assertEqual(row[0], "demand " + arm)
                self.assertEqual(row[2:8], ["0", f"{i}/6", "6", "0", "—", "0.00%"])
                self.assertEqual(int(row[-1]), int(i == 1 and arm == "B"))
