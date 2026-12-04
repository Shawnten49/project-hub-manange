import sqlite3
from pathlib import Path

from hub.data.database import migrate_legacy_database
from hub.services.log_store import LogStore


def test_legacy_database_and_logs_are_migrated(tmp_path: Path):
    legacy_db = tmp_path / "legacy.db"
    target_db = tmp_path / "runtime" / "hub.db"
    with sqlite3.connect(legacy_db) as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("CREATE TABLE projects (id INTEGER PRIMARY KEY, name TEXT)")
        connection.execute("INSERT INTO projects (name) VALUES ('legacy')")
        connection.commit()
        assert migrate_legacy_database(legacy_db, target_db)

    with sqlite3.connect(target_db) as connection:
        assert connection.execute("SELECT name FROM projects").fetchone() == ("legacy",)

    legacy_logs = tmp_path / "logs"
    legacy_logs.mkdir()
    (legacy_logs / "project_1.log").write_text("legacy log", encoding="utf-8")
    target_logs = tmp_path / "runtime" / "logs"
    log_store = LogStore(target_logs)
    assert log_store.migrate_legacy_logs(legacy_logs) == 1
    assert (target_logs / "project_1.log").read_text(encoding="utf-8") == "legacy log"
