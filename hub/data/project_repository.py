from __future__ import annotations

import sqlite3
from typing import Any, Dict, List, Optional

from hub.data.database import Database
from hub.domain import ProjectRecord


class ProjectRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _to_record(row: sqlite3.Row) -> ProjectRecord:
        return ProjectRecord(
            id=int(row["id"]),
            name=row["name"],
            name_zh=row["name_zh"],
            description=row["description"],
            work_dir=row["work_dir"],
            start_cmd=row["start_cmd"],
            port=int(row["port"]),
            url=row["url"],
            github_url=row["github_url"],
            pid=int(row["pid"]) if row["pid"] is not None else None,
            auto_start=bool(row["auto_start"]),
            created_at=row["created_at"],
        )

    def list_all(self) -> List[ProjectRecord]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM projects ORDER BY id DESC"
            ).fetchall()
        return [self._to_record(row) for row in rows]

    def list_auto_start(self) -> List[ProjectRecord]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM projects WHERE auto_start = 1 ORDER BY id"
            ).fetchall()
        return [self._to_record(row) for row in rows]

    def list_with_pid(self) -> List[ProjectRecord]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM projects WHERE pid IS NOT NULL ORDER BY id"
            ).fetchall()
        return [self._to_record(row) for row in rows]

    def get(self, project_id: int) -> Optional[ProjectRecord]:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM projects WHERE id = ?",
                (project_id,),
            ).fetchone()
        return self._to_record(row) if row is not None else None

    def create(self, data: Dict[str, Any], created_at: str) -> ProjectRecord:
        with self.database.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO projects (
                    name, name_zh, description, work_dir, start_cmd,
                    port, url, github_url, pid, auto_start, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?)
                """,
                (
                    data["name"],
                    data["name_zh"],
                    data["description"],
                    data["work_dir"],
                    data["start_cmd"],
                    data["port"],
                    data["url"],
                    data["github_url"],
                    int(data["auto_start"]),
                    created_at,
                ),
            )
            project_id = int(cursor.lastrowid)
        record = self.get(project_id)
        if record is None:
            raise RuntimeError(f"创建项目后无法读取记录：{project_id}")
        return record

    def update(self, project_id: int, data: Dict[str, Any]) -> ProjectRecord:
        with self.database.connect() as connection:
            connection.execute(
                """
                UPDATE projects SET
                    name = ?,
                    name_zh = ?,
                    description = ?,
                    work_dir = ?,
                    start_cmd = ?,
                    port = ?,
                    url = ?,
                    github_url = ?,
                    auto_start = ?
                WHERE id = ?
                """,
                (
                    data["name"],
                    data["name_zh"],
                    data["description"],
                    data["work_dir"],
                    data["start_cmd"],
                    data["port"],
                    data["url"],
                    data["github_url"],
                    int(data["auto_start"]),
                    project_id,
                ),
            )
        record = self.get(project_id)
        if record is None:
            raise RuntimeError(f"更新项目后无法读取记录：{project_id}")
        return record

    def set_pid(self, project_id: int, pid: Optional[int]) -> None:
        with self.database.connect() as connection:
            connection.execute(
                "UPDATE projects SET pid = ? WHERE id = ?",
                (pid, project_id),
            )

    def delete(self, project_id: int) -> None:
        with self.database.connect() as connection:
            connection.execute("DELETE FROM projects WHERE id = ?", (project_id,))
