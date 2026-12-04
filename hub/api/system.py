from datetime import datetime

from fastapi import APIRouter

from hub import __version__
from hub.schemas import HealthResponse


router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        ok=True,
        service="local-project-hub",
        version=__version__,
        time=datetime.now().astimezone().isoformat(timespec="seconds"),
    )
