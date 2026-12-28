"""Check published aggregates and the complete frozen inputs without private files."""
import csv
from hashlib import sha256
import json
from unittest import TestCase

from bootstrap28 import HERE
import materials28 as m
from test_runner27 import config


class Archive(TestCase):
    def test_r27_issued_only_arithmetic(self):
        with (HERE / "R27-focus.csv").open(encoding="utf-8", newline="") as stream:
            cells = list(csv.DictReader(stream))
        self.assertEqual({(r["mode"], r["arm"]) for r in cells},
                         {(mode, arm) for mode in ("fixed", "demand") for arm in "ABC"})
        issued = {}
        for row in cells:
            self.assertEqual(int(row["issued"]) + int(row["reused"]), 6)
            stats = ("first", "complete", "retries", "first_tokens", "retry_tokens", "tokens")
            if int(row["reused"]):
                self.assertTrue(all(row[k] == "" for k in stats))
                continue
            values = {k: int(row[k]) for k in stats}
            self.assertEqual(values["first_tokens"] + values["retry_tokens"], values["tokens"])
            issued[row["mode"], row["arm"]] = values
        self.assertEqual(len(issued), 4)
        self.assertEqual([sum(r[k] for r in issued.values()) for k in stats],
                         [19, 24, 5, 374230, 80331, 454561])
        fixed, demand = issued["fixed", "C"], issued["demand", "C"]
        self.assertEqual([fixed[k] - demand[k] for k in stats[3:]], [1757, 16469, 18226])
        text = (HERE / "R27-RESULTS.md").read_text(encoding="utf-8")
        for field in ("first_tokens", "tokens"):
            self.assertIn(f'{1 - demand[field] / fixed[field]:.2%}', text)

    def test_original_prompt_digests_captured_at_62814ed(self):
        # Digest the original question, prompt, and complete menu bodies for both modes.
        for reader, frozen in (("local", "f7947eb22e9ed411a92d8e250e6aa978d32c48a6da45fab853a726a8bfaf851f"),
                               ("tool", "3947d75267d93f6aa400a26b8687db0676d0c49d43c73f033bfc569eb7350010")):
            book = m.Book(dict(config(tasks=m.RETEST), reader=reader))
            for arm, digest in (("A", "9944f7d25331cb2e8329cd54a65278ac97670032b713b6f5851fdaad9038a712"),
                                ("B", frozen)):
                records = []
                for task in m.RETEST:
                    for mode in ("fixed", "demand"):
                        row = dict(arm=arm, mode=mode, task=task)
                        menu = json.dumps(book.offered(row), ensure_ascii=False, sort_keys=True)
                        records.append(book.opening(row).text + menu)
                self.assertEqual(sha256("".join(sorted(records)).encode()).hexdigest(), digest)

    def test_current_guide_sizes_match_actual_papers(self):
        text = (HERE / "README.md").read_text(encoding="utf-8")
        book = m.Book(config(tasks=m.SUITES["all"]))
        for name, tasks in (("原 114 题", m.RETEST), ("新 24 题", m.NEW), ("全 138 题", m.SUITES["all"])):
            sizes = []
            for arm in "BC":
                for mode in ("fixed", "demand"):
                    sizes.append(sum(book.opening(dict(arm=arm, task=t, mode=mode)).guide_bytes for t in tasks))
            self.assertIn(f"| {name} | " + " | ".join(f"{n:,}" for n in sizes) + " |", text)
        for mode in ("fixed", "demand"):
            n = len(book.entry_text(dict(arm="C", mode=mode), m.SKILLS).encode())
            self.assertIn(f"{n:,} 字节", text)
