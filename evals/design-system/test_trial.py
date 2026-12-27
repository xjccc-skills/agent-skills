import csv
import tempfile
import unittest
from pathlib import Path

import trial


class DesignTrial(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name) / "batch"
        trial.prepare(self.out)
        seed = (self.out / "private.txt").read_text(encoding="utf-8")
        self.batch = trial.papers(seed)

    def fill(self, missing=(), invalid=()):
        with (self.out / "reviews.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["id", "case", "status", *trial.RATINGS, "evidence"])
            for key, (case, arm, _) in self.batch.items():
                if case in missing and arm == "A":
                    writer.writerow([key, case, "missing", "", "", "", "", "", "host error"])
                elif case in invalid and arm == "B":
                    writer.writerow([key, case, "invalid", "", "", "", "", "", "refusal"])
                else:
                    writer.writerow([key, case, "rated", 2, 1, 2, 2, 1, "fixture"])

    def test_same_tasks_and_only_selected_guides(self):
        self.assertEqual(len(self.batch), 15)
        for case, ref in trial.CASES.items():
            a, b, c = (trial.paper(case, arm) for arm in trial.ARMS)
            intro = trial.INTRO.encode() + b"\n\n"
            self.assertTrue(all(prompt.startswith(intro) for prompt in (a, b, c)))
            shared = a.removeprefix(intro)
            self.assertTrue(shared.endswith(trial.INSTRUCTIONS.encode() + b"\n"))
            self.assertTrue(b.endswith(shared) and c.endswith(shared))
            self.assertTrue(c.startswith(b.removesuffix(shared)))
            self.assertNotIn(b"name: ui-reviewer", a)
            self.assertIn(b"name: ui-reviewer", b)
            self.assertNotIn(b"name: design-system", b)
            self.assertEqual(c, b.replace(shared, trial.design_notes(case).encode() + b"\n\n" + shared))
            self.assertLessEqual(len(c) - len(b), 800, case)
            self.assertNotIn(b"## Project example", c)
            for name in trial.CASES.values():
                doc = trial.DESIGN / "references" / f"{name}.md"
                self.assertEqual(trial.excerpt(doc).encode() in c, name == ref)

    def test_empty_or_duplicate_sections_stop_dispatch(self):
        path = self.out / "guide.md"
        for text in ("other", "x\n## Screen decisions\n", "x\n## Screen decisions\ntext\n## Screen decisions\n"):
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                trial.excerpt(path)

    def test_excludes_missing_triple_but_counts_failed_submission(self):
        self.fill(missing=["album"], invalid=["stock"])
        result = trial.score(self.out)
        self.assertEqual(result["paired"], 4)
        self.assertEqual(result["totals"]["points"], {"A": 32, "B": 24, "C": 32})
        self.assertIsNone(result["totals"]["seconds"])

    def test_zero_usage_is_distinct_from_incomplete_telemetry(self):
        self.fill()
        with (self.out / "usage.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["id", "case", *trial.COSTS])
            for key, (case, arm, _) in self.batch.items():
                writer.writerow([key, case, 100, "" if arm == "A" else 4, 0])
        totals = trial.score(self.out)["totals"]
        self.assertEqual(totals["tokens"]["A"], 500)
        self.assertEqual(totals["rework"]["C"], 0)
        self.assertIsNone(totals["seconds"])

    def test_rejects_incomplete_ratings_and_paper_drift(self):
        with self.assertRaises(ValueError):
            trial.score(self.out)
        self.fill()
        next((self.out / "papers").iterdir()).write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "题面"):
            trial.score(self.out)

    def test_no_unpaired_zero_or_silent_overwrite(self):
        self.fill(missing=trial.CASES)
        self.assertIsNone(trial.score(self.out)["totals"]["points"])
        with self.assertRaises(FileExistsError):
            trial.prepare(self.out)

    def test_rejects_invalid_observations_and_costs(self):
        self.fill()
        path = self.out / "reviews.csv"
        valid = path.read_text(encoding="utf-8")
        for malformed in ("3", "1.5", "-1", ""):
            path.write_text(valid.replace(",rated,2,", f",rated,{malformed},", 1), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "分数"):
                trial.score(self.out)
        path.write_text(valid, encoding="utf-8")
        usage = self.out / "usage.csv"
        data = usage.read_text(encoding="utf-8").replace(",,,", ",100,10,2", 1)
        usage.write_text(data, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "rework"):
            trial.score(self.out)

    def test_rejects_duplicate_id(self):
        self.fill()
        path = self.out / "reviews.csv"
        with path.open(encoding="utf-8") as file:
            duplicate = file.readlines()[1]
        with path.open("a", encoding="utf-8") as file:
            file.write(duplicate)
        with self.assertRaisesRegex(ValueError, "重复"):
            trial.score(self.out)
