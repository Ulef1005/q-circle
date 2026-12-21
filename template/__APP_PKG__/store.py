"""One SQLite database; ordered, transactional schema migrations."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def database_path() -> Path:
    return Path(os.environ.get("APP_DB") or "~/.local/share/__APP_SLUG__/__APP_SLUG__.db").expanduser()


class MigrationConnection:
    """What a migration gets: statements inside the runner's BEGIN IMMEDIATE transaction.

    No executescript(): sqlite3 commits the open transaction before running a script, which would end the
    lock and make the remaining migrations non-atomic. Run one execute() per statement instead.
    """

    def __init__(self, connection: sqlite3.Connection):
        self.execute = connection.execute
        self.executemany = connection.executemany


def migration_1(connection: MigrationConnection) -> None:
    connection.execute(
        "CREATE TABLE items(id INTEGER PRIMARY KEY, title TEXT NOT NULL, created TEXT NOT NULL)"
    )


MIGRATIONS = [migration_1]


def migrate(path: Path | None = None) -> None:
    path = path or database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("PRAGMA journal_mode=WAL")
        # Serialize schema checks and upgrades across simultaneous starts.
        connection.execute("BEGIN IMMEDIATE")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise RuntimeError(f"Unknown database schema version {version}; latest is {len(MIGRATIONS)}")
        for number, migration in enumerate(MIGRATIONS, start=1):
            if number > version:
                migration(MigrationConnection(connection))
                connection.execute(f"PRAGMA user_version={number}")


def health() -> int:
    with closing(sqlite3.connect(database_path())) as connection:
        return connection.execute("SELECT COUNT(*) FROM items").fetchone()[0]
