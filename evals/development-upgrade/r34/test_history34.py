"""Reproduce R33's public reports using controls, observed deltas and redacted terminal events."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from bootstrap34 import HERE
import campaign33
import evidence33
from paper import encode
from replay31 import archived_guides
import report33
from session33 import Session

HISTORY = HERE / "history"


def read(name):
    return (HISTORY / name).read_text(encoding="utf-8")


def control(trial, event, delta):
    """Only substitute observations, never infer a missing raw response."""
    answer = evidence33.reference(trial.row["task"])
    if trial.row["ordinal"] == 10:
        answer["current"][5] = 2
    if delta:
        index = delta["change"] - 1
        answer["faults"][index] = delta["actual_mask"]
        answer["witness"][index] = delta["actual_witness"]
    saved = dict(events=event["events"], returncode=0, answer=encode(dict(answer=answer, ready=True)))
    return dict(saved=saved, ns=event["ns"], failure="")


class R33History(TestCase):
    @classmethod
    @archived_guides()
    def setUpClass(cls):
        cls.doc = read("README.md")
        cls.meta = json.loads(read("status.json"))
        cls.events = json.loads(read("events.json"))
        cls.diff = json.loads(read("diff.json"))
        cls.deltas = {d["ordinal"]: d for d in cls.diff["rows"]}
        cls.header, cls.trials = campaign33.build(*(cls.meta[k] for k in ("model", "version", "revision", "seed")))

    def test_input_plan_and_observed_changes(self):
        self.assertEqual(self.header, {key: self.meta[key] for key in self.header})
        self.assertEqual(len({t.row["id"] for t in self.trials}), 24)
        self.assertEqual(Counter(Counter(t.row["input_sha256"] for t in self.trials).values()), {2: 12})
        self.assertEqual(len(self.events), 24)
        self.assertEqual((self.diff["revision"], self.diff["task"]), (self.header["revision"], "contrast33"))
        self.assertEqual([d["ordinal"] for d in self.diff["rows"]], [11, 20, 21, 22])
        target = evidence33.reference("contrast33")
        for ordinal, d in self.deltas.items():
            self.assertEqual(self.trials[ordinal - 1].row["task"], "contrast33")
            index = d["change"] - 1
            self.assertIn(d["change"], (1, 2))
            self.assertEqual(d["expected_mask"], target["faults"][index])
            self.assertEqual(d["expected_witness"], target["witness"][index])
            self.assertEqual((d["extra_sample"], d["first_reported"]), (2, 2))
            self.assertEqual(d["actual_mask"] ^ d["expected_mask"], 2)
            self.assertEqual((d["before"], d["spec"], d["changed"], d["reported_first_output"]), (3, 3, 3, 3))
            self.assertNotEqual(d["actual_witness"], 3)
            self.assertIs(d["matches_reported_first"], False)
        wrong, = [r for r in csv.DictReader(read("samples.csv").splitlines()) if r["correct"] != "True"]
        self.assertEqual((wrong["ordinal"], wrong["sample"], wrong["current"], wrong["actual"]), ("10", "6", "1", "2"))

    def test_control_replay_matches_all_original_reports_and_metrics(self):
        rows = []
        for trial, event in zip(self.trials, self.events, strict=True):
            receipt = control(trial, event, self.deltas.get(trial.row["ordinal"]))
            row, observed = campaign33.evaluate(trial, receipt, self.header["version"])
            self.assertEqual(observed, event)
            self.assertEqual(row["transport"], "ok")
            rows.append(row)
        self.assertEqual([r["ordinal"] for r in rows if not r["complete"]], [10, 11, 20, 21, 22])
        self.assertEqual(sum(r["usage_tokens"] for r in rows), 323745)
        metrics = evidence33.aggregate(rows)
        self.assertEqual([(metrics[k]["n"], metrics[k]["d"]) for k in evidence33.METRICS],
                         [(324, 324), (4, 684), (60, 60), (143, 144), (5, 24)])
        failures = {r["ordinal"]: r["failures"] for r in rows}
        pairs, repeats = report33.compare(rows)
        self.assertEqual((len(pairs), len(repeats)), (24, 12))
        self.assertEqual(sum(bool(p["pass_delta"]) for p in repeats), 1)
        self.assertEqual(sum(failures[p["left_ordinal"]] != failures[p["right_ordinal"]] for p in repeats), 3)
        with TemporaryDirectory() as tmp:
            session = Session(Path(tmp), self.header, self.trials, [])
            self.assertEqual(report33.export(session, rows, self.events, ""), self.meta)
            with ZipFile(session.folder / "R33-Analysis.zip") as archive:
                self.assertEqual(len(archive.namelist()), 10)
                for name in archive.namelist():
                    raw = archive.read(name)
                    self.assertIn(f"| {name} | `{sha256(raw).hexdigest()}` |", self.doc)
                    if name in ("strict-pairs.csv", "trials.json"):
                        continue  # Derived files are pinned by digest only.
                    text = read(name.lower())
                    if name.endswith(".json"):
                        self.assertEqual(json.loads(raw), json.loads(text))
                    else:
                        self.assertEqual(raw.decode().replace("\r\n", "\n"), text)
        digest = sha256(read("diff.json").removesuffix("\n").encode()).hexdigest()
        self.assertIn(f"| R33-Diff.json | `{digest}` |", self.doc)
