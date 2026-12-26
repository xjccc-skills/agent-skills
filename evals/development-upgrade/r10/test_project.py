"""Exercise the real CLI with frozen reference files and deliberately broken variants."""
from pathlib import Path
import tempfile
import unittest

from library10 import OWNERS, check, install, path, public, render
from score10 import score

FIX = {
    "hours": {"available": ":hour >= 9 AND :hour < 18"},
    "member": {"credits": ":credits", "priority": "CASE WHEN :staff=1 AND :credits>=2 THEN 1 ELSE 0 END"},
    "audit": dict(east="ok", west="unknown", north="bad", south="ok"),
    "restore": dict(condition=":complete=1 AND :revision>4", incoming=":draft", prior=":saved", fallback=1),
    "send": {"seconds": ":minutes * 60"},
    "read": {"minutes": ":seconds / 60"},
}


class Project(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "library"
        install(self.folder)

    def test_starters_fail_and_references_clear_both_suites(self):
        for task, owners in OWNERS.items():
            with self.subTest(task=task):
                self.assertNotEqual(score(self.folder, task), "111")
                self.assertFalse(all(r["passed"] for r in check(self.folder, public(task))))
                for owner in owners:
                    path(self.folder, owner).write_text(render(owner, FIX[owner]))
                self.assertTrue(all(r["passed"] for r in check(self.folder, public(task))))
                self.assertEqual(score(self.folder, task), "111")

    def test_compensating_errors_are_visible(self):
        path(self.folder, "read").write_text("SELECT :seconds AS minutes")
        self.assertEqual(score(self.folder, "T"), "001")

    def test_bad_shape_and_multiple_rows_are_not_results(self):
        for source in ["SELECT 1 AS wrong", "SELECT 1 AS available UNION ALL SELECT 0",
                       "SELECT '1' AS available", "SELECT 1 AS available; SELECT 2"]:
            path(self.folder, "hours").write_text(source)
            row, = check(self.folder, public("A")[:1])
            self.assertIn("error", row)
            self.assertFalse(row["passed"])

    def test_json_duplicate_is_rejected(self):
        path(self.folder, "audit").write_text('{"east":"bad","east":"ok","west":"ok","north":"ok","south":"ok"}')
        row, = check(self.folder, public("C")[:1])
        self.assertIn("duplicate", row["error"])
