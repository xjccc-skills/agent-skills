"""Synthetic R25 records only. No local archives, model access or executables required."""
from copy import deepcopy
import csv
import json
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import regrade25 as app


def fixture(kind):
    """Build old papers and seal synthetic replies inside the trusted R25 copy."""
    import materials25 as old
    import host23
    from paper import encode
    import records23
    import trials24
    import trials25

    probe, manual = kind == "probe", kind == "manual"
    task = next(t for t in old.PROBES if old.expected(t)) if probe else "plus-review2"
    batch = Path(kind).resolve()
    with patch.object(old, "revision", return_value={}):
        old.prepare(batch, study="probe" if probe else "main", models=["m1"], tasks=[task], repeats=1,
                    host="manual" if manual else "ollama", mode="demand" if probe else "fixed",
                    reader="tool" if probe else "local", environment={}, effort=None, max_output=2048,
                    retry=not (probe or manual))
    plan, book, papers = old.verify(batch)

    def reply(result):
        return encode(dict(ready=True, answer=result))

    def capture(row, phase, paper):
        usage = dict(input_tokens=15, output_tokens=5)
        if probe:
            keys = list(old.expected(task))
            answer = {k: book.stamps[k] for k in keys}
            fake = reply(answer), usage, "ok", host23.diagnostics(), keys
            with patch.object(trials24.ollama24, "request", return_value=fake):
                return trials24.record(batch, plan, book, row, phase, paper)
        raw = "{}" if phase == "first" else reply(old.logic25.REFERENCE["review2"])
        with patch.object(host23, "request", return_value=(raw, usage, "ok", host23.diagnostics())):
            return trials24.record(batch, plan, book, row, phase, paper)

    for row in plan["trials"]:
        if manual:
            answer = deepcopy(old.logic25.REFERENCE["review2"])
            answer["faults"][1].insert(1, 3)
            (batch / "answers" / (row["id"] + ".json")).write_text(reply(answer), encoding="utf-8")
        else:
            (batch / "issued" / row["id"]).touch()
            trials25.trial(book, row, papers[row["id"]], capture)
    records23.check_seal(batch, plan, finish=True)


class Regrade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(TemporaryDirectory()))
        code = app.trusted_tree(cls.root / "code")
        setup = ("import sys; sys.path[:0] = sys.argv[1:]; from test_regrade25 import fixture; "
                 "fixture('auto'); fixture('manual'); fixture('probe')")
        subprocess.run([sys.executable, "-I", "-B", "-c", setup, str(code.parent / "r25"),
                        str(app.HERE)], cwd=cls.root, check=True)

    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory()))
        self.out = self.work / "result"

    def run_cli(self, source, *extra, fail=False):
        cmd = [sys.executable, "-B", app.__file__, str(source), "--out", str(self.out), *extra]
        result = subprocess.run(cmd, text=True, capture_output=True)
        self.assertEqual(result.returncode, 2 if fail else 0, result.stderr)
        if not fail:
            with (self.out / "comparison.csv").open(encoding="utf-8", newline="") as data:
                return list(csv.DictReader(data))

    def test_manual_archive_and_review_direction(self):
        batch = self.root / "manual"
        archive = self.work / "manual.zip"
        with ZipFile(archive, "x") as z:
            for path in batch.rglob("*"):
                z.write(path, path.relative_to(batch).as_posix())
            z.writestr("REPORT.md", "do not trust derived data")
        root = json.loads((batch / "manifest.json").read_text(encoding="utf-8"))["root"]
        rows = self.run_cli(archive, "--expect-root", root)
        self.assertEqual(len(rows), 3)
        for r in rows:
            self.assertEqual((r["r26_review_misses"], r["r26_false_positives"]), ("0", "1"))
            self.assertEqual((r["r25_complete"], r["r26_complete"], r["tokens"]), ("0", "0", ""))
        self.assertIn(root, (self.out / "REPORT.md").read_text(encoding="utf-8"))
        self.run_cli(archive, fail=True)

    def test_original_retry_and_token_counts(self):
        batch = self.root / "auto"
        old = {p: p.read_bytes() for p in batch.rglob("*") if p.is_file()}
        rows = self.run_cli(batch)
        self.assertEqual(len(rows), 3)
        for r in rows:
            self.assertEqual((r["r25_first"], r["r26_first"], r["retry"]), ("0", "0", "1"))
            self.assertEqual((r["r25_complete"], r["r26_complete"]), ("1", "1"))
            self.assertEqual((r["first_tokens"], r["retry_tokens"], r["tokens"]), ("20", "20", "40"))
        self.assertEqual({p: p.read_bytes() for p in batch.rglob("*") if p.is_file()}, old)

    def test_old_probe_stamps(self):
        rows = self.run_cli(self.root / "probe")
        self.assertEqual({r["arm"] for r in rows}, {"P", "N"})
        self.assertTrue(all(r["r26_complete"] == r["r25_complete"] == "1" for r in rows))

    def test_interrupted_directory_writes_are_not_sealed_answers(self):
        batch = self.work / "interrupted"
        app.stage_batch(self.root / "auto", batch)
        key = next((batch / "issued").iterdir()).name
        for phase in ("first", "retry"):
            (batch / "receipts" / f"{key}.{phase}.part").write_bytes(b"{")
        self.assertTrue(all(r["r26_complete"] == "1" for r in self.run_cli(batch)))
        (batch / "receipts" / f"{key}.retry.json.part").touch()
        with self.assertRaisesRegex(ValueError, "unexpected"):
            app.stage_batch(batch, self.work / "unknown")
        archive = self.work / "interrupted.zip"
        with ZipFile(archive, "x") as z:
            z.writestr(f"receipts/{key}.first.part", b"{")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            app.stage_batch(archive, self.work / "unsealed")

    def test_seal_and_output_boundary(self):
        batch = self.root / "auto"
        self.run_cli(batch, "--expect-root", "0" * 64, fail=True)
        copy = self.work / "copy"
        app.stage_batch(batch, copy)
        next((copy / "receipts").iterdir()).write_text("{}")
        self.run_cli(copy, fail=True)
        self.assertFalse(self.out.exists())
        for self.out in (batch / "new", app.HERE / "new"):
            self.run_cli(batch, fail=True)
            self.assertFalse(self.out.exists())

    def test_unknown_linked_and_oversize_entries(self):
        link = ZipInfo("queue.csv")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        forbidden = ("../queue.csv", "program.py", link, "/queue.csv", "papers/../../queue.csv")
        for i, name in enumerate(forbidden):
            archive = self.work / "bad.zip"
            with ZipFile(archive, "w") as z:
                z.writestr(name, "unknown")
            with self.assertRaises(ValueError):
                app.stage_batch(archive, self.work / f"check{i}")
        with patch.object(app, "MAX_FILE", 10), self.assertRaisesRegex(ValueError, "oversize"):
            app.stage_batch(self.root / "manual", self.work / "large")
        linked = self.work / "linked"
        linked.mkdir()
        try:
            (linked / "queue.csv").symlink_to(self.root / "manual/queue.csv")
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "linked"):
            app.stage_batch(linked, self.work / "symlink")


if __name__ == "__main__":
    unittest.main()
