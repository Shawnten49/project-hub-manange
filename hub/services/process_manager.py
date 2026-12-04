from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import psutil

from hub.core.config import Settings
from hub.core.errors import HubConflictError, HubOperationError
from hub.domain import (
    ForceStopPlan,
    PortOwnerSnapshot,
    ProjectRecord,
    RuntimeState,
)
from hub.services.log_store import LogStore


def is_port_listening(port: int, timeout: float = 0.2) -> bool:
    targets = [("127.0.0.1", socket.AF_INET)]
    if socket.has_ipv6:
        targets.append(("::1", socket.AF_INET6))

    for host, family in targets:
        sock = None
        try:
            sock = socket.socket(family, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            if sock.connect_ex((host, port)) == 0:
                return True
        except (OSError, ValueError):
            continue
        finally:
            if sock is not None:
                sock.close()
    return False


def is_process_alive(pid: Optional[int]) -> bool:
    if not pid or pid <= 0:
        return False
    try:
        process = psutil.Process(pid)
        if not process.is_running():
            return False
        return process.status() != psutil.STATUS_ZOMBIE
    except (psutil.NoSuchProcess, psutil.AccessDenied, ValueError):
        return False


def process_started_in_directory(pid: int, work_dir: str) -> Optional[bool]:
    """Return False only when the process is demonstrably from another directory."""
    try:
        process = psutil.Process(pid)
        process_cwd = Path(process.cwd()).resolve()
        expected_dir = Path(work_dir).resolve()
        try:
            process_cwd.relative_to(expected_dir)
            return True
        except ValueError:
            return False
    except (psutil.NoSuchProcess, psutil.AccessDenied, OSError, RuntimeError):
        return None


def find_listening_pids(port: int) -> List[int]:
    """Find TCP listener PIDs with psutil, lsof and netstat fallbacks."""
    pids: Set[int] = set()

    try:
        for connection in psutil.net_connections(kind="inet"):
            if connection.status != psutil.CONN_LISTEN:
                continue
            if connection.laddr and connection.laddr.port == port and connection.pid:
                pids.add(int(connection.pid))
    except (psutil.AccessDenied, OSError):
        pass

    if pids:
        return sorted(pids)

    lsof_path = shutil.which("lsof")
    if lsof_path:
        try:
            completed = subprocess.run(
                [
                    lsof_path,
                    "-nP",
                    "-t",
                    f"-iTCP:{port}",
                    "-sTCP:LISTEN",
                ],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            for line in completed.stdout.splitlines():
                value = line.strip()
                if value.isdigit():
                    pids.add(int(value))
        except (OSError, subprocess.SubprocessError):
            pass

    if pids or os.name != "nt":
        return sorted(pids)

    netstat_path = shutil.which("netstat")
    if netstat_path:
        try:
            completed = subprocess.run(
                [netstat_path, "-ano"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            for line in completed.stdout.splitlines():
                fields = line.split()
                if len(fields) < 5 or fields[0].upper() != "TCP":
                    continue
                local_address = fields[1]
                state = fields[3].upper()
                if state != "LISTENING" or not local_address.endswith(f":{port}"):
                    continue
                if fields[-1].isdigit():
                    pids.add(int(fields[-1]))
        except (OSError, subprocess.SubprocessError):
            pass

    return sorted(pids)


def _path_is_within(path: str, directory: str) -> bool:
    try:
        Path(path).resolve().relative_to(Path(directory).resolve())
        return True
    except (OSError, RuntimeError, ValueError):
        return False


class ProcessManager:
    def __init__(self, settings: Settings, log_store: LogStore) -> None:
        self.settings = settings
        self.log_store = log_store

    def inspect(self, project: ProjectRecord) -> RuntimeState:
        pid_alive = is_process_alive(project.pid)
        pid_reused = False
        uptime_seconds: Optional[float] = None

        if pid_alive and project.pid:
            belongs = process_started_in_directory(project.pid, project.work_dir)
            if belongs is False:
                pid_reused = True
                pid_alive = False

        if pid_alive and project.pid:
            try:
                process = psutil.Process(project.pid)
                uptime_seconds = max(0.0, time.time() - process.create_time())
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                uptime_seconds = None

        port_listening = is_port_listening(project.port)
        if pid_alive and port_listening:
            status = "running"
        elif pid_alive:
            status = "starting"
        else:
            status = "stopped"

        return RuntimeState(
            status=status,
            pid_alive=pid_alive,
            port_listening=port_listening,
            port_occupied=port_listening,
            pid_reused=pid_reused,
            uptime_seconds=round(uptime_seconds) if uptime_seconds is not None else None,
        )

    def _snapshot_owner(self, project: ProjectRecord, pid: int) -> PortOwnerSnapshot:
        if pid == os.getpid():
            return PortOwnerSnapshot(
                pid=pid,
                name="Local Project Hub",
                cwd=str(Path.cwd()),
                cmdline="",
                verified=False,
                reason="该进程是 Local Project Hub 自身，禁止终止",
                create_time=0.0,
            )

        try:
            process = psutil.Process(pid)
            create_time = process.create_time()
            name = process.name()
            command = " ".join(process.cmdline())
        except psutil.NoSuchProcess:
            raise HubConflictError(f"端口监听进程 {pid} 已退出，请重新预览")
        except (psutil.AccessDenied, OSError):
            return PortOwnerSnapshot(
                pid=pid,
                name="unknown",
                cwd=None,
                cmdline="",
                verified=False,
                reason="无法读取进程信息或权限不足",
                create_time=0.0,
            )

        try:
            cwd = str(Path(process.cwd()).resolve())
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError, RuntimeError):
            cwd = None

        if cwd and _path_is_within(cwd, project.work_dir):
            verified = True
            reason = "进程工作目录属于当前项目"
        else:
            expected_path = str(Path(project.work_dir).resolve())
            command_matches = expected_path in command
            verified = command_matches
            reason = (
                "进程命令行包含当前项目目录"
                if command_matches
                else "进程工作目录不属于当前项目，拒绝终止"
            )

        return PortOwnerSnapshot(
            pid=pid,
            name=name,
            cwd=cwd,
            cmdline=command,
            verified=verified,
            reason=reason,
            create_time=create_time,
        )

    def preview_force_stop(self, project: ProjectRecord) -> ForceStopPlan:
        if not is_port_listening(project.port):
            return ForceStopPlan(
                owners=(),
                tree_pids=(),
                can_force=False,
                reason=f"端口 {project.port} 当前没有监听进程",
            )

        listener_pids = find_listening_pids(project.port)
        owners: List[PortOwnerSnapshot] = []
        for pid in listener_pids:
            try:
                owners.append(self._snapshot_owner(project, pid))
            except HubConflictError:
                continue

        if not owners:
            return ForceStopPlan(
                owners=(),
                tree_pids=(),
                can_force=False,
                reason="端口正在监听，但无法识别监听进程 PID",
            )

        tree_pids: Set[int] = set()
        for owner in owners:
            tree_pids.add(owner.pid)
            if not owner.verified or owner.pid == os.getpid():
                continue
            try:
                process = psutil.Process(owner.pid)
                tree_pids.update(
                    child.pid for child in process.children(recursive=True)
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        tree_pids.discard(os.getpid())
        if any(owner.pid == os.getpid() for owner in owners):
            reason = "端口由 Local Project Hub 自身监听，禁止强制关闭"
        elif not all(owner.verified for owner in owners):
            reason = "端口监听进程不完全属于当前项目，拒绝强制关闭"
        else:
            reason = ""

        can_force = bool(owners) and all(
            owner.verified and owner.pid != os.getpid() for owner in owners
        )
        return ForceStopPlan(
            owners=tuple(owners),
            tree_pids=tuple(sorted(tree_pids)),
            can_force=can_force,
            reason=reason,
        )

    def force_stop(
        self,
        project: ProjectRecord,
        expected_owner_times: Dict[int, float],
        expected_tree_pids: Set[int],
    ) -> Dict[str, Any]:
        plan = self.preview_force_stop(project)
        if not plan.can_force:
            raise HubConflictError(plan.reason or "当前端口占用无法安全强制关闭")

        current_owner_pids = {owner.pid for owner in plan.owners}
        if current_owner_pids != set(expected_owner_times):
            raise HubConflictError("端口监听进程已发生变化，请重新预览后操作")

        for owner in plan.owners:
            expected_time = expected_owner_times.get(owner.pid)
            if expected_time is None or abs(owner.create_time - expected_time) > 0.01:
                raise HubConflictError("监听进程 PID 已被复用，请重新预览后操作")
            if owner.pid not in expected_tree_pids:
                raise HubConflictError("监听进程不在预览确认列表中，请重新预览")

        tree_pids: Set[int] = set(expected_tree_pids)
        tree_pids.update(plan.tree_pids)
        tree_pids.discard(os.getpid())
        if os.getpid() in expected_tree_pids:
            raise HubConflictError("禁止终止 Local Project Hub 自身")

        processes: List[psutil.Process] = []
        for pid in tree_pids:
            try:
                process = psutil.Process(pid)
                if process.is_running() and process.status() != psutil.STATUS_ZOMBIE:
                    processes.append(process)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        if not processes:
            raise HubConflictError("监听进程已经退出，请重新刷新项目状态")

        tree_pid_set = {process.pid for process in processes}

        def depth(process: psutil.Process) -> int:
            value = 0
            current = process
            while value < 64:
                try:
                    parent_pid = current.ppid()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    break
                if parent_pid not in tree_pid_set:
                    break
                value += 1
                try:
                    current = psutil.Process(parent_pid)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    break
            return value

        processes.sort(key=depth, reverse=True)
        attempted_pids = {process.pid for process in processes}
        for process in processes:
            try:
                process.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        _, alive = psutil.wait_procs(
            processes,
            timeout=self.settings.stop_wait_seconds,
        )
        for process in alive:
            try:
                process.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        _, survivors = psutil.wait_procs(alive, timeout=3.0)
        if survivors:
            survivor_pids = []
            for process in survivors:
                try:
                    survivor_pids.append(str(process.pid))
                except psutil.Error:
                    survivor_pids.append("unknown")
            raise HubOperationError(
                "部分监听进程无法终止：" + ", ".join(survivor_pids)
            )

        port_released = self._wait_for_port(
            project.port,
            False,
            self.settings.port_wait_seconds,
        )
        remaining = find_listening_pids(project.port)
        return {
            "killed_pids": sorted(attempted_pids),
            "port_released": port_released,
            "remaining_listeners": remaining,
        }

    def start(self, project: ProjectRecord) -> int:
        work_dir = Path(project.work_dir)
        if not work_dir.exists():
            raise HubOperationError(f"工作目录不存在：{work_dir}")
        if not work_dir.is_dir():
            raise HubOperationError(f"工作目录不是文件夹：{work_dir}")

        log_path = self.log_store.path_for(project.id)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        header = (
            f"\n[{time.strftime('%Y-%m-%dT%H:%M:%S%z')}] "
            f"[Project Hub] 启动项目：{project.name}\n"
            f"[Project Hub] 工作目录：{work_dir}\n"
            f"[Project Hub] 启动命令：{project.start_cmd}\n"
            f"{'-' * 72}\n"
        ).encode("utf-8")

        creationflags = 0
        start_new_session = False
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            creationflags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
        else:
            start_new_session = True

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"

        process: Optional[subprocess.Popen[Any]] = None
        try:
            with log_path.open("ab", buffering=0) as log_file:
                log_file.write(header)
                process = subprocess.Popen(
                    project.start_cmd,
                    cwd=str(work_dir),
                    shell=True,
                    stdin=subprocess.DEVNULL,
                    stdout=log_file,
                    stderr=subprocess.STDOUT,
                    env=env,
                    creationflags=creationflags,
                    start_new_session=start_new_session,
                    close_fds=True,
                )
        except OSError as exc:
            raise HubOperationError(f"创建项目进程失败：{exc}") from exc

        if process is None:
            raise HubOperationError("项目进程启动失败")

        deadline = time.monotonic() + self.settings.startup_grace_seconds
        while time.monotonic() < deadline:
            if is_port_listening(project.port):
                break
            if process.poll() is not None:
                break
            time.sleep(0.1)

        if process.poll() is not None and not is_port_listening(project.port):
            exit_code = process.returncode
            tail = self.log_store.read_tail(project.id, 30)
            detail = f"项目进程启动后立即退出（退出码 {exit_code}）。"
            if tail:
                detail += f"\n\n最近日志：\n{tail}"
            raise HubOperationError(detail)

        return process.pid

    def stop(self, project: ProjectRecord, pid: int) -> None:
        if not is_process_alive(pid):
            return

        try:
            parent = psutil.Process(pid)
            descendants = parent.children(recursive=True)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return

        # Children first prevents a reloader from replacing a worker while we stop it.
        targets: List[psutil.Process] = list(reversed(descendants)) + [parent]
        for process in targets:
            try:
                process.terminate()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        _, alive = psutil.wait_procs(targets, timeout=self.settings.stop_wait_seconds)
        for process in alive:
            try:
                process.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        _, survivors = psutil.wait_procs(alive, timeout=3.0)
        if survivors:
            survivor_pids = []
            for process in survivors:
                try:
                    survivor_pids.append(str(process.pid))
                except psutil.Error:
                    survivor_pids.append("unknown")
            raise HubOperationError(
                "部分进程无法终止：" + ", ".join(survivor_pids)
            )

        self._wait_for_port(project.port, False, self.settings.port_wait_seconds)

    @staticmethod
    def _wait_for_port(port: int, should_listen: bool, timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if is_port_listening(port) == should_listen:
                return True
            time.sleep(0.1)
        return is_port_listening(port) == should_listen
