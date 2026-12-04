from typing import List, Literal, Optional

from pydantic import BaseModel, Field


ProjectStatus = Literal["running", "starting", "stopped"]


class ProjectInput(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    name_zh: str = Field(default="", max_length=100)
    description: str = Field(default="", max_length=600)
    work_dir: str = Field(..., min_length=1, max_length=4096)
    start_cmd: str = Field(..., min_length=1, max_length=6000)
    port: int = Field(..., ge=1, le=65535)
    url: Optional[str] = Field(default=None, max_length=4096)
    github_url: str = Field(default="", max_length=4096)
    auto_start: bool = False


class ProjectView(BaseModel):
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
    status: ProjectStatus
    pid_alive: bool
    port_listening: bool
    port_occupied: bool
    pid_reused: bool
    uptime_seconds: Optional[int]


class ProjectSummary(BaseModel):
    total: int
    running: int
    starting: int
    stopped: int


class ProjectListResponse(BaseModel):
    projects: List[ProjectView]
    summary: ProjectSummary


class StopAllResponse(ProjectListResponse):
    stopped: List[int]
    failed: List[dict]


class LogResponse(BaseModel):
    project_id: int
    content: str
    lines: int
    path: str
    status: ProjectStatus
    updated_at: str


class DeleteResponse(BaseModel):
    ok: bool
    deleted_id: int
    deleted_name: str


class ClearLogResponse(BaseModel):
    ok: bool
    project_id: int


class PortOwnerView(BaseModel):
    pid: int
    name: str
    cwd: Optional[str]
    cmdline: str
    verified: bool
    reason: str


class ForceStopPreviewResponse(BaseModel):
    project_id: int
    port: int
    can_force: bool
    listeners: List[PortOwnerView]
    tree_pids: List[int]
    force_token: Optional[str]
    expires_in: int
    reason: str
    warning: str


class ForceStopRequest(BaseModel):
    force_token: str = Field(..., min_length=8, max_length=256)
    expected_pids: List[int] = Field(..., min_length=1)


class ForceStopResponse(BaseModel):
    ok: bool
    project_id: int
    killed_pids: List[int]
    port: int
    port_released: bool
    remaining_listeners: List[int]
    warning: Optional[str] = None


class HealthResponse(BaseModel):
    ok: bool
    service: str
    version: str
    time: str
