from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.db.session import SessionLocal
from app.repositories.scheduled_forecast_run_history_repository import (
    ScheduledForecastRunHistoryRepository,
)
from app.services.ingestion_service import IngestionService


def run_daily_ingestion_job() -> None:
    settings = get_settings()
    days = settings.ingestion_days_default
    db: Session = SessionLocal()
    try:
        logger.info(
            "Iniciando job diario de ingestao nacional. dias=%s escopo=todos_municipios_ativos timezone=%s origem=scheduler",
            days,
            settings.ingestion_timezone,
        )
        result = IngestionService(db).execute(
            days=days,
            codigo_ibge=None,
            limit=None,
            uf=None,
        )
        history = ScheduledForecastRunHistoryRepository(db).upsert_from_run(result.run)
        db.commit()
        logger.info(
            "Job diario de ingestao nacional finalizado. run_id=%s history_id=%s dias=%s status=%s progresso=%.2f municipios_alvo=%s municipios=%s sucesso=%s falha=%s registros=%s erros=%s",
            result.run.id,
            history.id,
            days,
            result.run.status,
            result.run.progress_percent,
            result.run.total_municipios_alvo,
            result.municipios_processados,
            result.municipios_sucesso,
            result.municipios_falha,
            result.registros_salvos,
            len(result.erros),
        )
    finally:
        db.close()
