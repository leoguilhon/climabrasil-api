from collections.abc import Callable
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.core.config import get_settings
from app.core.logging import logger


def create_scheduler(
    ingestion_job_callable: Callable[[], None],
    cleanup_job_callable: Callable[[], None] | None = None,
) -> BackgroundScheduler | None:
    settings = get_settings()
    if not settings.ingestion_enabled and not settings.forecast_cleanup_enabled:
        logger.info("Scheduler desabilitado por configuracao.")
        return None

    scheduler = BackgroundScheduler(timezone=ZoneInfo(settings.ingestion_timezone))
    if settings.ingestion_enabled:
        logger.info(
            "Scheduler de ingestao habilitado. job_id=%s horario=%02d:%02d timezone=%s dias_padrao=%s escopo=todos_municipios_ativos",
            "daily_forecast_ingestion",
            settings.ingestion_hour,
            settings.ingestion_minute,
            settings.ingestion_timezone,
            settings.ingestion_days_default,
        )
        scheduler.add_job(
            ingestion_job_callable,
            trigger=CronTrigger(hour=settings.ingestion_hour, minute=settings.ingestion_minute),
            id="daily_forecast_ingestion",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
    else:
        logger.info("Scheduler de ingestao desabilitado por configuracao.")

    if settings.forecast_cleanup_enabled and cleanup_job_callable is not None:
        logger.info(
            "Scheduler de limpeza habilitado. job_id=%s horario=%02d:%02d timezone=%s retention_days=%s",
            "daily_forecast_cleanup",
            settings.forecast_cleanup_hour,
            settings.forecast_cleanup_minute,
            settings.ingestion_timezone,
            settings.forecast_retention_days,
        )
        scheduler.add_job(
            cleanup_job_callable,
            trigger=CronTrigger(
                hour=settings.forecast_cleanup_hour,
                minute=settings.forecast_cleanup_minute,
            ),
            id="daily_forecast_cleanup",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
    elif settings.forecast_cleanup_enabled:
        logger.warning("Limpeza habilitada, mas nenhum job de cleanup foi informado ao scheduler.")
    return scheduler
