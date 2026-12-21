import sqlite3

import pytest

from __APP_PKG__ import store


def test_fresh_database(isolated_db):
    store.migrate()
    with sqlite3.connect(isolated_db) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == len(store.MIGRATIONS)


def test_unknown_schema_refuses_start(isolated_db):
    with sqlite3.connect(isolated_db) as connection:
        connection.execute(f"PRAGMA user_version={len(store.MIGRATIONS) + 1}")
    with pytest.raises(RuntimeError, match="Unknown database schema"):
        store.migrate()


def test_rows_survive_repeat_migration(isolated_db):
    store.migrate()
    with sqlite3.connect(isolated_db) as connection:
        connection.execute("INSERT INTO items(title, created) VALUES (?, ?)", ("Example", "2026-10-12T00:00:00Z"))
    store.migrate()
    with sqlite3.connect(isolated_db) as connection:
        assert connection.execute("SELECT title, created FROM items").fetchall() == [("Example", "2026-10-12T00:00:00Z")]


def test_migrations_cannot_commit_the_runner_transaction(isolated_db, monkeypatch):
    def scripted(connection):
        connection.executescript("CREATE TABLE extra(id INTEGER);")

    monkeypatch.setattr(store, "MIGRATIONS", [store.migration_1, scripted])
    with pytest.raises(AttributeError):
        store.migrate()
    with sqlite3.connect(isolated_db) as connection:
        # Nothing of the failed run is kept: migration 1 rolled back with it.
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 0
        assert connection.execute("SELECT name FROM sqlite_schema WHERE name='items'").fetchone() is None
