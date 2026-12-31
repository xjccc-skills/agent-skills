"""Reconcile the R23 report tables without using private responses or models."""
import unittest

from bootstrap24 import HERE
from materials23 import Materials, ROUTES, SUITES
from materials24 import FROZEN, PACKAGE


def table(column):
    text = (HERE / "R23-RESULTS.md").read_text(encoding="utf-8")
    body = text.split(f"| {column} |", 1)[1].split("\n\n", 1)[0]
    return [[v.strip().replace(",", "") for v in line.strip("|").split("|")]
            for line in body.splitlines()[2:]]


class ArchiveTests(unittest.TestCase):
    def test_local_patch_with_original_r23_guide_selection(self):
        frozen = {path: FROZEN[key].read_bytes() for key, path in PACKAGE.items()}
        self.assertEqual(len(frozen), 10)
        for suite, dynamic, size in [
            ("routing", False, 5593),
            ("retest", False, 29245),
            ("retest", True, 21375),
            ("full", False, 116128),
            ("full", True, 84488),
        ]:
            tasks = SUITES[suite][:1] if suite == "routing" else SUITES[suite]
            docs = Materials(dict(tasks=tasks, dynamic=dynamic))
            docs.contents.update(frozen)
            with self.subTest(suite=suite, dynamic=dynamic):
                self.assertEqual(sum(docs.opening(t, "C").guide_bytes for t in tasks), size)

    def test_distinct_batches_and_missing_accounting(self):
        *batches, total = table("批次")
        self.assertEqual([r[1] for r in batches], ["原版", "原版", "实测版", "实测版", "实测版", "最终版"])
        dev = len(SUITES["retest"])
        self.assertEqual([int(r[2]) for r in batches], [3, 3 * dev, 3 * dev, 3 * dev, 3 * len(ROUTES), 3])
        for name, _, planned, calls, measured, tokens in batches:
            self.assertEqual(int(calls), int(planned) + (2 * dev if name == "六题自主" else 0))
            self.assertEqual(int(measured), 0 if name == "默认连接预检" else int(calls))
            self.assertEqual(tokens == "—", measured == "0")
        self.assertEqual(sum(int(batches[i][2]) for i in (1, 2, 3, 5)), 57)
        self.assertEqual(int(batches[-1][-1]), 52537)
        sums = [sum(int(r[c]) for r in batches if r[c] != "—") for c in range(2, 6)]
        self.assertEqual(sums, [96, 108, 105, 1864450])
        self.assertEqual(sums, list(map(int, total[2:])))

    def test_same_six_and_no_double_counting(self):
        self.assertEqual(SUITES["retest"], ["review2", "money2", "async2", "db2", "repo2", "proof2"])
        rows = table("开发组")
        self.assertEqual([r[0] for r in rows], list("ABC"))
        data = [list(map(int, r[1:4])) for r in rows]
        self.assertEqual(data, [[103587, 104794, 103591], [110416, 110379, 221842], [109210, 109271, 219172]])
        for _, _, fixed, dynamic, change, first_f, first_d, retries in rows:
            self.assertEqual(change.replace("−", "-"), f"{int(dynamic) / int(fixed) - 1:+.2%}")
            self.assertEqual((first_f, first_d, retries), ("6/6", "6/6", "0/12"))
        self.assertEqual([sum(col) for col in zip(*data)], [int(r[-1]) for r in table("批次")[1:4]])
        self.assertEqual(data[2][1] - data[2][0], 61)
        self.assertEqual(data[0][1] - data[0][0], 1207)

    def test_additional_session_cost(self):
        *stages, total = table("实测版 C 的阶段")
        fixed, dynamic = map(int, table("开发组")[2][2:4])
        self.assertEqual(list(map(int, total[1:4])), [fixed, dynamic, dynamic - fixed])
        self.assertEqual([sum(int(r[i]) for r in stages) for i in range(1, 4)], list(map(int, total[1:4])))
        self.assertEqual(int(stages[0][2]), 107796)
        self.assertEqual(int(stages[1][3]), 2105)
        for _, old, new, delta, rate in stages:
            self.assertEqual(int(delta), int(new) - int(old))
            self.assertEqual(rate, f"{int(delta)/(dynamic-fixed):.2%}")

    def test_independent_routing(self):
        rows = table("选读组")
        self.assertEqual([r[0] for r in rows], list("ABC"))
        required = sum(len(pages) for _, pages in ROUTES.values())
        self.assertEqual((len(ROUTES), required), (12, 14))
        self.assertEqual([int(row[5]) for row in rows], [196975, 212783, 209893])
        self.assertEqual(sum(int(row[5]) for row in rows), int(table("批次")[4][-1]))
        for (_, exact, extra, hit, precision, tokens, cost), passed in zip(rows, [10, 12, 11]):
            self.assertEqual(exact, f"{passed}/{len(ROUTES)}")
            self.assertEqual(int(extra), len(ROUTES) - passed)
            selected = required + int(extra)
            self.assertEqual(hit, f"{required}/{selected}")
            self.assertEqual(precision, f"{required/selected:.2%}")
            self.assertEqual(round(int(tokens) / passed), int(cost))
