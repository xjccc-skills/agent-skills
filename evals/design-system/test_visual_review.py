import contextlib
import csv
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from compare_report import write_report
from trial import SCORER
from visual_review import FIELDS, pack, prepare, reveal


def fixture_plan(rows, suite="D3", config=None):
    config = config or {"host": "demo"}
    trials = []
    for row in reversed(rows):
        assignment = {k: row[k] for k in ("id", "model", "case", "repeat", "arm")}
        prompt = f"{suite}-{row['case']}-{row['arm']}".encode()
        trials.append(dict(assignment, sha256=hashlib.sha256(prompt).hexdigest()))
    return dict(suite=suite, scorer=SCORER, trials=trials, config=config,
                config_sha256=hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest())


class VisualReview(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name)
        (self.out / "shots").mkdir()
        self.rows = []
        self.add_triple("model-x", 1)
        self.sheet = self.out / "visual.csv"

    def add_triple(self, model, repeat, statuses=("rated",) * 3):
        for arm, status in zip("ABC", statuses, strict=True):
            key = f"{len(self.rows):016x}"
            shots = []
            if status == "rated":
                for size in ("narrow", "wide"):
                    shot = f"shots/{key}-{size}.png"
                    (self.out / shot).write_bytes(shot.encode())
                    shots.append(shot)
            self.rows.append(dict(id=key, model=model, arm=arm, case="album", repeat=repeat,
                                  status=status, points=None if status == "missing" else 0,
                                  tokens=None, seconds=None, checks=dict.fromkeys(map(str, range(10)), False),
                                  reason="", screenshots=shots))

    def generate(self, suite="D3"):
        (self.out / "plan.json").write_text(json.dumps(fixture_plan(self.rows, suite)))
        write_report(self.out, self.rows, paper_suite=suite)
        prepare(self.out, self.rows)
        with self.sheet.open(encoding="utf-8", newline="") as file:
            header, *rows = csv.reader(file)
        self.assertEqual(header, list(FIELDS))
        return rows

    def save(self, rows):
        with self.sheet.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(FIELDS)
            writer.writerows(rows)

    def test_review_is_blind_and_complete_pairs_are_independent_of_auto_scores(self):
        self.add_triple("model-x", 2)
        self.add_triple("model-y", 1, ("rated", "invalid", "rated"))
        self.add_triple("model-y", 2, ("missing", "rated", "rated"))
        rows = self.generate()
        self.assertEqual(len(rows), 10)
        self.assertTrue(all(r[1] == "album" and r[2].startswith("img-") and r[3:] == [""] * 6 for r in rows))
        self.assertNotIn("model", self.sheet.read_text())
        for i, row in enumerate(rows):
            if i != 4:
                row[3:] = [str(i % 3)] * 5 + ["标题和正文 <script>"]
        auto = (self.out / "summary.json").read_bytes()
        self.save(reversed(rows))
        reviews = self.sheet.read_bytes()
        self.generate()
        self.assertEqual(reviews, self.sheet.read_bytes())
        result = reveal(self.out)
        self.assertEqual(json.loads((self.out / "visual-summary.json").read_bytes()), result)
        x, y = (result["models"][name] for name in ("model-x", "model-y"))
        self.assertEqual((x["paired"], x["planned"], y["paired"]), (1, 2, 0))
        self.assertEqual([a["points"] for a in x["arms"].values()], [0, 5, 10])
        self.assertEqual(x["arms"]["C"]["mean_dimensions"]["配色"], 2)
        self.assertIsNone(y["arms"]["C"]["mean_points"])
        self.assertEqual((self.out / "summary.json").read_bytes(), auto)
        report = (self.out / "visual-report.html").read_text(encoding="utf-8")
        self.assertIn("&lt;script&gt;", report)
        self.assertNotIn("<script>", report)
        self.assertIn(self.rows[0]["screenshots"][0], report)
        self.assertIn("B 组未评", report)
        self.assertIn("A 组无可评截图", report)

    def test_empty_sheet_can_expand_on_resume(self):
        self.generate()
        self.add_triple("model-x", 2)
        self.assertEqual(len(self.generate()), 6)
        self.assertEqual(reveal(self.out)["models"]["model-x"]["paired"], 0)

    def test_rejects_missing_or_mixed_ids_partial_marks_and_missing_evidence(self):
        rows = self.generate()
        for edited in (rows[:-1], [*rows, rows[0]], [["f" * 16, *rows[0][1:]], *rows[1:]],
                       [[rows[0][0], "stock", *rows[0][2:]], *rows[1:]]):
            self.save(edited)
            with self.assertRaises(ValueError):
                reveal(self.out)
        for marks in (["1"] * 5 + [" "], ["1", "", "0", "2", "1", "注"], ["3"] * 5 + ["注"]):
            rows[0][3:] = marks
            self.save(rows)
            with self.assertRaises(ValueError):
                reveal(self.out)
        self.assertFalse((self.out / "visual-report.html").exists())

    def test_malformed_csv_is_reported_without_writing(self):
        self.generate()
        with self.sheet.open("a", encoding="utf-8") as file:
            file.write('"unfinished')
        with self.assertRaisesRegex(ValueError, "CSV"):
            reveal(self.out)
        self.assertFalse((self.out / "visual-summary.json").exists())

    def test_changed_image_cannot_reuse_nonempty_sheet(self):
        rows = self.generate()
        rows[0][3:] = ["1"] * 5 + ["说明"]
        self.save(rows)
        saved = self.sheet.read_bytes()
        shot = self.out / self.rows[0]["screenshots"][1]
        shot.write_bytes(b"new")
        with contextlib.redirect_stderr(io.StringIO()) as log:
            self.generate()
        self.assertIn("保留旧评分", log.getvalue())
        self.assertEqual(self.sheet.read_bytes(), saved)
        with self.assertRaisesRegex(ValueError, "已变化"):
            reveal(self.out)
        shot.unlink()
        with self.assertRaisesRegex(ValueError, "缺少截图"):
            reveal(self.out)

    def test_same_images_and_ids_from_another_suite_require_new_ratings(self):
        old = self.generate()
        for suite in ("D4", "D4-lite"):
            fresh = self.generate(suite)
            self.assertNotEqual(old[0][2], fresh[0][2])
            pack(self.out)
            with ZipFile(self.out / "blind.zip") as blind:
                self.assertEqual(blind.read("visual.csv"), self.sheet.read_bytes())
                self.assertNotIn(suite.encode(), blind.read("visual.csv"))
            old[0][3:] = ["2"] * 5 + ["旧套卷"]
            self.save(old)
            with self.assertRaisesRegex(ValueError, "图版"):
                reveal(self.out)
            self.save(fresh)
            old = fresh

    def test_missing_or_changed_batch_metadata_stops_pack_and_reveal(self):
        self.generate("D4-lite")
        for name in ("plan.json", "summary.json", "visual-evidence.json"):
            path = self.out / name
            saved = path.read_bytes()
            for changed in (None, dict(json.loads(saved), scorer="different"), dict(json.loads(saved), other=1)):
                if changed is None:
                    path.unlink()
                else:
                    path.write_text(json.dumps(changed))
                for operation in (pack, reveal):
                    with self.subTest(name=name, operation=operation), self.assertRaises(ValueError):
                        operation(self.out)
                path.write_bytes(saved)
        self.assertFalse((self.out / "visual-report.html").exists())
        self.assertFalse((self.out / "blind.zip").exists())

    def test_same_images_after_a_rescore_do_not_accept_an_old_offline_sheet(self):
        old = self.generate()
        self.rows[0].update(points=9, checks={str(i): i < 9 for i in range(10)})
        self.generate()
        old[0][3:] = ["2"] * 5 + ["原表"]
        self.save(old)
        with self.assertRaisesRegex(ValueError, "图版"):
            reveal(self.out)

    def test_score_assignment_and_paths_are_checked(self):
        self.generate()
        path = self.out / "scores.csv"
        saved = path.read_text(encoding="utf-8")
        for text in (saved.replace("model-x", "model-z"), saved.replace(",B,", ",A,"),
                     saved.replace("shots/", "../"), saved.replace(",1,C,", ",2,C,")):
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                reveal(self.out)
        path.write_text(saved, encoding="utf-8")
        shot = self.out / self.rows[0]["screenshots"][0]
        shot.unlink()
        shot.symlink_to(path)
        with self.assertRaisesRegex(ValueError, "符号链接"):
            reveal(self.out)

    def test_returned_offline_sheet_cannot_follow_a_changed_image(self):
        old = self.generate()
        (self.out / self.rows[0]["screenshots"][1]).write_bytes(b"new")
        self.generate()
        old[0][3:] = ["2"] * 5 + ["原图"]
        self.save(old)
        with self.assertRaisesRegex(ValueError, "图版"):
            reveal(self.out)
