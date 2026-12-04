from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class ProjectRecord:
    id: int
    name: str
    name_zh: str
    description: str
    work_dir: str
    start_cmd: str
    port: int
    url: str
    github_url: str
    pid: Optional[int]
    auto_start: bool
    created_at: str


@dataclass(frozen=True)
class RuntimeState:
    status: str
    pid_alive: bool
    port_listening: bool
    port_occupied: bool
    pid_reused: bool
    uptime_seconds: Optional[int]


@dataclass(frozen=True)
class PortOwnerSnapshot:
    pid: int
    name: str
    cwd: Optional[str]
    cmdline: str
    verified: bool
    reason: str
    create_time: float


@dataclass(frozen=True)
class ForceStopPlan:
    owners: Tuple[PortOwnerSnapshot, ...]
    tree_pids: Tuple[int, ...]
    can_force: bool
    reason: str
