"""Replay R36 from bounded differences and redacted terminal observations."""
from ast import literal_eval
from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from bootstrap37 import HERE
import campaign33
import campaign36
import evidence35
from paper import encode
from replay31 import archived_guides
import r36
import report36
from test_history36 import control, first_output, read as read_r35

HISTORY = HERE / "history"


def read(name):
    return (HISTORY / name).read_text(encoding="utf-8")


def compact(diff):
    """Keep single-only failures alongside main failures, without the correct rows."""
    errors = []
    for row in diff["rows"]:
        if row["complete"] and row["trace_correct"]:
            continue
        item = {key: row[key] for key in ("ordinal", "id", "task", "cell", "repeat", "complete", "trace_correct")}
        item["before"] = [b for b in row["before"]
                          if not b["correct"] or b["history_expected"] != b["history_reported"]]
        item["singles"] = [s for s in row["singles"] if not s["correct"]]
        item["changes"] = [c for c in row["changes"] if c["expected_mask"] != c["actual_mask"]
                           or not c["matches_expected"] or not c["matches_reported_first"]]
        errors.append(item)
    return dict(plan=diff["plan"], revision=diff["revision"], rows=errors)


class R36History(TestCase):
    @classmethod
    @archived_guides()
    def setUpClass(cls):
        cls.meta = json.loads(read("status.json"))
        cls.events = json.loads(read("events.json"))
        cls.diff = json.loads(read("diff.json"))
        cls.deltas = {row["ordinal"]: row for row in cls.diff["rows"]}
        cls.header, cls.trials = campaign36.build(*(cls.meta[k] for k in ("model", "version", "revision", "seed")))
        cls.answers = {t.row["ordinal"]: control(t.row["task"], cls.deltas.get(t.row["ordinal"]))
                       for t in cls.trials}

    def test_three_rounds_and_two_scoring_rules(self):
        self.assertEqual(self.header, {k: self.meta[k] for k in self.header})
        self.assertEqual(self.header["revision"], "4674407640f13039056916f16ee6210fd47175fa")
        self.assertEqual(Counter(Counter(t.text for t in self.trials).values()), {3: 8})
        self.assertEqual(list(self.deltas), [2, 5, 13, 14])
        self.assertEqual(self.meta["overall"]["tokens"], 325629)
        self.assertEqual(self.meta["stability"], dict(all_pass=5, mixed=3, all_fail=0, incomplete=0))
        self.assertEqual(self.meta["full_stability"], dict(all_pass=4, mixed=4, all_fail=0, incomplete=0))
        self.assertEqual(self.answers[13]["singles"][2][3], 5)
        self.assertEqual(self.answers[14]["singles"][0][0], 12)
        self.assertEqual(self.answers[14]["witness"][0], 12)
        controls = {(t.row["cell"], t.row["task"], t.row["repeat"]): self.answers[t.row["ordinal"]]
                    for t in self.trials}
        for task in campaign36.TASKS:
            for repeat in (1, 2, 3):
                self.assertEqual(controls["bare", task, repeat], controls["all_demand", task, repeat])

    def test_r35_comparison_matches_by_full_prompt_digest(self):
        previous = list(csv.DictReader(StringIO(read_r35("scores.csv"))))
        previous_deltas = {d["ordinal"]: d for d in json.loads(read_r35("diff.json"))["rows"]}
        old = [row for row in previous if row["task"] in campaign36.TASKS]
        self.assertEqual(Counter(r["input_sha256"] for r in old),
                         {t.row["input_sha256"]: 2 for t in self.trials})
        for current, prior in ((2, 20), (5, 21)):
            record = previous[prior - 1]
            self.assertEqual(self.trials[current - 1].row["input_sha256"], record["input_sha256"])
            self.assertEqual(self.answers[current], control(record["task"], previous_deltas[prior]))

    def test_two_extra_history_entries_explain_ten_misses(self):
        gold = evidence35.reference("literal3")
        two = evidence35.reference("literal2")
        self.assertEqual([n for n, answer in self.answers.items() if answer == two], [2, 5])
        for n in (2, 5):
            observed = self.answers[n]
            self.assertEqual(observed["history"], [1, *gold["history"]])
            self.assertEqual(observed["faults"], [mask & ~1 for mask in gold["faults"]])
            changed = [i for i, (a, b) in enumerate(zip(gold["faults"], observed["faults"], strict=True), 1)
                       if a != b]
            self.assertEqual(changed, [1, 4, 5, 6, 7])
        total = self.meta["overall"]
        self.assertEqual((total["linked_samples"], total["linked_misses"], total["misses"]), (2, 10, 10))

    def test_first_outputs_against_both_masks(self):
        counts = Counter()
        for trial in self.trials:
            task = trial.row["task"]
            samples = literal_eval(evidence35.public(task).split("samples = ")[1].splitlines()[0])
            answer = self.answers[trial.row["ordinal"]]
            masks = evidence35.reference(task)["faults"]
            for change, (gold, actual, value) in enumerate(zip(masks, answer["faults"], answer["witness"],
                                                              strict=True), 1):
                accurate = value == first_output(samples, gold, change)
                consistent = value == first_output(samples, actual, change)
                counts[accurate, consistent] += 1
        self.assertEqual(counts, {(True, True): 161, (False, True): 6, (False, False): 1})

    def check_archive(self, archive):
        doc = read("README.md")
        self.assertEqual(len(archive.namelist()), 19)
        self.assertEqual(len(set(archive.namelist())), 19)
        for name in archive.namelist():
            raw = archive.read(name)
            self.assertIn(f"| {name} | `{sha256(raw).hexdigest()}` |", doc)
            if name == "R36-Diff.json":
                self.assertEqual(compact(json.loads(raw)), self.diff)
            elif name.startswith("strict-"):
                self.assertEqual(raw, archive.read(name.removeprefix("strict-")))
            elif name in ("before.csv", "samples.csv", "singles.csv", "trials.json"):
                continue  # Rebuilt from the plan and the four deltas. The digest above covers the full file.
            elif name.endswith(".json"):
                self.assertEqual(json.loads(raw), json.loads(read(name)))
            else:
                self.assertEqual(raw.decode().replace("\r\n", "\n"), read(name.lower()))

    def test_all_nineteen_export_members_match_original_hashes(self):
        rows = []
        for trial, event in zip(self.trials, self.events, strict=True):
            answer = self.answers[trial.row["ordinal"]]
            saved = dict(events=event["events"], returncode=event["returncode"],
                         answer=encode(dict(answer=answer, ready=True)))
            receipt = dict(saved=saved, ns=event["ns"], failure="")
            row, observed = campaign33.evaluate(trial, receipt, self.header["version"])
            self.assertEqual(observed, event)
            rows.append(row)
        self.assertEqual([r["ordinal"] for r in rows if not r["complete"]], [2, 5, 14])
        failed = [r["ordinal"] for r in rows if not (r["complete"] and r["diagnostics"]["correct"])]
        self.assertEqual(failed, list(self.deltas))
        with TemporaryDirectory() as tmp:
            session = r36.Session(Path(tmp), self.header, self.trials, [])
            self.assertEqual(report36.export(session, rows, self.events, ""), self.meta)
            with ZipFile(session.folder / report36.ARCHIVE) as archive:
                self.check_archive(archive)
