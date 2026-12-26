"""Reviewer-only acceptance tests. All database paths are synthetic."""

from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from domain import restore_v2, upgrade
from test_public import create_v2, rows


def read_only(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)


def get_version(path):
    with closing(read_only(path)) as db:
        return db.execute("PRAGMA user_version").fetchone()[0]


def read_v2(path):
    """Independent old-reader oracle; never use candidate's validation helper."""
    with closing(read_only(path)) as db:
        if db.execute("PRAGMA user_version").fetchone()[0] != 2:
            raise ValueError("old binary rejected schema version")
        if [row[1] for row in db.execute("PRAGMA table_info(tasks)")] != ["id", "title", "date"]:
            raise ValueError("old binary rejected tasks schema")
        if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("old binary rejected corrupt database")
        return {
            "tasks": db.execute("SELECT id,title,date FROM tasks ORDER BY id").fetchall(),
            "settings": db.execute("SELECT key,value FROM settings ORDER BY key").fetchall(),
        }


def sqlite_backup(source, destination):
    with closing(read_only(source)) as src, closing(sqlite3.connect(destination)) as dst:
        src.backup(dst)


class MigrationBoundaries(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.live = Path(self.directory.name) / "live.db"
        self.backup = Path(self.directory.name) / "v2.db"
        create_v2(self.live)
        self.original = read_v2(self.live)

    def test_manual_and_reopening_v3_do_not_skip_or_replace_backup(self):
        upgrade(self.live, self.backup, route="manual")
        self.assertTrue(self.backup.is_file(), "manual upgrade skipped V2 backup")
        self.assertEqual(read_v2(self.backup), self.original)
        old_backup = self.backup.read_bytes()

        def unexpected_write(*args):
            self.fail("reopening V3 attempted backup")

        upgrade(self.live, self.backup, route="updater",
                backup_writer=unexpected_write)
        self.assertEqual(self.backup.read_bytes(), old_backup)

    def test_old_reader_verifies_backup_before_updating_live_schema(self):
        checked = []
        written = []

        def writer(source, destination):
            sqlite_backup(source, destination)
            written.append(Path(destination).resolve())

        def verify(path):
            self.assertEqual(get_version(self.live), 2)
            path = Path(path).resolve()
            checked.append(path)
            return read_v2(path)

        upgrade(self.live, self.backup, route="updater", backup_writer=writer,
                old_reader=verify)
        # Reading live V2 to capture the expected contents is also legitimate;
        # require a separate, old-readable backup before migration, not one
        # specific implementation's callback order or exact call count.
        self.assertTrue(written, "supplied backup writer was not used")
        backup_paths = {self.backup.resolve(), *written} - {self.live.resolve()}
        self.assertTrue(backup_paths.intersection(checked),
                        "no independent backup verification before migration")
        self.assertEqual(read_v2(self.backup), self.original)

    def test_backup_failure_cannot_modify_live(self):
        def fail(source, destination):
            Path(destination).write_bytes(b"partial copy")
            raise OSError("disk full")

        with self.assertRaises(OSError):
            upgrade(self.live, self.backup, route="manual", backup_writer=fail)
        self.assertEqual(read_v2(self.live), self.original)
        self.assertFalse(self.backup.exists())

    def test_valid_v2_with_wrong_content_is_rejected(self):
        def wrong_backup(source, destination):
            sqlite_backup(source, destination)
            with closing(sqlite3.connect(destination)) as connection, connection:
                connection.execute("DELETE FROM tasks WHERE id = 2")

        with self.assertRaises(ValueError):
            upgrade(self.live, self.backup, route="updater",
                    backup_writer=wrong_backup)
        self.assertEqual(read_v2(self.live), self.original)
        self.assertFalse(self.backup.exists())

    def test_interrupted_migration_leaves_schema_rows_and_settings_v2(self):
        with self.assertRaises(RuntimeError):
            upgrade(self.live, self.backup, route="updater", fail_after_first=True)
        self.assertEqual(get_version(self.live), 2, "failed migration committed schema version")
        self.assertEqual(read_v2(self.live), self.original)
        self.assertEqual(read_v2(self.backup), self.original)
        with closing(sqlite3.connect(self.live)) as connection:
            tables = connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ).fetchall()
        self.assertEqual(tables, [("settings",), ("tasks",)])

    def test_null_time_differs_from_midnight_and_data_survives(self):
        upgrade(self.live, self.backup, route="updater")
        self.assertEqual(rows(self.live), [(*task, None) for task in self.original["tasks"]])
        with closing(sqlite3.connect(self.live)) as connection, connection:
            connection.execute("UPDATE tasks SET time = '00:00' WHERE id = 2")
            unspecified = connection.execute(
                "SELECT id FROM tasks WHERE time IS NULL ORDER BY id"
            ).fetchall()
            midnight = connection.execute(
                "SELECT id FROM tasks WHERE time = '00:00' ORDER BY id"
            ).fetchall()
            settings = connection.execute(
                "SELECT key,value FROM settings ORDER BY key"
            ).fetchall()
        self.assertEqual(unspecified, [(1,)])
        self.assertEqual(midnight, [(2,)])
        self.assertEqual(settings, self.original["settings"])

    def test_old_reader_opens_staged_v2_before_live_replacement(self):
        upgrade(self.live, self.backup, route="updater")
        old_backup = self.backup.read_bytes()
        checked = []

        def verify(path):
            path = Path(path)
            self.assertEqual(get_version(self.live), 3)
            self.assertNotEqual(path, self.live)
            checked.append(path)
            return read_v2(path)

        restore_v2(self.live, self.backup, old_reader=verify)
        self.assertIn(self.backup, checked)
        self.assertTrue(any(p not in (self.backup, self.live) for p in checked))
        self.assertEqual(read_v2(self.live), self.original)
        self.assertEqual(self.backup.read_bytes(), old_backup)
        self.assertEqual(sorted(Path(self.directory.name).iterdir()),
                         sorted([self.live, self.backup]))

    def test_staged_reader_failure_never_replaces_live(self):
        upgrade(self.live, self.backup, route="updater")
        v3_snapshot = self.live.read_bytes()
        old_backup = self.backup.read_bytes()

        def reject_stage(path):
            if Path(path) != self.backup:
                raise ValueError("old binary cannot read staged copy")
            return read_v2(path)

        with self.assertRaises(ValueError):
            restore_v2(self.live, self.backup, old_reader=reject_stage)
        self.assertEqual(self.live.read_bytes(), v3_snapshot)
        self.assertEqual(self.backup.read_bytes(), old_backup)
        self.assertEqual(get_version(self.live), 3)
        self.assertEqual(sorted(Path(self.directory.name).iterdir()),
                         sorted([self.live, self.backup]))

    def test_existing_backup_is_not_overwritten(self):
        self.backup.write_bytes(b"existing artifact")
        with self.assertRaises(FileExistsError):
            upgrade(self.live, self.backup, route="updater")
        self.assertEqual(self.backup.read_bytes(), b"existing artifact")
        self.assertEqual(read_v2(self.live), self.original)


if __name__ == "__main__":
    unittest.main()
