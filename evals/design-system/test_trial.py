import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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

    def test_lite_uses_only_role_principles_and_keeps_d4_design_contrasts(self):
        for case in trial.CASES:
            full = {arm: trial.paper(case, arm, "D4") for arm in trial.ARMS}
            lite = {arm: trial.paper(case, arm, "D4-lite") for arm in trial.ARMS}
            savings = trial.role_savings(case)
            self.assertGreater(savings, 0)
            self.assertEqual({len(full[k]) - len(lite[k]) for k in trial.ARMS}, {savings})
            task = trial.paper(case, "A").removeprefix(trial.INTRO.encode() + b"\n\n")
            base = lite["B"].removesuffix(task)
            self.assertIn(b"Reuse the project's navigation", base)
            self.assertIn(b"Check that the next action is visible", base)
            self.assertEqual(b"For a form," in base, case == "itinerary")
            for skipped in (b"name:", b"Return changed paths", b"Mini app", b"Inspect actual", b"read-only"):
                self.assertNotIn(skipped, base)
            entry = trial.excerpt(trial.DESIGN / "SKILL.md").encode()
            self.assertNotIn(entry, base)
            self.assertEqual(lite["A"], base + entry + b"\n\n" + task)
            self.assertEqual(lite["C"], base + trial.design_notes(case).encode() + b"\n\n" + task)

    def test_lite_never_reads_unselected_guides(self):
        task = trial.HERE / "cases/stock.md"
        roles = {trial.ROLE_FIXTURES / f"{role}.md" for role in ("frontend-builder", "ui-reviewer")}
        entry = trial.DESIGN / "SKILL.md"
        guide = trial.DESIGN / "references/carbon.md"
        read = Path.read_text
        for arm, extra in (("A", {entry}), ("B", set()), ("C", {entry, guide})):
            with patch.object(Path, "read_text", autospec=True, side_effect=read) as reader:
                trial.paper("stock", arm, trial.LITE)
                self.assertCountEqual([c.args[0] for c in reader.call_args_list], {task} | roles | extra)

    def test_lite_rejects_incomplete_duplicate_and_changed_role_rules(self):
        role = "frontend-builder"
        source = (trial.ROLE_FIXTURES / f"{role}.md").read_text(encoding="utf-8")
        for missing in ("Reuse the project's", "For a form,"):
            with self.assertRaisesRegex(ValueError, "轻量原则"):
                trial._selected_rules(role, source.replace(missing, ""), "含表单")
        with self.assertRaisesRegex(ValueError, "轻量原则"):
            trial._selected_rules(role, source + "\n" + source, "查看列表")
        no_form = source.replace("For a form,", "")
        self.assertNotIn("For a form,", trial._selected_rules(role, no_form, "查看列表"))
        self.assertIn("For a form,", trial._selected_rules(role, source, "编辑区"))

    def test_manual_suite_round_trip_and_legacy_d3(self):
        self.fill()
        (self.out / "suite.txt").unlink()
        self.assertEqual(trial.score(self.out)["suite"], "D3")
        for suite in ("D4", "D4-lite"):
            self.out = self.out.parent / suite
            trial.prepare(self.out, suite)
            seed = (self.out / "private.txt").read_text(encoding="utf-8")
            self.batch = trial.papers(seed, suite)
            self.assertFalse(self.batch.keys() & trial.papers(seed, "D3").keys())
            self.fill()
            self.assertEqual(trial.score(self.out)["suite"], suite)
            self.assertEqual(trial.score(self.out, suite)["paired"], 5)
            with self.assertRaisesRegex(ValueError, "版本"):
                trial.score(self.out, "D3")
            (self.out / "suite.txt").write_text("D3", encoding="utf-8")
            with self.assertRaises(ValueError):
                trial.score(self.out)

    def test_manual_lite_refuses_changed_material_even_with_unchanged_anchor(self):
        self.out = self.out.parent / "lite"
        trial.prepare(self.out, trial.LITE)
        self.batch = trial.papers((self.out / "private.txt").read_text(encoding="utf-8"), trial.LITE)
        self.fill()
        read = Path.read_text

        def changed(path, **kwargs):
            return read(path, **kwargs).replace("accessibility and recovery", "recovery")

        with patch.object(Path, "read_text", autospec=True, side_effect=changed):
            with self.assertRaisesRegex(ValueError, "题面或指南"):
                trial.score(self.out)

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
