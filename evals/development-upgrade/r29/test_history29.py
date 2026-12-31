"""Recompute published R28 scores using only the issued pairs from both hosts."""
import csv
from hashlib import sha256
from pathlib import Path
from unittest import TestCase

HISTORY = Path(__file__).resolve().parent / "history"
SUPPLEMENT = {"plus-money2", "new-review2", "plus-review3"}
TASKS = SUPPLEMENT | {"next-simple1", "hard-async1", "eng5"}
CELLS = {("fixed", "A"), ("fixed", "B"), ("demand", "B"), ("fixed", "C"), ("demand", "C")}


def result_line(rows, phase, label):
    def total(key):
        return sum(int(r[phase + "_" + key]) for r in rows)

    count = len(rows)
    version = "原版" if phase == "before" else "修订"
    passed = total("complete")
    status = [r[phase + "_status"] for r in rows]
    first, retry = total("first_tokens"), total("retry_tokens")
    cost = f"{(first + retry) / passed:,.1f}" if passed else "—"
    return (f"| {version} | {label} | {total('first')}/{count} | {passed}/{count} | {total('retry')} | "
            f"{status.count('invalid')} / {status.count('truncated')} | "
            f"{first:,} | {retry:,} | {first + retry:,} | {cost} |")


class IssuedPairs(TestCase):
    @classmethod
    def setUpClass(cls):
        with (HISTORY / "pairs.csv").open(encoding="utf-8", newline="") as stream:
            cls.pairs = list(csv.DictReader(stream))
        cls.report = (HISTORY / "README.md").read_text(encoding="utf-8")

    def test_source_and_whole_task_replacement(self):
        original = (HISTORY / "pairs.csv").read_text(encoding="utf-8").replace("\n", "\r\n")
        self.assertIn(sha256(original.encode()).hexdigest(), self.report)
        expected = {(h, t, m, a) for h in ("Codex", "Ollama") for t in TASKS for m, a in CELLS}
        self.assertEqual(len(self.pairs), len(expected))
        for row in self.pairs:
            host, task, mode, arm = (row[k] for k in ("host", "task", "mode", "arm"))
            expected.remove((host, task, mode, arm))
            before, after = "base", "final"
            if host == "Codex":
                before = "supplement" if task in SUPPLEMENT else "codex-base"
                after = "codex-final"
            self.assertEqual((row["before_batch"], row["after_batch"]), (before, after))
            same = arm != "C" or (task, mode) == ("next-simple1", "demand")
            self.assertEqual(row["identical_input"], str(same))
            for phase in ("before", "after"):
                self.assertEqual(int(row[phase + "_retry"]), int(row[phase + "_retry_tokens"]) > 0)

    def test_all_result_tables(self):
        for host in ("Codex", "Ollama"):
            rows = [r for r in self.pairs if r["host"] == host]
            section = self.report.split("### " + host, 1)[1].split("\n##", 1)[0]
            actual = [s for s in section.splitlines() if s.startswith(("| 原版 |", "| 修订 |"))]
            expected = []
            for phase in ("before", "after"):
                for mode, arm in CELLS:
                    group = [r for r in rows if (r["mode"], r["arm"]) == (mode, arm)]
                    label = ("固定 " if mode == "fixed" else "按需 ") + arm
                    expected.append(result_line(group, phase, label))
                expected.append(result_line(rows, phase, "全部"))
            self.assertCountEqual(actual, expected)

    def test_cost_and_first_pass_changes(self):
        changes = [(r["host"], r["task"], r["arm"], r["mode"], r["before_first_issue"])
                   for r in self.pairs if r["before_first"] != r["after_first"]]
        self.assertCountEqual(changes, [("Codex", "plus-money2", a, "demand", "ast_limit") for a in "BC"])
        self.assertTrue(all(r["before_complete"] == r["after_complete"] for r in self.pairs))
        codex = [r for r in self.pairs if r["host"] == "Codex"]
        phases = [(r, p + "_") for r in codex for p in ("before", "after")]
        calls = sum(1 + int(r[p + "retry"]) for r, p in phases)
        tokens = sum(int(r[p + "first_tokens"]) + int(r[p + "retry_tokens"]) for r, p in phases)
        self.assertEqual((calls + 5 + 2, tokens + 108878), (73, 1139743))
