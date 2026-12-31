"""Reconcile the R31 Mac exports without private receipts, CLI calls or regrading."""
from collections import Counter
import csv
from hashlib import sha256
import json
from statistics import median
from unittest import TestCase

from bootstrap32 import HERE
import campaign31 as campaign
import journal31
import report31
from replay31 import archived_guides
import transport31

HISTORY = HERE / "history"


def read_csv(path, numeric=()):
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        for field in numeric:
            row[field] = int(row[field]) if row[field] else None
    return rows


def read_json(name):
    return json.loads((HISTORY / name).read_text(encoding="utf-8"))


def timing(rows):
    return f"{len(rows)} | {median(r['elapsed_ns'] for r in rows) / 1e9:.2f}"


class History(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = (HISTORY / "README.md").read_text(encoding="utf-8")
        cls.meta = read_json("status.json")
        cls.traces = read_json("events.json")
        cls.review = read_json("review.json")
        numeric = ("complete", "reconnects", "elapsed_ns", "first_guide_bytes", "tokens")
        cls.rows = read_csv(HISTORY / "scores.csv", numeric)
        cls.formal = cls.rows[1:]

    def test_archive_integrity(self):
        for name in ("REPORT.md", "scores.csv", "pairs.csv", "status.json", "events.json", "review.json"):
            data = (HISTORY / name).read_text(encoding="utf-8").encode()
            self.assertIn(f"| {name} | `{sha256(data).hexdigest()}` |", self.doc)
        self.assertFalse({"root", "parent"} & self.meta.keys())
        for key in ("model", "version", "revision"):
            self.assertIn(self.meta[key], self.doc)

    @archived_guides()
    def test_original_dispatch_prefix_and_remaining_blocks(self):
        meta = self.meta
        plan, trials = campaign.build(meta["model"], meta["version"], meta["revision"], meta["seed"], campaign.BLOCKS)
        self.assertEqual(plan, meta["plan"])
        self.assertEqual((len(trials), meta["planned"], meta["unknown"], meta["unissued"]), (21, 20, None, 17))
        self.assertEqual(Counter(t.block[0] for t in trials[len(self.rows):]), {"pilot": 9, "impact": 8})
        self.assertEqual([r["stage"] for r in self.rows], ["check", "pilot", "pilot", "pilot"])
        self.assertEqual([journal31.stop(r) for r in self.rows], [False, False, False, True])
        for row, trace, trial in zip(self.rows, self.traces, trials[:len(self.rows)], strict=True):
            self.assertEqual((row["stage"], row["task"]), trial.block)
            for field in ("id", "mode", "arm", "position"):
                self.assertEqual(row[field], str(trial.row[field]))
            expected = campaign.fingerprint([trial.paper.text, trial.book.offered(trial.row)])
            self.assertEqual(row["input_sha256"], expected)
            self.assertEqual(trace.keys(), {"id", "events", "reason", "ns", "returncode"})
            self.assertEqual((trace["id"], trace["reason"], trace["ns"], trace["returncode"]),
                             (row["id"], row["reason"], row["elapsed_ns"], 0))
        self.assertEqual(journal31.remaining(campaign.BLOCKS, self.rows), list(campaign.BLOCKS))
        self.assertEqual(meta["incomplete"], [list(block) for block in campaign.BLOCKS])
        pairs = read_csv(HISTORY / "pairs.csv")
        self.assertEqual(list(report31.pairs(self.rows)), pairs)
        self.assertEqual(pairs, [])

    def test_original_report_excludes_the_host_error_and_preflight(self):
        self.assertEqual([r["complete"] for r in self.rows], [1, 1, 1, 0])
        original = (HISTORY / "REPORT.md").read_text(encoding="utf-8")
        self.assertIn("\n".join(report31.describe(1, self.meta, self.rows)), original)
        self.assertIn("可评分首答通过 2/2", original)
        self.assertIn("119.5 秒，重连 10 次。已计量 2 份，合计 Token 26840", original)

    def test_event_order_and_transport_decisions_without_answers(self):
        for row, trace in zip(self.rows, self.traces, strict=True):
            events = trace["events"]
            self.assertEqual([e["type"] for e in events], [
                "thread.started", "turn.started", *["error"] * 4, "item.completed", "item.completed", "turn.completed"])
            notices = events[2:6]
            self.assertEqual([(e["number"], e["limit"]) for e in notices], [(n, 5) for n in range(2, 6)])
            error = row["status"] == "error"
            self.assertEqual([e["notice"] for e in notices],
                             ["timeout"] * 2 + (["unknown_retry"] if error else ["timeout"]) * 2)
            self.assertEqual(events[6]["warning"], "unknown_fallback" if error else "https_timeout")
            self.assertEqual(events[7], dict(type="item.completed", role="agent_message", phase="final_answer",
                                            ref=2, has_text=True))
            # The transport gate checks nonempty text only. Never pass this marker to the grader.
            saved = dict(events=events, returncode=trace["returncode"], answer="placeholder")
            result = transport31.replay(saved, self.meta["version"])
            self.assertEqual((result["status"], result["reason"]), (row["status"], row["reason"]))
            self.assertEqual(result["diag"]["reconnects"], row["reconnects"])
            usage = events[-1]["usage"]
            self.assertEqual(result["usage"], {} if error else usage)
            self.assertEqual(row["tokens"], None if error else usage["input_tokens"] + usage["output_tokens"])
            for field, count in usage.items():
                self.assertEqual(row[field], "" if error else str(count))

    def test_terminal_usage_and_numbered_notices_are_separate(self):
        names = {"demand-C": "按需 C", "demand-A": "仅题面 A", "fixed-C": "固定 C"}
        labels = ["预检 A"] + [names[f"{r['mode']}-{r['arm']}"] for r in self.formal]
        groups = [(label, self.rows[i]["reason"] or "通过", [i]) for i, label in enumerate(labels)]
        groups.extend([("正式合计", "2/2", range(1, 4)), ("含预检合计", "—", range(4))])
        for label, result, indices in groups:
            rows = [self.rows[i] for i in indices]
            events = [self.traces[i]["events"] for i in indices]
            usage = [stream[-1]["usage"] for stream in events]
            inputs = sum(u["input_tokens"] for u in usage)
            outputs = sum(u["output_tokens"] for u in usage)
            if label == "正式合计":
                self.assertEqual((inputs, outputs), (40320, 511))
            elapsed = sum(r["elapsed_ns"] for r in rows) / 1e9
            recognized = sum(r["reconnects"] for r in rows)
            numbered = sum("number" in e for stream in events for e in stream)
            measured = [r["tokens"] for r in rows if r["tokens"] is not None]
            official = f"{sum(measured):,}" if measured else "未知"
            self.assertIn(f"| {label} | {result} | {elapsed:.2f} | {recognized} | {numbered} | "
                          f"{official} | {inputs + outputs:,} |", self.doc)

    def test_text_only_diagnostic_does_not_add_a_pair(self):
        review = self.review
        self.assertEqual(review["revision"], self.meta["revision"])
        self.assertIs(review["official_unchanged"], True)
        scored = [r for r in self.formal if not journal31.stop(r)]
        self.assertEqual((review["official_scored"], review["official_passed"], review["paired_blocks"]),
                         (len(scored), sum(r["complete"] for r in scored), 0))
        diagnostics = review["local_diagnostic"]
        self.assertEqual([d["peak_nodes"] for d in diagnostics], [105, 100, 105])
        for row, diag in zip(self.formal, diagnostics, strict=True):
            self.assertEqual((review["task"], diag["mode"], diag["arm"], diag["official"], diag["transport_reason"]),
                             (row["task"], row["mode"], row["arm"], row["status"], row["reason"]))
            self.assertIs(diag["text_only"], row["status"] == "error")
            self.assertTrue(diag["compliant"] and diag["text_pass"] and diag["unlimited_pass"] == 1)
            self.assertEqual((diag["issue"], diag["failed_checks"]), ("", []))

    def test_medians_use_the_same_population_definitions(self):
        prior = read_csv(HERE.parent / "r31" / "history" / "trials.csv", ("elapsed_ns",))
        baseline = [r for r in prior if r["batch"] == "later" and r["model"] == self.meta["model"]]
        for label, include in [
            ("全部含预检", lambda r: True),
            ("可评分含预检", lambda r: r["status"] != "error"),
            ("宿主错误含预检", lambda r: r["status"] == "error"),
            ("全部正式", lambda r: r["stage"] != "check"),
            ("可评分正式", lambda r: r["stage"] != "check" and r["status"] != "error"),
        ]:
            before, after = (timing([r for r in rows if include(r)]) for rows in (baseline, self.rows))
            self.assertIn(f"| {label} | {before} | {after} |", self.doc)
