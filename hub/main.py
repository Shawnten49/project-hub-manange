from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from hub import __version__
from hub.api.projects import router as projects_router
from hub.api.system import router as system_router
from hub.core.config import Settings
from hub.core.errors import HubError
from hub.data.database import Database, migrate_legacy_database
from hub.data.project_repository import ProjectRepository
from hub.services.log_store import LogStore
from hub.services.process_manager import ProcessManager
from hub.services.project_service import ProjectService


logger = logging.getLogger(__name__)


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    resolved_settings = settings or Settings.create(
        base_dir=Path(__file__).resolve().parents[1]
    )
    resolved_settings.ensure_directories()
    default_runtime_db = (resolved_settings.runtime_dir / "hub.db").resolve()
    if resolved_settings.db_path.resolve() == default_runtime_db:
        migrate_legacy_database(
            resolved_settings.legacy_db_path,
            resolved_settings.db_path,
        )

    database = Database(resolved_settings.db_path)
    database.initialize()
    repository = ProjectRepository(database)
    log_store = LogStore(resolved_settings.log_dir)
    default_runtime_logs = (resolved_settings.runtime_dir / "logs").resolve()
    if resolved_settings.log_dir.resolve() == default_runtime_logs:
        log_store.migrate_legacy_logs(resolved_settings.base_dir / "logs")
    process_manager = ProcessManager(resolved_settings, log_store)
    project_service = ProjectService(repository, process_manager, log_store)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        for result in project_service.auto_start_projects():
            if result.get("error"):
                logger.warning(
                    "Auto-start failed for %s: %s",
                    result.get("name"),
                    result["error"],
                )
        yield

    app = FastAPI(
        title="Local Project Hub",
        version=__version__,
        docs_url="/api/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings
    app.state.database = database
    app.state.project_repository = repository
    app.state.log_store = log_store
    app.state.process_manager = process_manager
    app.state.project_service = project_service

    @app.exception_handler(HubError)
    async def hub_error_handler(_, exc: HubError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": str(exc)},
        )

    app.include_router(system_router)
    app.include_router(projects_router)

    if resolved_settings.static_dir.exists():
        app.mount(
            "/static",
            StaticFiles(directory=str(resolved_settings.static_dir)),
            name="static",
        )

    @app.get("/", include_in_schema=False)
    @app.get("/index.html", include_in_schema=False)
    def dashboard() -> FileResponse:
        if not resolved_settings.index_path.exists():
            raise HTTPException(
                status_code=500,
                detail=f"找不到前端文件：{resolved_settings.index_path}",
            )
        return FileResponse(
            resolved_settings.index_path,
            media_type="text/html",
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        favicon_path = resolved_settings.static_dir / "favicon.svg"
        if favicon_path.exists():
            return FileResponse(
                favicon_path,
                media_type="image/svg+xml",
                headers={"Cache-Control": "public, max-age=86400"},
            )
        return Response(status_code=204)

    return app
