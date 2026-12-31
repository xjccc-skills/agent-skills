"""Replay the R35 measurements without storing the private journal or answer text."""
from ast import literal_eval
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from bootstrap36 import HERE
import campaign33
import campaign35
import evidence35
from paper import encode
from replay31 import archived_guides
import r35
import report35
from test_evidence34 import run

HISTORY = HERE / "history"


def read(name):
    return (HISTORY / name).read_text(encoding="utf-8")


def compact(diff):
    """Keep only mismatched observations and how each changed witness was selected."""
    errors = []
    for row in diff["rows"]:
        if row["complete"]:
            continue
        item = {key: row[key] for key in ("ordinal", "id", "task", "cell", "repeat")}
        item["before"] = [b for b in row["before"]
                          if not b["correct"] or b["history_expected"] != b["history_reported"]]
        item["singles"] = [s for s in row["singles"] if not s["correct"]]
        keys = ("change", "expected_mask", "actual_mask", "expected_witness", "actual_witness",
                "first_reported", "reported_first_output", "matches_reported_first")
        item["changes"] = [{k: c[k] for k in keys} for c in row["changes"]
                           if c["expected_mask"] != c["actual_mask"] or c["expected_witness"] != c["actual_witness"]]
        errors.append(item)
    return dict(plan=diff["plan"], revision=diff["revision"], rows=errors)


def control(task, delta):
    """Apply the six papers' measured differences to the frozen reference."""
    answer = evidence35.reference(task)
    if not delta:
        return answer
    history = set(answer["history"])
    for item in delta["before"]:
        sample = item["sample"]
        answer["before"][sample - 1] = item["actual"]
        if item["history_reported"]:
            history.add(sample)
        else:
            history.discard(sample)
    answer["history"] = sorted(history)
    for item in delta["singles"]:
        index = evidence35.SINGLE_MASKS.index(item["change"])
        answer["singles"][index][item["sample"] - 1] = item["actual"]
    for item in delta["changes"]:
        index = item["change"] - 1
        answer["faults"][index] = item["actual_mask"]
        answer["witness"][index] = item["actual_witness"]
    return answer


def first_output(samples, mask, change):
    return next((run(row, change) for i, row in enumerate(samples) if mask & (1 << i)), None)


class R35History(TestCase):
    @classmethod
    @archived_guides()
    def setUpClass(cls):
        cls.meta = json.loads(read("status.json"))
        cls.events = json.loads(read("events.json"))
        cls.diff = json.loads(read("diff.json"))
        cls.deltas = {row["ordinal"]: row for row in cls.diff["rows"]}
        cls.header, cls.trials = campaign35.build(*(cls.meta[k] for k in ("model", "version", "revision", "seed")))
        cls.answers = {t.row["ordinal"]: control(t.row["task"], cls.deltas.get(t.row["ordinal"]))
                       for t in cls.trials}

    def test_same_eight_prompts_in_two_rounds(self):
        self.assertEqual(self.header, {k: self.meta[k] for k in self.header})
        self.assertEqual(list(self.deltas), [5, 17, 20, 21, 22, 24])
        self.assertEqual(self.meta["overall"]["tokens"], 325549)
        first = {t.text: t.row["ordinal"] for t in self.trials[:16] if t.row["task"].endswith("3")}
        second = {t.text: t.row["ordinal"] for t in self.trials[16:]}
        self.assertEqual(len(first), 8)
        self.assertEqual(first.keys(), second.keys())
        outcomes = Counter((first[t] not in self.deltas, second[t] not in self.deltas) for t in first)
        self.assertEqual(outcomes, {(True, True): 2, (True, False): 5, (False, True): 1})

    def test_four_extra_history_entries_explain_nineteen_misses(self):
        missed = 0
        for number, sample in ((5, 1), (17, 2), (20, 1), (21, 1)):
            reference = evidence35.reference(self.deltas[number]["task"])
            observed = self.answers[number]
            self.assertEqual(observed["history"], sorted([*reference["history"], sample]))
            expected = [mask & ~(1 << (sample - 1)) for mask in reference["faults"]]
            self.assertEqual(observed["faults"], expected)
            missed += sum(a != b for a, b in zip(reference["faults"], expected, strict=True))
        self.assertEqual(missed, 19)
        two = evidence35.reference("literal2")
        self.assertEqual([n for n in self.deltas if self.answers[n] == two], [20, 21])

    def test_witness_accuracy_and_consistency_are_different(self):
        # Compute both first outputs from the printed samples and the two masks.
        counts = Counter()
        for t in self.trials:
            task = t.row["task"]
            samples = literal_eval(evidence35.public(task).split("samples = ")[1].splitlines()[0])
            answer = self.answers[t.row["ordinal"]]
            target = evidence35.reference(task)["faults"]
            comparisons = zip(target, answer["faults"], answer["witness"], strict=True)
            for change, (gold, actual, value) in enumerate(comparisons, 1):
                accurate = value == first_output(samples, gold, change)
                consistent = value == first_output(samples, actual, change)
                counts[accurate, consistent] += 1
        self.assertEqual(counts, {(True, True): 155, (False, True): 9, (False, False): 4})
        self.assertEqual(self.meta["overall"]["witness_consistency"], dict(n=164, d=168))

    def check_archive(self, archive):
        doc = read("README.md")
        self.assertEqual(len(set(archive.namelist())), 16)
        for name in archive.namelist():
            raw = archive.read(name)
            self.assertIn(f"| {name} | `{sha256(raw).hexdigest()}` |", doc)
            if name == "R35-Diff.json":
                self.assertEqual(compact(json.loads(raw)), self.diff)
            elif name in ("strict-factors.csv", "strict-pairs.csv"):
                self.assertEqual(raw, archive.read(name.removeprefix("strict-")))
            elif name in ("samples.csv", "singles.csv", "trials.json"):
                continue  # Rebuilt from the plan and deltas. The original digest is checked above.
            elif name.endswith(".json"):
                self.assertEqual(json.loads(raw), json.loads(read(name)))
            else:
                self.assertEqual(raw.decode().replace("\r\n", "\n"), read(name.lower()))

    def test_all_sixteen_export_members_match_original_hashes(self):
        rows = []
        for trial, event in zip(self.trials, self.events, strict=True):
            answer = self.answers[trial.row["ordinal"]]
            saved = dict(events=event["events"], returncode=event["returncode"],
                         answer=encode(dict(answer=answer, ready=True)))
            receipt = dict(saved=saved, ns=event["ns"], failure="")
            row, observed = campaign33.evaluate(trial, receipt, self.header["version"])
            self.assertEqual(observed, event)
            rows.append(row)
        self.assertEqual([r["ordinal"] for r in rows if not r["complete"]], list(self.deltas))
        with TemporaryDirectory() as tmp:
            session = r35.Session(Path(tmp), self.header, self.trials, [])
            self.assertEqual(report35.export(session, rows, self.events, ""), self.meta)
            with ZipFile(session.folder / report35.ARCHIVE) as archive:
                self.check_archive(archive)
