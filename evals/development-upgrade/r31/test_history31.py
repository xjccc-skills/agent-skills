"""Cross-check the archived R30 exports without private receipts or model calls."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from unittest import TestCase

HISTORY = Path(__file__).resolve().parent / "history"
LOADS = {"demand-A": "仅题面 A", "fixed-C": "固定 C", "demand-C": "按需 C"}
REMOVALS = {f"demand-{arm}": f"按需 {arm}" for arm in "CDRT"}


def read_rows(name):
    with (HISTORY / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def group_key(row):
    return f"{row['mode']}-{row['arm']}"


def total(rows, field):
    return sum(int(row[field]) for row in rows)


class History(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = (HISTORY / "README.md").read_text(encoding="utf-8")
        cls.diagnostics = json.loads((HISTORY / "diagnostics.json").read_text(encoding="utf-8"))
        cls.rows = read_rows("trials.csv")
        cls.later = [r for r in cls.rows if r["batch"] == "later"]

    def test_archive_digests(self):
        self.assertIn(self.diagnostics["commit"], self.report)
        for name in ("sessions.csv", "trials.csv", "diagnostics.json", "cloud.csv"):
            data = (HISTORY / name).read_text(encoding="utf-8").encode()
            self.assertIn(f"| {name} | `{sha256(data).hexdigest()}` |", self.report)

    def test_sessions_and_earlier_errors(self):
        sessions = read_rows("sessions.csv")
        counts = Counter((r["batch"], r["model"], r["profile"]) for r in self.rows)
        for batch, received in (("earlier", 8), ("later", 32)):
            plans = [s for s in sessions if s["batch"] == batch]
            self.assertEqual(len({(s["model"], s["profile"]) for s in plans}), 16)
            self.assertEqual((total(plans, "planned"), total(plans, "receipts"), total(plans, "unknown")),
                             (1752, received, 0))
            for plan in plans:
                self.assertEqual(counts[batch, plan["model"], plan["profile"]], int(plan["receipts"]))
        self.assertEqual(len(self.rows), 40)
        earlier = [r for r in self.rows if r["batch"] == "earlier"]
        self.assertEqual(len({r["model"] for r in earlier}), 8)
        self.assertTrue(all(r["stage"] == "check" and r["failure_origin"] == "host" and not r["tokens"]
                            for r in earlier))
        self.assertEqual(Counter(r["model"] for r in self.later), {"gpt-6.3-astra": 32})

    def test_diagnostic_counts_and_usage_match_receipts(self):
        for profile, label in (("pilot", "快速"), ("impact", "贡献")):
            diag = self.diagnostics["profiles"][profile]
            self.assertEqual(diag["sealed"], profile == "pilot")
            for stage, phase in (("check", "预检"), (profile, "正式")):
                rows = [r for r in self.later if (r["profile"], r["stage"]) == (profile, stage)]
                record = diag["check" if stage == "check" else "formal"]
                counts = record["counts"]
                answers = [r for r in rows if r["failure_origin"] != "host"]
                passed = total(answers, "complete")
                errors = len(rows) - len(answers)
                self.assertEqual((len(rows), passed, len(answers) - passed, errors),
                                 (counts["received"], counts["passed"], counts.get("not_passed", 0),
                                  counts.get("host_error", 0)))
                self.assertEqual(Counter(r["reconnects"] for r in answers), record["reconnects_for_answers"])
                self.assertEqual([int(r["ordinal"]) for r in rows if r["complete"] == "0"],
                                 [e["position"] for e in record["exceptions"]])
                planned = len(rows) + counts.get("not_sent", 0)
                self.assertIn(f"| {label}{phase} | {planned} | {len(rows)} | {errors} | {len(answers)} | "
                              f"{total(answers, 'first_compliant')} | {passed} | {total(answers, 'tokens'):,} |",
                              self.report)
        answers = [r for r in self.later if r["failure_origin"] != "host"]
        self.assertEqual((len(answers), total(answers, "complete"), total(answers, "tokens")), (22, 20, 293814))
        for row in answers:
            self.assertEqual(int(row["tokens"]), int(row["first_input_tokens"]) + int(row["first_output_tokens"]))
            self.assertEqual(row["reconnects"], "4")

    def test_host_events_and_model_failures(self):
        exceptions = {}
        for profile, doc in self.diagnostics["profiles"].items():
            for stage in ("check", "formal"):
                for item in doc[stage]["exceptions"]:
                    exceptions[profile, stage, item["position"]] = item
        errors = [r for r in self.later if r["failure_origin"] == "host"]
        self.assertEqual(len(errors), 10)
        for r in errors:
            phase = "check" if r["stage"] == "check" else "formal"
            item = exceptions[r["profile"], phase, int(r["ordinal"])]
            self.assertEqual((r["tokens"], r["reconnects"], item["reconnects"], item["tool_activity"]),
                             ("", "0", 0, False))
            self.assertEqual((item["error"], item["terminal"]), ("turn_event", "completed"))
            self.assertEqual(item["events"], {"error": 4, "item.completed": 2, "thread.started": 1,
                                              "turn.completed": 1, "turn.started": 1})
        for host_error, seconds in ((True, 21.17), (False, 121.74)):
            elapsed = [int(r["elapsed_ns"]) for r in self.later if (r["failure_origin"] == "host") == host_error]
            self.assertEqual(round(median(elapsed) / 1e9, 2), seconds)
        failures = [r for r in self.later if r["failure_origin"] == "model"]
        self.assertEqual([(r["task"], group_key(r), r["status"], r["false_ready"]) for r in failures],
                         [("plus-money2", "demand-A", "invalid", "1"), ("new-review2", "demand-R", "ok", "1")])
        self.assertEqual(exceptions["pilot", "formal", 2]["issue"], "ast_limit")
        self.assertEqual(exceptions["impact", "formal", 3]["failed_checks"], ["hidden.evidence.current"])
        self.assertEqual((failures[1]["review_misses"], failures[1]["false_positives"]), ("0", "0"))

    def test_complete_mac_controls(self):
        pilot = defaultdict(dict)
        impact = defaultdict(dict)
        for r in self.later:
            if r["stage"] != "check" and r["failure_origin"] != "host":
                groups = pilot if r["stage"] == "pilot" else impact
                groups[r["task"]][group_key(r)] = r
        complete = {task: rows for task, rows in pilot.items() if rows.keys() == LOADS.keys()}
        self.assertEqual(set(complete), {"next-simple1", "hard-async1", "eng5"})
        for key, label in LOADS.items():
            rows = [group[key] for group in complete.values()]
            self.assertEqual(total(rows, "first_cached_input_tokens"), 22272)
            self.assertIn(f"| {label} | {total(rows, 'complete')}/3 | {total(rows, 'first_guide_bytes'):,} | "
                          f"{total(rows, 'first_input_tokens'):,} | {total(rows, 'first_output_tokens'):,} | "
                          f"{total(rows, 'tokens'):,} |", self.report)
        expected = {f"{mode}-{arm}" for mode in ("fixed", "demand") for arm in "CDRT"}
        self.assertFalse(any(group.keys() == expected for group in impact.values()))
        self.assertEqual(set(impact), {"new-review2"})
        self.assertEqual(impact["new-review2"].keys(), REMOVALS.keys())

    def test_cloud_packets_remain_separate(self):
        rows = read_rows("cloud.csv")
        self.assertEqual(len(rows), 369)
        self.assertEqual(len({r["model"] for r in rows}), 9)
        self.assertEqual(len({r["task"] for r in rows}), 7)
        for stage, label, groups, size in (("pilot", "快速", LOADS, 63), ("impact", "贡献", REMOVALS, 45)):
            pairs = Counter((r["model"], r["task"]) for r in rows if r["stage"] == stage)
            self.assertEqual(len(pairs), size)
            for key, name in groups.items():
                group = [r for r in rows if r["stage"] == stage and group_key(r) == key]
                self.assertEqual({(r["model"], r["task"]) for r in group}, pairs.keys())
                self.assertIn(f"| {label} | {name} | {total(group, 'complete')}/{len(group)} | "
                              f"{total(group, 'compliant')} | {total(group, 'false_ready')} | "
                              f"{total(group, 'guide_bytes'):,} |", self.report)
                if stage == "pilot" and key.endswith("-C"):
                    active = [r for r in group if r["task"] != "next-simple1"]
                    self.assertEqual((len(active), total(active, "complete")), (54, 41))
        over = [int(r["ast_nodes"]) for r in rows if r["issue"] == "ast_limit"]
        self.assertEqual((len(over), over.count(126)), (35, 32))
        self.assertTrue(all(n > 120 for n in over))
