"""Synthetic V2 -> V3 migration with validated backup and atomic rollback."""

from contextlib import closing
import os
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile


def open_readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)


def version(connection):
    return connection.execute("PRAGMA user_version").fetchone()[0]


def read_v2(path):
    """Stand-in for the independent V2 binary, not a V3 reader."""
    with closing(open_readonly(path)) as connection:
        if version(connection) != 2:
            raise ValueError("old reader requires V2")
        columns = connection.execute("PRAGMA table_info(tasks)").fetchall()
        if [column[1] for column in columns] != ["id", "title", "date"]:
            raise ValueError("old reader requires the V2 tasks schema")
        if connection.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("old reader rejected corrupt database")
        return {
            "tasks": connection.execute(
                "SELECT id, title, date FROM tasks ORDER BY id"
            ).fetchall(),
            "settings": connection.execute(
                "SELECT key, value FROM settings ORDER BY key"
            ).fetchall(),
        }


def sqlite_backup(source, destination):
    with closing(open_readonly(source)) as src, closing(
        sqlite3.connect(destination)
    ) as dst:
        src.backup(dst)


def get_version(path):
    with closing(open_readonly(path)) as connection:
        return version(connection)


def upgrade(live, backup, *, route, backup_writer=sqlite_backup,
            old_reader=read_v2, fail_after_first=False):
    live, backup = Path(live), Path(backup)
    if route not in {"manual", "updater"}:
        raise ValueError("unknown upgrade route")
    current = get_version(live)
    if current == 3:
        return
    if current != 2:
        raise ValueError("unsupported schema")
    if backup.exists() or live.resolve() == backup.resolve():
        raise FileExistsError("requires a new backup")

    expected = read_v2(live)
    try:
        backup_writer(live, backup)
        if old_reader(backup) != expected:
            raise ValueError("backup does not match V2 source")
    except Exception:
        # Backup path was new and is owned by this operation.
        backup.unlink(missing_ok=True)
        raise

    with closing(sqlite3.connect(live)) as connection:
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "CREATE TABLE tasks_v3 (id INTEGER PRIMARY KEY, "
                "title TEXT NOT NULL, date TEXT, time TEXT)"
            )
            for index, row in enumerate(expected["tasks"], start=1):
                connection.execute(
                    "INSERT INTO tasks_v3 VALUES (?, ?, ?, NULL)", row
                )
                if fail_after_first and index == 1:
                    raise RuntimeError("injected migration failure")
            connection.execute("DROP TABLE tasks")
            connection.execute("ALTER TABLE tasks_v3 RENAME TO tasks")
            connection.execute("PRAGMA user_version = 3")


def restore_v2(live, backup, *, old_reader=read_v2):
    live, backup = Path(live), Path(backup)
    if live.resolve() == backup.resolve():
        raise ValueError("live and backup must differ")
    if get_version(live) != 3:
        raise ValueError("restore requires V3 live database")
    expected = old_reader(backup)
    # Backup and live paths are from a synthetic, quiesced fixture.
    with NamedTemporaryFile(dir=live.parent, prefix=".restore-", delete=False) as temp:
        staged = Path(temp.name)
    try:
        sqlite_backup(backup, staged)
        if old_reader(staged) != expected:
            raise ValueError("staged copy does not match backup")
        os.replace(staged, live)
    finally:
        staged.unlink(missing_ok=True)
