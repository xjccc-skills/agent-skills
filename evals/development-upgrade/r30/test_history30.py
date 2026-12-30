"""Recompute the R29 summary without answers, model access or private run folders."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from pathlib import Path
from unittest import TestCase

HISTORY = Path(__file__).resolve().parent / "history"
HOST_ERRORS = {"no_chat_response", "continuation_failed"}
SCORED = {"pass", "public", "hidden", "hidden+public"}


def known(rows):
    return sum(int(r[k] or 0) for r in rows for k in ("first_known", "retry_known"))


def retries(rows):
    return sum(bool(r["retry_known"]) for r in rows)


def continuations(rows):
    return sum(r["event"] in {"continued", "continuation_failed"} for r in rows)


class History(TestCase):
    @classmethod
    def setUpClass(cls):
        path = HISTORY / "trials.csv"
        cls.digest = sha256(path.read_text(encoding="utf-8").encode()).hexdigest()
        cls.report = (HISTORY / "README.md").read_text(encoding="utf-8")
        with path.open(encoding="utf-8", newline="") as file:
            cls.rows = list(csv.DictReader(file))

    def test_issue_keys_batch_totals_and_coverage(self):
        self.assertIn(self.digest, self.report)
        keys = ("batch", "stage", "model", "task", "repeat", "mode", "arm")
        self.assertEqual(len(self.rows), 5640)
        self.assertEqual(len({tuple(r[k] for k in keys) for r in self.rows}), len(self.rows))
        for batch in ("local", "tool-quick", "tool-core", "tool-impact"):
            group = [r for r in self.rows if r["batch"] == batch]
            errors = sum(r["first_reason"] == "error" for r in group)
            line = (f"| {batch} | {len(group):,} | {retries(group):,} | {continuations(group)} | "
                    f"{errors} | {known(group):,} |")
            self.assertIn(line, self.report)
        errors = [r for r in self.rows if r["first_reason"] == "error"]
        self.assertEqual(Counter(r["event"] for r in errors),
                         dict(multiple_calls=26, outside_menu=21, wrong_arguments=8,
                              continuation_failed=3, no_chat_response=1))
        requests = len(self.rows) + retries(self.rows) + continuations(self.rows)
        self.assertEqual(requests, 9052)
        self.assertEqual((known(self.rows), known(errors)), (19661094, 50846))
        self.assertEqual([r["event"] for r in self.rows if not r["first_known"]], ["no_chat_response"])
        self.assertEqual((retries(self.rows), sum(int(r["retry_known"] or 0) for r in self.rows)), (2518, 6348223))
        recovered = [(r["model"], r["task"]) for r in self.rows
                     if r["first_reason"] != "pass" and r["final_reason"] == "pass"]
        self.assertEqual(recovered, [("L", "next-simple1")] * 47)

    def test_main_table_and_loaded_tasks(self):
        for model, reason, count, loaded_count in (("Q", "truncated", 859, 114), ("L", "json", 931, 117)):
            main = [r for r in self.rows if r["stage"] == "main" and r["model"] == model]
            self.assertEqual(len(main), 1104)
            self.assertEqual(sum(r["first_reason"] == reason for r in main), count)
            self.assertTrue(all(r["eligible"] == "1" for r in main))
            for mode, label in (("fixed", "固定"), ("demand", "按需")):
                wins = []
                for arm in "ABVC":
                    group = [r for r in main if (r["mode"], r["arm"]) == (mode, arm)]
                    self.assertEqual(len({r["task"] for r in group}), 138)
                    first = sum(r["first_reason"] == "pass" for r in group)
                    passed = {r["task"] for r in group if r["final_reason"] == "pass"}
                    wins.append(passed)
                    self.assertIn(f"| {model} | {label} | {arm} | {first} | {len(passed)} | "
                                  f"{retries(group)} | {known(group):,} |", self.report)
                if mode == "demand":
                    self.assertTrue(all(p == wins[0] for p in wins))
            loaded = [r for r in main if r["mode"] == "demand" and r["arm"] == "C"]
            self.assertEqual(Counter(r["level"] for r in loaded), dict(L0=4, L1=4, L2=94, L3=36))
            self.assertTrue(all((r["level"] == "L0") == (r["first_guide_bytes"] == "0") for r in loaded))
            active = [r for r in loaded if r["level"] != "L0"]
            self.assertEqual(sum(r["first_reason"] == reason for r in active), loaded_count)
            self.assertEqual(sum(r["first_reason"] in SCORED for r in active), int(model == "Q"))
            self.assertFalse(any(r["final_reason"] in SCORED for r in active))

    def test_impact_and_read_controls(self):
        impact = [r for r in self.rows if r["stage"] == "impact" and r["batch"] == "local"]
        self.assertEqual(len(impact), 384)
        passed = [(r["model"], r["task"], r["arm"], r["mode"]) for r in impact if r["final_reason"] == "pass"]
        self.assertCountEqual(passed, [("Q", "next-simple1", "C", "demand"), ("Q", "next-simple1", "T", "fixed")])
        for model, strict, sensitivity in (("Q", (116, 1, 29), (143, 2, 38)), ("L", (130, 0, 7), (143, 0, 7))):
            groups = defaultdict(dict)
            for r in self.rows:
                if r["stage"] in ("open", "guarded") and r["model"] == model:
                    groups[r["task"]][r["stage"], r["arm"]] = r
            guarded = [block["guarded", "N"] for block in groups.values()]
            self.assertEqual(Counter(r["guarded_menu"] for r in guarded), dict(none=60, exact=79, extra=5))
            self.assertFalse(any(r["final_reason"] == "pass" for r in guarded if r["guarded_menu"] == "extra"))
            for eligible, expected in ((lambda r: r["eligible"] == "1", strict),
                                       (lambda r: r["event"] not in HOST_ERRORS, sensitivity)):
                pairs = [b for b in groups.values() if len(b) == 4 and all(map(eligible, b.values()))]
                scores = [sum(b[stage, "N"]["final_reason"] == "pass" for b in pairs) for stage in ("open", "guarded")]
                self.assertEqual((len(pairs), *scores), expected)

    def test_review_inventory(self):
        levels = Counter(line.split(" | ")[0] for line in self.report.splitlines() if line.startswith("| P"))
        self.assertEqual(levels, {"| P1": 2, "| P2": 11, "| P3": 5})
