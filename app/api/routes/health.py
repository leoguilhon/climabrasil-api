from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.common import HealthResponse

router = APIRouter(tags=["Saude"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Verifica a saude da API",
    description="Endpoint simples para monitoramento e validacao de disponibilidade da ClimaBrasil API.",
)
def healthcheck() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
    )
