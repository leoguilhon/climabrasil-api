from secrets import compare_digest

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.repositories.forecast_repository import ForecastRepository
from app.repositories.municipio_repository import MunicipioRepository
from app.services.forecast_service import ForecastService
from app.services.ingestion_service import IngestionService
from app.services.municipio_service import MunicipioService


def get_app_settings() -> Settings:
    return get_settings()


def get_municipio_service(db: Session = Depends(get_db)) -> MunicipioService:
    return MunicipioService(MunicipioRepository(db))


def get_forecast_service(db: Session = Depends(get_db)) -> ForecastService:
    return ForecastService(
        forecast_repository=ForecastRepository(db),
        municipio_repository=MunicipioRepository(db),
    )


def get_ingestion_service(db: Session = Depends(get_db)) -> IngestionService:
    return IngestionService(db)


def require_internal_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    settings: Settings = Depends(get_app_settings),
) -> None:
    if not settings.internal_api_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="INTERNAL_API_KEY nao configurada.",
        )
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Header X-API-Key ausente.",
        )
    if not compare_digest(x_api_key, settings.internal_api_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="X-API-Key invalida.",
        )
