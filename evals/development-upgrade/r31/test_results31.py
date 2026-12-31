"""Recreate the scored Work Mode inputs. The public tables contain no raw answers or CLI metrics."""
import csv
import sys
from unittest import TestCase

import campaign31 as c

# The R32 continuation owns the frozen R31 inputs.
sys.path.insert(0, str(c.HERE.parent / "r32"))
from replay31 import archived_guides

RESULTS = c.HERE / "results"


def read(name):
    with (RESULTS / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


class Observations(TestCase):
    @archived_guides()
    def test_frozen_questions_and_first_answer_totals(self):
        rows = read("scores.csv")
        _, trials = c.build(rows[0]["model"], "codex-cli 0.172.0-alpha.2", "0" * 40,
                            "6e076101d3cda3ff", c.BLOCKS)
        self.assertEqual(len(rows), 21)
        for index, (row, t) in enumerate(zip(rows, trials, strict=True)):
            self.assertEqual((row["stage"], row["task"]), t.block)
            for field in ("position", "mode", "arm", "model"):
                self.assertEqual(row[field], str(t.row[field]))
            self.assertEqual(row["ordinal"], str(index))
            self.assertEqual(row["question_sha256"], c.digest(t.paper.text.encode()))
            self.assertRegex(row["answer_sha256"], r"^[a-f0-9]{64}$")
            self.assertEqual(int(row["first_guide_bytes"]), t.paper.guide_bytes)
            self.assertEqual((row["complete"], row["compliant"], row["false_ready"]), ("1", "1", "0"))
        self.assertEqual([r["max_nodes"] for r in rows if r["max_nodes"]], ["100", "105", "105"])
        self.assertEqual(len({r["answer_sha256"] for r in rows if r["stage"] == "impact"}), 1)

    def test_within_block_differences_and_no_fabricated_usage(self):
        rows = {(r["stage"], r["task"], r["mode"] + "-" + r["arm"]): r for r in read("scores.csv")}
        pairs = read("pairs.csv")
        self.assertEqual(len(pairs), 22)
        self.assertEqual(sum(bool(p["removed"]) for p in pairs), 6)
        for pair in pairs:
            a, b = (rows[pair["stage"], pair["task"], pair[k]] for k in ("left", "right"))
            self.assertEqual(int(pair["delta"]), int(b["complete"]) - int(a["complete"]))
            self.assertEqual(pair["tokens_delta"], "")
            self.assertEqual(int(pair["guide_bytes_delta"]),
                             int(b["first_guide_bytes"]) - int(a["first_guide_bytes"]))
