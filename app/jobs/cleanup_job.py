from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.db.session import SessionLocal
from app.repositories.forecast_repository import ForecastRepository
from app.repositories.scheduled_cleanup_history_repository import (
    ScheduledCleanupHistoryRepository,
)


def run_daily_forecast_cleanup_job() -> None:
    settings = get_settings()
    retention_days = settings.forecast_retention_days
    local_today = datetime.now(ZoneInfo(settings.ingestion_timezone)).date()
    db: Session = SessionLocal()
    try:
        repository = ForecastRepository(db)
        history_repository = ScheduledCleanupHistoryRepository(db)
        before_min_date, before_max_date = repository.get_date_bounds()
        expired_count = repository.count_expired(
            retention_days=retention_days,
            current_date=local_today,
        )
        cutoff_date = repository.get_cleanup_cutoff_date(
            retention_days=retention_days,
            current_date=local_today,
        )
        history = history_repository.create(
            retention_days=retention_days,
            cutoff_date=cutoff_date,
            registros_candidatos=expired_count,
            min_date_antes=before_min_date,
            max_date_antes=before_max_date,
        )
        db.commit()
        logger.info(
            "Iniciando limpeza de previsoes expiradas. retention_days=%s timezone=%s data_local=%s cutoff_date=%s min_date=%s max_date=%s candidatos=%s",
            retention_days,
            settings.ingestion_timezone,
            local_today,
            cutoff_date,
            before_min_date,
            before_max_date,
            expired_count,
        )
        if expired_count == 0:
            history_repository.finalize(
                history,
                operation_status="skipped",
                registros_removidos=0,
                skipped=True,
                min_date_depois=before_min_date,
                max_date_depois=before_max_date,
            )
            db.commit()
            logger.info(
                "Limpeza ignorada. Nenhuma previsao expirada encontrada. retention_days=%s cutoff_date=%s",
                retention_days,
                cutoff_date,
            )
            return

        deleted = repository.delete_expired(retention_days=retention_days)
        db.commit()
        after_min_date, after_max_date = repository.get_date_bounds()
        history_repository.finalize(
            history,
            operation_status="completed",
            registros_removidos=deleted,
            skipped=False,
            min_date_depois=after_min_date,
            max_date_depois=after_max_date,
        )
        db.commit()
        logger.info(
            "Limpeza de previsoes expiradas finalizada. registros_removidos=%s retention_days=%s cutoff_date=%s min_date_antes=%s max_date_antes=%s min_date_depois=%s max_date_depois=%s",
            deleted,
            retention_days,
            cutoff_date,
            before_min_date,
            before_max_date,
            after_min_date,
            after_max_date,
        )
    finally:
        db.close()
