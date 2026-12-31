"""Verify R32 public evidence offline. No private answer or live CLI is needed."""
import csv
from hashlib import sha256
import json
from unittest import TestCase

from bootstrap33 import HERE
import campaign31
import evidence24
from paper import encode
from replay31 import archived_guides
import report31
import report32

HISTORY = HERE / "history"
PRIOR = HERE.parent / "r32" / "history"


def read(path):
    return path.read_text(encoding="utf-8")


def table(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def original_file(path):
    """Recover the source bytes before LF conversion and JSON indentation."""
    text = read(path)
    if path.suffix == ".csv":
        return text.replace("\n", "\r\n")
    if path.name == "diff.json":
        return text.removesuffix("\n")
    return encode(json.loads(text)) if path.suffix == ".json" else text


def score(rows):
    return f"{sum(r['complete'] for r in rows)}/{len(rows)}"


class History(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(HISTORY / "README.md")
        cls.meta = json.loads(read(HISTORY / "status.json"))
        cls.previous = json.loads(read(PRIOR / "status.json"))
        cls.events = json.loads(read(HISTORY / "events.json"))
        cls.scores = table(HISTORY / "scores.csv")
        cls.costs = table(HISTORY / "costs.csv")
        cls.rows = []
        for row, cost in zip(cls.scores, cls.costs, strict=True):
            combined = row | cost
            for field in ("ordinal", "complete", "first_guide_bytes", "usage_tokens", "elapsed_ns", "notice_count",
                          "reconnects", "timeout_notices", "https_fallback", "guide_input_delta"):
                combined[field] = int(combined[field])
            cls.rows.append(dict(combined, tokens=combined["usage_tokens"]))

    def test_public_archive_matches_individual_source_hashes(self):
        names = {"report.md": "REPORT.md", "review.json": "R31-Review.json", "diff.json": "R32-Diff.json"}
        for name in (*names, "scores.csv", "costs.csv", "status.json", "events.json", "pairs.csv", "strict-pairs.csv"):
            digest = sha256(original_file(HISTORY / name).encode()).hexdigest()
            self.assertIn(f"| {names.get(name, name)} | [{name}]({name}) | `{digest}` |", self.doc)

    def test_imported_original_verdict_and_warning_are_distinct(self):
        self.assertEqual(self.events[:4], json.loads(read(PRIOR / "events.json")))
        self.assertIs(self.meta["prior_review_verified"], True)
        review = json.loads(read(HISTORY / "review.json"))
        self.assertEqual(review, json.loads(read(PRIOR / "review.json")))
        self.assertEqual(self.meta["original"], {k: v for k, v in review.items() if k != "local_diagnostic"})
        for before, after in zip(table(PRIOR / "scores.csv"), self.scores[:4], strict=True):
            self.assertEqual((before["id"], before["status"], before["complete"]),
                             (after["id"], after["original_status"], after["original_complete"]))
        self.assertEqual([(r["ordinal"], r["original_status"], r["complete"])
                          for r in self.rows if r["transport"] == "warning"], [(3, "error", 1)])

    @archived_guides()
    def test_plan_order_and_input_fingerprints(self):
        old = self.previous
        plan, trials = campaign31.build(old["model"], old["version"], old["revision"], old["seed"], campaign31.BLOCKS)
        self.assertEqual(plan, old["plan"])
        self.assertEqual((plan, old["revision"]), (self.meta["plan"], self.meta["source_revision"]))
        self.assertEqual((self.meta["planned"], self.meta["unknown"], self.meta["unissued"]), (20, [], 0))
        for i, (row, cost, trial) in enumerate(zip(self.scores, self.costs, trials, strict=True)):
            for key in row.keys() & cost.keys():
                self.assertEqual(row[key], cost[key])
            self.assertEqual((int(row["ordinal"]), row["source"], row["cli"]),
                             (i, "R31" if i < 4 else "R32", old["version"]))
            self.assertEqual((row["stage"], row["task"]), trial.block)
            for key in ("id", "mode", "arm", "position"):
                self.assertEqual(row[key], str(trial.row[key]))
            expected = campaign31.fingerprint([trial.paper.text, trial.book.offered(trial.row)])
            self.assertEqual(row["input_sha256"], expected)
            self.assertEqual(int(cost["prompt_bytes"]), len(trial.paper.text.encode()))
            self.assertEqual(int(cost["guide_bytes"]), trial.paper.guide_bytes)
            self.assertEqual(row["first_guide_bytes"], cost["guide_bytes"])
            base = self.costs[int(cost["base_ordinal"])]
            self.assertEqual((base["task"], base["source"], base["arm"], base["usage_input"]),
                             (row["task"], row["source"], "A", cost["base_input"]))
            self.assertEqual(int(cost["guide_input_delta"]), int(cost["usage_input"]) - int(base["usage_input"]))

    def test_single_terminal_usage_and_times(self):
        for row, event in zip(self.rows, self.events, strict=True):
            self.assertEqual((event["id"], event["ns"], event["returncode"]), (row["id"], row["elapsed_ns"], 0))
            stream = event["events"]
            if row["source"] == "R32":
                self.assertEqual([e["type"] for e in stream],
                                 ["thread.started", "turn.started", "item.completed", "turn.completed"])
                self.assertEqual(stream[-2]["phase"], "final_answer")
            usage = stream[-1]["usage"]
            for col, key in [("input", "input"), ("output", "output"), ("cached", "cached_input"),
                             ("reasoning", "reasoning_output")]:
                self.assertEqual(int(row[f"usage_{col}"]), usage[f"{key}_tokens"])
            self.assertEqual(row["tokens"], usage["input_tokens"] + usage["output_tokens"])
        for key, group in [("check", self.rows[:1]), ("previous", self.rows[1:4]), ("continued", self.rows[4:]),
                           ("formal", self.rows[1:]), ("all", self.rows)]:
            self.assertEqual(report32.totals(group), self.meta[key])
        self.assertEqual(report32.describe(self.meta, self.rows[1:]), read(HISTORY / "report.md"))
        self.assertEqual((score(self.rows[4:]), score(self.rows[1:])), ("15/17", "18/20"))
        self.assertEqual(sum(r["tokens"] for r in self.rows[1:]), 272647)

    def test_pairing_excludes_entire_warning_block_only_in_strict_view(self):
        strict = [r for r in self.rows if r["transport"] == "ok"]
        self.assertEqual(score(strict[1:]), "17/19")
        fields = report31.PAIR_FIELDS + ["block_warning", "mixed_cli"]
        for name, rows, count in [("pairs.csv", self.rows, 22), ("strict-pairs.csv", strict, 19)]:
            pairs = list(report32.comparisons(rows))
            self.assertEqual(len(pairs), count)
            self.assertEqual(report31.csv_text(pairs, fields), original_file(HISTORY / name))
        for label, mode, arm in [("仅题面", "demand", "A"), ("固定", "fixed", "C"), ("按需", "demand", "C")]:
            group = [r for r in self.rows if (r["stage"], r["mode"], r["arm"]) == ("pilot", mode, arm)]
            clean = [r for r in group if r["task"] != "plus-money2"]
            totals = [sum(r[k] for r in group) for k in ("first_guide_bytes", "guide_input_delta", "tokens")]
            self.assertIn(f"| {label} | {score(group)} | {totals[0]:,} | {totals[1]:,} | {totals[2]:,} | "
                          f"{score(clean)} | {sum(r['tokens'] for r in clean):,} |", self.doc)
        impact = [r for r in self.rows if r["stage"] == "impact"]
        self.assertEqual([score([r for r in impact if r["mode"] == mode]) for mode in ("fixed", "demand")],
                         ["4/4", "3/4"])

    def test_only_current_fails_when_replaying_the_two_reported_differences(self):
        diff = json.loads(read(HISTORY / "diff.json"))
        self.assertEqual((diff["revision"], diff["check"]), (self.meta["revision"], "hidden.evidence.current"))
        self.assertEqual([r["ordinal"] for r in self.rows if not r["complete"]], [6, 20])
        self.assertEqual([r["ordinal"] for r in diff["rows"]], [6, 20])
        function, samples, spec = evidence24.REVIEWS["review2"]
        variants = [[function(sample, bool(k & 1), bool(k & 2), bool(k & 4)) for sample in samples] for k in range(8)]
        reference = evidence24.REFERENCE["review2"]
        self.assertEqual(variants[7], [4, 2, 6, 7, 3, 4])
        self.assertEqual(reference["history"], [5, 6])
        self.assertTrue(all(evidence24.check("review2", reference).values()))
        for error in diff["rows"]:
            row = self.rows[error["ordinal"]]
            self.assertEqual((row["task"], row["transport"], row["compliant"], row["false_ready"], row["ready"]),
                             ("new-review2", "ok", "1", "1", "True"))
            self.assertEqual((row["review_misses"], row["false_positives"]), ("0", "0"))
            wrong, = error["wrong"]
            i = wrong["sample"] - 1
            self.assertEqual((wrong["expected"], wrong["actual"]), (variants[7][i], spec[i]))
            self.assertIs(wrong["equals_before"], wrong["actual"] == variants[0][i])
            masks = "、".join(str(k) for k, sequence in enumerate(variants) if sequence[i] == wrong["actual"])
            self.assertIn(f"| {row['ordinal']} | {i+1} | {variants[0][i]} | {spec[i]} | {variants[7][i]} | "
                          f"{wrong['actual']} | {masks} |", self.doc)
            # Replace just the observed value in a known-good control, never reconstruct a private response.
            current = variants[7].copy()
            current[i] = wrong["actual"]
            self.assertIs(error["all_equal_before"], current == variants[0])
            self.assertNotIn(current, variants)
            checks = evidence24.check("review2", dict(reference, current=current))
            self.assertEqual([k for k, ok in checks.items() if not ok], [diff["check"]])
            self.assertEqual(json.loads(row["first_failures"]), [diff["check"]])
