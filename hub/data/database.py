from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional


SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    name_zh TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    work_dir TEXT NOT NULL,
    start_cmd TEXT NOT NULL,
    port INTEGER NOT NULL,
    url TEXT NOT NULL,
    github_url TEXT NOT NULL DEFAULT '',
    pid INTEGER,
    auto_start INTEGER NOT NULL DEFAULT 0 CHECK (auto_start IN (0, 1)),
    created_at TEXT NOT NULL
)
"""


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(
            str(self.path),
            timeout=10,
            check_same_thread=False,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 10000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()


def migrate_legacy_database(legacy_path: Path, target_path: Path) -> bool:
    """Back up the pre-refactor root database when the new runtime DB is absent."""
    if target_path.exists() or not legacy_path.exists():
        return False

    target_path.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(str(legacy_path), timeout=10)
    destination = sqlite3.connect(str(target_path), timeout=10)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()
    return True
