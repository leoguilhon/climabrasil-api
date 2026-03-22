from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.db.session import SessionLocal
from app.repositories.forecast_repository import ForecastRepository


def run_daily_forecast_cleanup_job() -> None:
    settings = get_settings()
    retention_days = settings.forecast_retention_days
    db: Session = SessionLocal()
    try:
        logger.info(
            "Iniciando limpeza de previsoes expiradas. retention_days=%s timezone=%s",
            retention_days,
            settings.ingestion_timezone,
        )
        deleted = ForecastRepository(db).delete_expired(retention_days=retention_days)
        db.commit()
        logger.info(
            "Limpeza de previsoes expiradas finalizada. registros_removidos=%s retention_days=%s",
            deleted,
            retention_days,
        )
    finally:
        db.close()
