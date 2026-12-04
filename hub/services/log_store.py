from __future__ import annotations

import os
import shutil
from pathlib import Path


class LogStore:
    def __init__(self, log_dir: Path) -> None:
        self.log_dir = log_dir
        self.log_dir.mkdir(parents=True, exist_ok=True)

    def migrate_legacy_logs(self, legacy_dir: Path) -> int:
        if not legacy_dir.exists() or legacy_dir.resolve() == self.log_dir.resolve():
            return 0

        copied = 0
        for source in legacy_dir.glob("project_*.log"):
            target = self.log_dir / source.name
            if target.exists():
                continue
            try:
                shutil.copy2(source, target)
                copied += 1
            except OSError:
                continue
        return copied

    def path_for(self, project_id: int) -> Path:
        return self.log_dir / f"project_{project_id}.log"

    def clear(self, project_id: int) -> None:
        path = self.path_for(project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb"):
            pass

    def append(self, project_id: int, text: str) -> None:
        path = self.path_for(project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as file_handle:
            file_handle.write(text)

    def delete(self, project_id: int) -> None:
        try:
            self.path_for(project_id).unlink(missing_ok=True)
        except OSError:
            pass

    def read_tail(
        self,
        project_id: int,
        max_lines: int,
        max_bytes: int = 1_500_000,
    ) -> str:
        path = self.path_for(project_id)
        if not path.exists():
            return ""

        try:
            with path.open("rb") as file_handle:
                file_handle.seek(0, os.SEEK_END)
                file_size = file_handle.tell()
                chunk_size = 8192
                data = b""
                position = file_size

                while position > 0 and len(data) < max_bytes:
                    read_size = min(chunk_size, position, max_bytes - len(data))
                    position -= read_size
                    file_handle.seek(position)
                    data = file_handle.read(read_size) + data
                    if data.count(b"\n") > max_lines:
                        break
        except OSError as exc:
            return f"[Project Hub] 读取日志失败：{exc}"

        text = data.decode("utf-8", errors="replace")
        return "\n".join(text.splitlines()[-max_lines:])
