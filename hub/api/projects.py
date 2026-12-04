from typing import Dict

from fastapi import APIRouter, Depends, Query

from hub.api.deps import get_project_service
from hub.schemas import (
    ClearLogResponse,
    DeleteResponse,
    ForceStopPreviewResponse,
    ForceStopRequest,
    ForceStopResponse,
    LogResponse,
    ProjectInput,
    ProjectListResponse,
    ProjectView,
    StopAllResponse,
)
from hub.services.project_service import ProjectService


router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=ProjectListResponse)
def list_projects(
    service: ProjectService = Depends(get_project_service),
) -> ProjectListResponse:
    return service.list_projects()


@router.post("", response_model=ProjectView, status_code=201)
def create_project(
    payload: ProjectInput,
    service: ProjectService = Depends(get_project_service),
) -> ProjectView:
    return service.create_project(payload)


@router.post("/stop-all", response_model=StopAllResponse)
def stop_all_projects(
    service: ProjectService = Depends(get_project_service),
) -> Dict:
    return service.stop_all()


@router.get("/{project_id}", response_model=ProjectView)
def get_project(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
) -> ProjectView:
    return service.get_project(project_id)


@router.put("/{project_id}", response_model=ProjectView)
def update_project(
    project_id: int,
    payload: ProjectInput,
    service: ProjectService = Depends(get_project_service),
) -> ProjectView:
    return service.update_project(project_id, payload)


@router.delete("/{project_id}", response_model=DeleteResponse)
def delete_project(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
) -> Dict:
    return service.delete_project(project_id)


@router.post("/{project_id}/start", response_model=ProjectView)
def start_project(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
) -> ProjectView:
    return service.start_project(project_id)


@router.post("/{project_id}/stop", response_model=ProjectView)
def stop_project(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
) -> ProjectView:
    return service.stop_project(project_id)


@router.post(
    "/{project_id}/force-stop/preview",
    response_model=ForceStopPreviewResponse,
)
def preview_force_stop(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
) -> ForceStopPreviewResponse:
    return service.preview_force_stop(project_id)


@router.post("/{project_id}/force-stop", response_model=ForceStopResponse)
def force_stop_project(
    project_id: int,
    payload: ForceStopRequest,
    service: ProjectService = Depends(get_project_service),
) -> ForceStopResponse:
    return service.force_stop(
        project_id,
        payload.force_token,
        payload.expected_pids,
    )


@router.get("/{project_id}/logs", response_model=LogResponse)
def get_logs(
    project_id: int,
    lines: int = Query(default=100, ge=1, le=5000),
    service: ProjectService = Depends(get_project_service),
) -> Dict:
    return service.get_logs(project_id, lines)


@router.delete("/{project_id}/logs", response_model=ClearLogResponse)
def clear_logs(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
) -> Dict:
    return service.clear_logs(project_id)
