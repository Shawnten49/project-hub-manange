from fastapi import Request

from hub.services.project_service import ProjectService


def get_project_service(request: Request) -> ProjectService:
    return request.app.state.project_service
