from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    base_dir: Path
    host: str
    port: int
    db_path: Path
    log_dir: Path
    static_dir: Path
    runtime_dir: Path
    startup_grace_seconds: float = 1.25
    stop_wait_seconds: float = 5.0
    port_wait_seconds: float = 3.0

    @classmethod
    def create(
        cls,
        *,
        base_dir: Path,
        host: str = "127.0.0.1",
        port: int = 9000,
        db_path: str | Path | None = None,
        log_dir: str | Path | None = None,
    ) -> "Settings":
        root = Path(base_dir).resolve()
        runtime_dir = root / "runtime"

        resolved_db = (
            Path(db_path).expanduser().resolve()
            if db_path
            else Path(os.getenv("PROJECT_HUB_DB", runtime_dir / "hub.db")).expanduser().resolve()
        )
        resolved_logs = (
            Path(log_dir).expanduser().resolve()
            if log_dir
            else Path(os.getenv("PROJECT_HUB_LOGS", runtime_dir / "logs")).expanduser().resolve()
        )

        return cls(
            base_dir=root,
            host=host,
            port=port,
            db_path=resolved_db,
            log_dir=resolved_logs,
            static_dir=root / "static",
            runtime_dir=runtime_dir,
        )

    @property
    def index_path(self) -> Path:
        return self.static_dir / "index.html"

    @property
    def legacy_db_path(self) -> Path:
        return self.base_dir / "hub_data.db"

    def ensure_directories(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
