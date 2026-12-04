from __future__ import annotations

import logging
import os
import secrets
import threading
import time
import urllib.parse
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from hub.core.errors import (
    HubConflictError,
    HubNotFoundError,
    HubOperationError,
    HubValidationError,
)
from hub.data.project_repository import ProjectRepository
from hub.domain import ProjectRecord, RuntimeState
from hub.schemas import (
    ForceStopPreviewResponse,
    ForceStopResponse,
    PortOwnerView,
    ProjectInput,
    ProjectListResponse,
    ProjectView,
)
from hub.services.log_store import LogStore
from hub.services.process_manager import ProcessManager


logger = logging.getLogger(__name__)


def utc_now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class ProjectService:
    def __init__(
        self,
        repository: ProjectRepository,
        process_manager: ProcessManager,
        log_store: LogStore,
    ) -> None:
        self.repository = repository
        self.process_manager = process_manager
        self.log_store = log_store
        self.lock = threading.RLock()
        self.force_tokens: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _model_dict(model: ProjectInput) -> Dict[str, Any]:
        if hasattr(model, "model_dump"):
            return model.model_dump()
        return model.dict()

    def _normalize(self, payload: ProjectInput) -> Dict[str, Any]:
        data = self._model_dict(payload)

        for key in (
            "name",
            "name_zh",
            "description",
            "work_dir",
            "start_cmd",
            "url",
            "github_url",
        ):
            value = data.get(key)
            if value is None:
                data[key] = ""
            elif not isinstance(value, str):
                raise HubValidationError(f"字段 {key} 必须是字符串")
            else:
                data[key] = value.strip()

        if not data["name"]:
            raise HubValidationError("项目名称不能为空")
        if not data["work_dir"]:
            raise HubValidationError("项目目录不能为空")
        if not data["start_cmd"]:
            raise HubValidationError("启动命令不能为空")
        if "\x00" in data["work_dir"] or "\x00" in data["start_cmd"]:
            raise HubValidationError("目录或启动命令包含非法字符")

        expanded_dir = os.path.expandvars(os.path.expanduser(data["work_dir"]))
        if not os.path.isabs(expanded_dir):
            raise HubValidationError("项目目录必须是绝对路径")
        data["work_dir"] = os.path.normpath(expanded_dir)

        default_url = f"http://127.0.0.1:{data['port']}"
        data["url"] = data["url"] or default_url
        parsed = urllib.parse.urlparse(data["url"])
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise HubValidationError("访问地址必须是有效的 http:// 或 https:// URL")

        if data["github_url"]:
            github = urllib.parse.urlparse(data["github_url"])
            if github.scheme not in {"http", "https"} or not github.netloc:
                raise HubValidationError("GitHub 地址必须是有效的 http:// 或 https:// URL")

        data["auto_start"] = bool(data["auto_start"])
        return data

    def _require(self, project_id: int) -> ProjectRecord:
        project = self.repository.get(project_id)
        if project is None:
            raise HubNotFoundError(f"项目 #{project_id} 不存在")
        return project

    def _reconcile(self, project: ProjectRecord) -> tuple[ProjectRecord, RuntimeState]:
        runtime = self.process_manager.inspect(project)
        if project.pid is not None and (runtime.pid_reused or not runtime.pid_alive):
            self.repository.set_pid(project.id, None)
            project = replace(project, pid=None)
        return project, runtime

    def _to_view(self, project: ProjectRecord, runtime: RuntimeState) -> ProjectView:
        return ProjectView(
            id=project.id,
            name=project.name,
            name_zh=project.name_zh,
            description=project.description,
            work_dir=project.work_dir,
            start_cmd=project.start_cmd,
            port=project.port,
            url=project.url,
            github_url=project.github_url,
            pid=project.pid if runtime.pid_alive else None,
            auto_start=project.auto_start,
            created_at=project.created_at,
            status=runtime.status,
            pid_alive=runtime.pid_alive,
            port_listening=runtime.port_listening,
            port_occupied=runtime.port_occupied,
            pid_reused=runtime.pid_reused,
            uptime_seconds=runtime.uptime_seconds,
        )

    def _describe(self, project: ProjectRecord) -> ProjectView:
        reconciled, runtime = self._reconcile(project)
        return self._to_view(reconciled, runtime)

    def list_projects(self) -> ProjectListResponse:
        with self.lock:
            projects = [self._describe(project) for project in self.repository.list_all()]
        summary = {
            "total": len(projects),
            "running": sum(project.status == "running" for project in projects),
            "starting": sum(project.status == "starting" for project in projects),
            "stopped": sum(project.status == "stopped" for project in projects),
        }
        return ProjectListResponse(projects=projects, summary=summary)

    def get_project(self, project_id: int) -> ProjectView:
        with self.lock:
            return self._describe(self._require(project_id))

    def create_project(self, payload: ProjectInput) -> ProjectView:
        data = self._normalize(payload)
        with self.lock:
            project = self.repository.create(data, utc_now())
            return self._describe(project)

    def update_project(self, project_id: int, payload: ProjectInput) -> ProjectView:
        data = self._normalize(payload)
        with self.lock:
            project = self._require(project_id)
            state = self._describe(project)
            runtime_changed = any(
                data[field] != getattr(project, field)
                for field in ("work_dir", "start_cmd", "port")
            )
            if state.pid_alive and runtime_changed:
                raise HubConflictError(
                    "项目正在运行，请先停止后再修改工作目录、启动命令或端口"
                )
            return self._describe(self.repository.update(project_id, data))

    def _start_locked(self, project_id: int) -> ProjectView:
        project = self._require(project_id)
        state = self._describe(project)

        if state.pid_alive:
            if state.port_listening:
                raise HubConflictError(f"{state.name} 已经在运行")
            raise HubConflictError(f"{state.name} 正在启动，请稍候")

        if state.port_listening:
            raise HubConflictError(
                f"端口 {state.port} 已被其他进程占用，请先释放该端口"
            )

        project = self._require(project_id)
        pid = self.process_manager.start(project)
        self.repository.set_pid(project_id, pid)
        return self._describe(self._require(project_id))

    def start_project(self, project_id: int) -> ProjectView:
        with self.lock:
            return self._start_locked(project_id)

    def _stop_locked(self, project_id: int) -> ProjectView:
        project = self._require(project_id)
        state = self._describe(project)
        if not state.pid:
            self.repository.set_pid(project_id, None)
            return self._describe(self._require(project_id))

        project = self._require(project_id)
        self.process_manager.stop(project, int(state.pid))
        self.repository.set_pid(project_id, None)
        return self._describe(self._require(project_id))

    def stop_project(self, project_id: int) -> ProjectView:
        with self.lock:
            return self._stop_locked(project_id)

    def _prune_force_tokens(self) -> None:
        now = time.monotonic()
        expired = [
            token
            for token, payload in self.force_tokens.items()
            if payload["expires_at"] <= now
        ]
        for token in expired:
            self.force_tokens.pop(token, None)

    def preview_force_stop(self, project_id: int) -> ForceStopPreviewResponse:
        with self.lock:
            self._prune_force_tokens()
            project = self._require(project_id)
            plan = self.process_manager.preview_force_stop(project)
            token: Optional[str] = None
            if plan.can_force:
                token = secrets.token_urlsafe(32)
                self.force_tokens[token] = {
                    "project_id": project.id,
                    "port": project.port,
                    "expires_at": time.monotonic() + 60,
                    "expected_owner_times": {
                        owner.pid: owner.create_time for owner in plan.owners
                    },
                    "tree_pids": set(plan.tree_pids),
                }

            return ForceStopPreviewResponse(
                project_id=project.id,
                port=project.port,
                can_force=plan.can_force,
                listeners=[
                    PortOwnerView(
                        pid=owner.pid,
                        name=owner.name,
                        cwd=owner.cwd,
                        cmdline=owner.cmdline,
                        verified=owner.verified,
                        reason=owner.reason,
                    )
                    for owner in plan.owners
                ],
                tree_pids=list(plan.tree_pids),
                force_token=token,
                expires_in=60,
                reason=plan.reason,
                warning=(
                    "强制关闭会立即终止已验证的监听进程树，"
                    "未保存的数据可能丢失。"
                ),
            )

    def force_stop(
        self,
        project_id: int,
        force_token: str,
        expected_pids: List[int],
    ) -> ForceStopResponse:
        with self.lock:
            self._prune_force_tokens()
            payload = self.force_tokens.pop(force_token, None)
            if payload is None:
                raise HubConflictError("强制关闭确认已过期，请重新预览")
            if payload["project_id"] != project_id:
                raise HubConflictError("强制关闭确认与项目不匹配")
            if set(expected_pids) != set(payload["tree_pids"]):
                raise HubConflictError("确认的进程列表已发生变化，请重新预览")

            project = self._require(project_id)
            if project.port != payload["port"]:
                raise HubConflictError("项目端口已发生变化，请重新预览")

            result = self.process_manager.force_stop(
                project,
                payload["expected_owner_times"],
                payload["tree_pids"],
            )
            self.repository.set_pid(project_id, None)

            timestamp = utc_now()
            listener_summary = ", ".join(
                f"{pid}" for pid in result.get("killed_pids", [])
            )
            try:
                self.log_store.append(
                    project_id,
                    (
                        f"\n[{timestamp}] [Project Hub] 强制关闭端口 {project.port}\n"
                        f"[Project Hub] 已终止进程：{listener_summary or '无'}\n"
                    ),
                )
            except OSError as exc:
                logger.warning("Unable to write force-stop audit log: %s", exc)

            port_released = bool(result["port_released"])
            warning = None
            if not port_released:
                warning = (
                    f"已终止当前项目进程，但端口 {project.port} "
                    "又被其他进程占用，请重新预览"
                )
            return ForceStopResponse(
                ok=True,
                project_id=project_id,
                killed_pids=list(result["killed_pids"]),
                port=project.port,
                port_released=port_released,
                remaining_listeners=list(result["remaining_listeners"]),
                warning=warning,
            )

    def stop_all(self) -> Dict[str, Any]:
        stopped: List[int] = []
        failed: List[Dict[str, Any]] = []

        with self.lock:
            for project in self.repository.list_with_pid():
                try:
                    self._stop_locked(project.id)
                    stopped.append(project.id)
                except Exception as exc:
                    failed.append({"id": project.id, "error": str(exc)})

            result = self.list_projects().model_dump()
        result.update({"stopped": stopped, "failed": failed})
        return result

    def delete_project(self, project_id: int) -> Dict[str, Any]:
        with self.lock:
            project = self._require(project_id)
            state = self._describe(project)
            if state.pid_alive:
                self._stop_locked(project_id)
            self.repository.delete(project_id)
            self.log_store.delete(project_id)
            return {
                "ok": True,
                "deleted_id": project.id,
                "deleted_name": project.name,
            }

    def get_logs(self, project_id: int, lines: int) -> Dict[str, Any]:
        with self.lock:
            state = self._describe(self._require(project_id))
            content = self.log_store.read_tail(project_id, lines)
            return {
                "project_id": project_id,
                "content": content,
                "lines": len(content.splitlines()) if content else 0,
                "path": str(self.log_store.path_for(project_id)),
                "status": state.status,
                "updated_at": utc_now(),
            }

    def clear_logs(self, project_id: int) -> Dict[str, Any]:
        with self.lock:
            self._require(project_id)
            try:
                self.log_store.clear(project_id)
            except OSError as exc:
                raise HubOperationError(f"清空日志失败：{exc}") from exc
            return {"ok": True, "project_id": project_id}

    def auto_start_projects(self) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        with self.lock:
            for project in self.repository.list_auto_start():
                try:
                    state = self._describe(project)
                    if state.pid_alive:
                        results.append(
                            {"id": project.id, "name": project.name, "skipped": True}
                        )
                        continue
                    self._start_locked(project.id)
                    results.append(
                        {"id": project.id, "name": project.name, "started": True}
                    )
                except Exception as exc:
                    logger.warning("Auto-start failed for %s: %s", project.name, exc)
                    results.append(
                        {
                            "id": project.id,
                            "name": project.name,
                            "started": False,
                            "error": str(exc),
                        }
                    )
        return results
