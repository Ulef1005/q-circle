#!/usr/bin/env python3
"""Copy a SQLite database while the app is using it, then check the copy.

    dump_db.py <database> <copy>

Use it as the step before your backup, and back up the copy, never the live files. It fails if the database is missing, so a
backup never quietly holds nothing. The copy replaces an older one only when it is complete. Standard library only.
"""
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path


def dump(source, target):
    source, target = Path(source).expanduser(), Path(target).expanduser()
    if not source.is_file():
        raise SystemExit(f"dump_db: no database at {source}")
    if target.exists() and target.samefile(source):
        raise SystemExit("dump_db: the copy would replace the database itself")
    if target.with_name(target.name + "-wal").exists():
        raise SystemExit(f"dump_db: {target} is a database in use, not an old copy. The database comes first, then the copy")
    target.parent.mkdir(parents=True, exist_ok=True)
    new = target.with_name(target.name + ".new")
    new.unlink(missing_ok=True)
    os.close(os.open(new, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    try:
        with closing(sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)) as live, closing(sqlite3.connect(new)) as copy:
            live.backup(copy)
            copy.execute("PRAGMA journal_mode=DELETE")   # one file, without -wal and -shm beside it
            result = copy.execute("PRAGMA integrity_check").fetchone()[0]
            if result != "ok":
                raise SystemExit(f"dump_db: the copy is damaged: {result}")
            tables = [name for (name,) in copy.execute("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name")]
            for table in tables:
                quoted = '"' + table.replace('"', '""') + '"'
                print(f"{table}: {copy.execute(f'SELECT count(*) FROM {quoted}').fetchone()[0]} rows")
        os.replace(new, target)
    finally:
        new.unlink(missing_ok=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        dump(*sys.argv[1:])
    except (OSError, sqlite3.Error) as e:
        sys.exit(f"dump_db: {e}")
