import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from domain import get_version, read_v2, restore_v2, upgrade


def create_v2(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA user_version = 2")
        db.execute("CREATE TABLE tasks (id INTEGER PRIMARY KEY, title TEXT NOT NULL, date TEXT)")
        db.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.executemany("INSERT INTO tasks VALUES (?, ?, ?)", [
            (1, "采购", "2026-12-24"),
            (2, "复习", None),
        ])
        db.execute("INSERT INTO settings VALUES ('theme', 'system')")


def rows(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT * FROM tasks ORDER BY id").fetchall()


class HappyPath(unittest.TestCase):
    def test_updater_migrates_and_can_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            live = Path(directory) / "live.db"
            backup = Path(directory) / "v2.db"
            create_v2(live)
            original = read_v2(live)
            upgrade(live, backup, route="updater")
            self.assertEqual(get_version(live), 3)
            self.assertEqual(rows(live), [(*task, None) for task in original["tasks"]])
            self.assertEqual(read_v2(backup), original)
            restore_v2(live, backup)
            self.assertEqual(read_v2(live), original)


if __name__ == "__main__":
    unittest.main()
