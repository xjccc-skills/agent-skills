"""Offline fixtures. No private uploads, model requests or local model catalogs."""
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import regrade26 as app


def fixture(kind):
    """Seal R26 material from the temporary frozen checkout."""
    import host23
    import logic25
    import materials26 as old
    from paper import encode
    import receipts26
    import records23
    import trials26

    batch = Path(kind).resolve()
    probe, quick = kind == "probe", kind == "quick"
    task = "next-simple1" if quick else "plus-money2"
    if probe:
        task = next(t for t in old.PROBES if old.expected(t))
    with patch.object(old, "revision", return_value={}):
        old.prepare(batch, study="probe" if probe else "main", models=["synthetic"], tasks=[task], repeats=1,
                    host="manual" if quick else "ollama", mode="both" if quick else "demand",
                    reader="tool" if probe else "local", quick=quick, environment={}, effort=None,
                    max_output=2048, retry=not (probe or quick))
    plan, book, papers = old.verify(batch)

    def capture(row, phase, paper):
        usage = dict(input_tokens=15, output_tokens=5, cached_input_tokens=4)
        if probe:
            keys = list(old.expected(task))
            raw = encode(dict(ready=True, answer={k: book.stamps[k] for k in keys}))
            fake = raw, usage, "ok", host23.diagnostics(), keys, []
            with patch.object(receipts26, "request", return_value=fake):
                return receipts26.record(batch, plan, book, row, phase, paper)
        answer = deepcopy(logic25.REFERENCE["money2"])
        if phase == "first":
            answer["edits"]["decide"] = "+".join(["net"] * 40)
        fake = encode(dict(ready=True, answer=answer)), usage, "ok", host23.diagnostics()
        with patch.object(host23, "request", return_value=fake):
            return receipts26.record(batch, plan, book, row, phase, paper)

    for row in plan["trials"]:
        key = row["id"]
        if row["reuse_of"]:
            continue
        if quick:
            answer = old.NEW[task].REFERENCE["simple1"]
            raw = encode(dict(ready=True, answer=answer))
            (batch / "answers" / (key + ".json")).write_text(raw, encoding="utf-8")
        else:
            (batch / "issued" / key).touch()
            trials26.trial(book, row, papers[key], capture)
    records23.check_seal(batch, plan, finish=True)


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Regrade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(TemporaryDirectory()))
        code = app.trusted_tree(cls.root / "code")
        setup = ("import sys; sys.path[:0] = sys.argv[1:]; from test_regrade26 import fixture; "
                 "fixture('retry'); fixture('quick'); fixture('probe')")
        subprocess.run([sys.executable, "-I", "-B", "-c", setup, str(code), str(app.HERE)],
                       cwd=cls.root, check=True)

    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory()))
        self.out = self.work / "result"

    def run_cli(self, source, *extra, fail=False):
        cmd = [sys.executable, "-B", app.__file__, str(source), "--out", str(self.out), *extra]
        result = subprocess.run(cmd, text=True, capture_output=True)
        self.assertEqual(result.returncode, 2 if fail else 0, result.stderr)
        if not fail:
            return read_rows(self.out / "comparison.csv")

    def test_preserve_original_retry_and_usage(self):
        batch = self.root / "retry"
        before = {p: p.read_bytes() for p in batch.rglob("*") if p.is_file()}
        rows = self.run_cli(batch)
        self.assertEqual(len(rows), 3)
        for r in rows:
            self.assertEqual((r["r26_first"], r["r27_first"], r["retry"]), ("0", "0", "1"))
            self.assertEqual(r["r27_first_issue"], "ast_limit")
            self.assertEqual((r["r26_complete"], r["r27_complete"]), ("1", "1"))
            self.assertEqual((r["first_tokens"], r["retry_tokens"], r["tokens"]), ("20", "20", "40"))
        for r in read_rows(self.out / "R26-regrade.csv"):
            self.assertEqual((r["ast_limit"], r["ast_retry_tokens"], r["cached_input_tokens"]), ("1", "20", "8"))
        self.assertEqual(before, {p: p.read_bytes() for p in batch.rglob("*") if p.is_file()})

    def test_probe_uses_historical_stamps(self):
        rows = self.run_cli(self.root / "probe")
        self.assertEqual({r["arm"] for r in rows}, {"P", "N"})
        self.assertTrue(all(r["r26_complete"] == r["r27_complete"] == "1" for r in rows))

    def test_manual_quick_zip_preserves_unmeasured_tokens_and_excludes_aliases(self):
        batch = self.root / "quick"
        archive = self.work / "quick.zip"
        with ZipFile(archive, "x") as z:
            for path in batch.rglob("*"):
                z.write(path, path.relative_to(batch).as_posix())
            z.writestr("summary.csv", "ignored derived file")
        root = json.loads((batch / "manifest.json").read_text(encoding="utf-8"))["root"]
        rows = self.run_cli(archive, "--expect-root", root)
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r["mode"] == "fixed" and r["r27_complete"] == "1" for r in rows))
        totals = read_rows(self.out / "R26-regrade.csv")
        self.assertTrue(all(r["tokens"] == "" and r["unknown_token_trials"] == "1" for r in totals))
        self.assertIn(root, (self.out / "REPORT.md").read_text(encoding="utf-8"))
        self.run_cli(archive, fail=True)

    def test_expected_root_and_sealed_inputs(self):
        batch = self.root / "retry"
        self.run_cli(batch, "--expect-root", "0" * 64, fail=True)
        copy = self.work / "copy"
        app.stage_batch(batch, copy)
        next((copy / "receipts").iterdir()).write_text("{}")
        self.run_cli(copy, fail=True)
        self.assertFalse(self.out.exists())
        self.out = batch / "new"
        self.run_cli(batch, fail=True)
        self.assertFalse(self.out.exists())

    def test_valid_seal_cannot_authorize_an_extra_attempt(self):
        import records23

        batch = self.work / "copy"
        app.stage_batch(self.root / "probe", batch)
        plan = records23.load(batch / "plan.json")
        first = next((batch / "receipts").glob("*.first.json"))
        extra = first.with_name(first.name.replace(".first.", ".retry."))
        extra.write_bytes(first.read_bytes())
        (batch / "manifest.json").unlink()
        seal = records23.check_seal(batch, plan, finish=True)
        self.run_cli(batch, "--expect-root", seal["root"], fail=True)
        self.assertFalse(self.out.exists())

    def test_published_zip_and_record_root_are_pinned_separately(self):
        path = self.work / "sample.zip"
        with ZipFile(path, "x") as z:
            z.writestr("queue.csv", "placeholder")
        pins = {"sample": ("0" * 64, sha256(path.read_bytes()).hexdigest())}
        with patch.dict(app.PUBLISHED, pins, clear=True):
            (self.work / "staged").mkdir()
            self.assertEqual(app.stage_published(self.work, self.work / "staged"), {"sample": "0" * 64})
            with ZipFile(path, "a") as z:
                z.writestr("REPORT.md", "repacked")
            (self.work / "changed").mkdir()
            with self.assertRaisesRegex(ValueError, "digest"):
                app.stage_published(self.work, self.work / "changed")

    def test_reject_untrusted_code_and_paths(self):
        archive = self.work / "bad.zip"
        for name in ("../plan.json", "grading27.py"):
            with ZipFile(archive, "w") as z:
                z.writestr(name, "unexpected")
            self.run_cli(archive, fail=True)
            self.assertFalse(self.out.exists())

    def test_public_totals(self):
        rows = read_rows(app.HERE / "R26-regrade.csv")
        self.assertEqual({r["batch"] for r in rows}, app.PUBLISHED.keys())
        self.assertEqual(len({(r["batch"], r["mode"], r["arm"]) for r in rows}), 26)
        self.assertFalse({"id", "model", "raw", "answer", "task"} & rows[0].keys())
        expected = dict(trials=564, first_sent=564, unknown_token_trials=0, r26_first=551, r27_first=551,
                        r26_complete=562, r26_review_scored=94, r27_review_scored=94,
                        r27_complete=562, retry=11, ast_limit=9, tokens=8997292, retry_tokens=178150,
                        ast_retry_tokens=145722, changed_first=0, changed_final=0,
                        r26_review_misses=2, r27_review_misses=2, r26_false_positives=1, r27_false_positives=1)
        for key, count in expected.items():
            self.assertEqual(sum(int(r[key]) for r in rows), count, key)


if __name__ == "__main__":
    unittest.main()
