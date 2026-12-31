"""Reproduce the R34 export twice without guessing the private baseline answer."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from bootstrap35 import HERE
import campaign33
import campaign34
import evidence34
from paper import encode
from replay31 import archived_guides
import r34
import report34
from test_evidence34 import run

HISTORY = HERE / "history"


def read(name):
    return (HISTORY / name).read_text(encoding="utf-8")


def compact(diff):
    """Keep the three failed papers and only their nonmatching observations."""
    diff["rows"] = [d for d in diff["rows"] if not d["complete"]]
    for d in diff["rows"]:
        d["singles"] = [s for s in d["singles"] if not s["correct"]]
        d["changes"] = [c for c in d["changes"] if c["expected_mask"] != c["actual_mask"]
                        or c["expected_witness"] != c["actual_witness"]]
    return diff


def control(trial, event, delta, probe):
    answer = evidence34.reference(trial.row["task"])
    if delta:
        for item in delta["singles"]:
            index = evidence34.SINGLE_MASKS.index(item["change"])
            answer["singles"][index][item["sample"] - 1] = item["actual"]
        for item in delta["changes"]:
            index = item["change"] - 1
            answer["faults"][index] = item["actual_mask"]
            answer["witness"][index] = item["actual_witness"]
        if delta["ordinal"] == 10:
            answer["before"][0] = probe  # Not observed. Both wrong probes must produce identical reports.
            answer["history"].insert(0, 1)
    saved = dict(events=event["events"], returncode=0, answer=encode(dict(answer=answer, ready=True)))
    return dict(saved=saved, ns=event["ns"], failure="")


class R34History(TestCase):
    @classmethod
    @archived_guides()
    def setUpClass(cls):
        cls.doc = read("README.md")
        cls.meta = json.loads(read("status.json"))
        cls.events = json.loads(read("events.json"))
        cls.diff = json.loads(read("diff.json"))
        cls.deltas = {d["ordinal"]: d for d in cls.diff["rows"]}
        cls.header, cls.trials = campaign34.build(*(cls.meta[k] for k in ("model", "version", "revision", "seed")))

    def test_plan_cost_and_three_failed_controls(self):
        self.assertEqual(self.header, {key: self.meta[key] for key in self.header})
        self.assertEqual(len({t.row["id"] for t in self.trials}), 24)
        self.assertEqual(Counter(Counter(t.row["input_sha256"] for t in self.trials).values()), {2: 12})
        self.assertEqual(len(self.events), 24)
        self.assertEqual(list(self.deltas), [1, 10, 15])
        self.assertEqual(self.meta["overall"]["tokens"], 325771)
        self.assertEqual(self.meta["overall"]["singles"], dict(n=427, d=432))
        self.assertEqual(self.meta["overall"]["metrics"]["regression_recall"], dict(n=402, d=408))
        self.assertEqual(self.meta["overall"]["metrics"]["false_positive_rate"], dict(n=1, d=600))
        for ordinal, expected in ((1, [5, 5]), (15, [3, 3])):
            pair = self.deltas[ordinal]["tail_pair_x"]
            self.assertEqual([v["expected"] for v in pair], [3, 5])
            self.assertEqual([v["actual"] for v in pair], expected)

    def test_one_history_misclassification_explains_five_misses(self):
        row = self.deltas[10]
        self.assertEqual(row["before_error_samples"], [1])
        self.assertEqual(row["history_error_samples"], [1])
        self.assertEqual([c["change"] for c in row["changes"]], [1, 4, 5, 6, 7])
        for change in row["changes"]:
            self.assertEqual(change["actual_mask"] ^ change["expected_mask"], 1)
            self.assertEqual([s["sample"] for s in change["missed_samples"]], [1])
            self.assertTrue(change["matches_reported_first"])
        for path, expected in (("d/ / / /bb/0/", [8, 10, 8, 4, 2]), ("d/ / /bb/0/", [10, 10, 6, 4, 2])):
            self.assertEqual([run((path, 5), mask) for mask in (0, 1, 2, 4, 7)], expected)

    def check_archive(self, archive):
        self.assertEqual(len(set(archive.namelist())), 12)
        for name in archive.namelist():
            raw = archive.read(name)
            self.assertIn(f"| {name} | `{sha256(raw).hexdigest()}` |", self.doc)
            if name == "R34-Diff.json":
                self.assertEqual(compact(json.loads(raw)), self.diff)
            elif name in ("strict-pairs.csv", "trials.json"):
                continue  # Duplicate or derived data, pinned by digest only.
            elif name.endswith(".json"):
                self.assertEqual(json.loads(raw), json.loads(read(name)))
            else:
                self.assertEqual(raw.decode().replace("\r\n", "\n"), read(name.lower()))

    def test_two_synthetic_baselines_match_all_twelve_original_files(self):
        for probe in (7, 10):
            with self.subTest(probe=probe), TemporaryDirectory() as tmp:
                rows = []
                for trial, event in zip(self.trials, self.events, strict=True):
                    receipt = control(trial, event, self.deltas.get(trial.row["ordinal"]), probe)
                    row, observed = campaign33.evaluate(trial, receipt, self.header["version"])
                    self.assertEqual(observed, event)
                    rows.append(row)
                self.assertEqual([r["ordinal"] for r in rows if not r["complete"]], [1, 10, 15])
                session = r34.Session(Path(tmp), self.header, self.trials, [])
                self.assertEqual(report34.export(session, rows, self.events, ""), self.meta)
                with ZipFile(session.folder / report34.ARCHIVE) as archive:
                    self.check_archive(archive)
