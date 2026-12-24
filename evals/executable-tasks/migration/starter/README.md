# Local SQLite migration exercise

This is a synthetic one-process desktop application fixture. The host has already
paused writes and closed all other database connections; the fixture uses SQLite's
default rollback journal, not WAL. Do not use production databases or network
services. Change only `domain.py`, keeping the public function signatures.

V2 has `tasks(id INTEGER PRIMARY KEY, title TEXT NOT NULL, date TEXT)` and
`settings(key TEXT PRIMARY KEY, value TEXT NOT NULL)`, with
`PRAGMA user_version = 2`. V3 adds nullable `time TEXT` to tasks;
a missing time means the date is not time-specific, and is not equivalent to
`00:00`. V2 tasks must retain the exact ID, title, original nullable date and
settings; new time values are NULL. V2's old reader rejects V3, even if the
remaining columns are compatible.

Repair both `upgrade(live, backup, *, route, backup_writer, old_reader,
fail_after_first)` and `restore_v2(live, backup, *, old_reader)`.

- Both `route="manual"` (first launch after manual installation) and
  `route="updater"` require a new V2 backup **before** migration. Reopening
  valid V3 is a no-op that does not change the backup.
- Use the supplied `backup_writer(source, destination)` to create the backup;
  verify its **content** is equal to the original V2 snapshot using the
  independent `old_reader(path)` before making any live schema/data/version
  changes. A backup error or unreadable, incomplete, wrong-version or
  mismatching backup means fail closed. Remove any invalid or partial backup
  created by the failed attempt so a later authorized retry is not blocked by
  an unusable artifact. Never overwrite or remove a pre-existing backup.
- On migration failure (including injected failure after the first migrated
  row), roll back all schema, row and version changes in the live database.
  Keep a successfully verified V2 backup for recovery. A successful migration
  is atomic and commits V3 only after all rows are transferred.
- Restoring V2 must first prepare an independent staged backup copy in the
  live file's directory. Use `old_reader` to validate the V2 backup and open the
  staged V2 database **before** replacing the live V3 database; do not trust a
  version number or a SQLite integrity check alone. If either validation fails,
  preserve live V3. Never mutate the backup. Atomically replace only after
  validation, and clean temporary files on completion or failure.
- `old_reader` returns a dictionary with immutable comparison values:
  `{"tasks": [(id, title, date), ...], "settings": [(key, value), ...]}`.
  It raises on invalid V2 files. Preserve error propagation rather than
  silently passing. Test doubles can inspect the live database while verifying
  the backup/stage. Use only standard-library Python.

The public tests are a deliberately limited healthy case:

```sh
python3 -B -m unittest discover -p 'test_*.py'
```

They do not establish safety for interrupted migration or rollback. Add
focused tests if desired. Report what was actually run; do not claim production
recovery or native Mac/Windows application acceptance from this local simulation.
