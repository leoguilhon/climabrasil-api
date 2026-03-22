from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.forecast_run import ForecastRun
from app.models.scheduled_forecast_run_history import ScheduledForecastRunHistory


class ScheduledForecastRunHistoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_from_run(self, run: ForecastRun) -> ScheduledForecastRunHistory:
        history = self.get_by_run_id(run.id)
        if history is None:
            history = ScheduledForecastRunHistory(
                forecast_run_id=run.id,
                operation_status=run.status,
                municipios_tentados=run.total_municipios_processados,
                municipios_inseridos=run.total_municipios_sucesso,
                total_registros_salvos=run.total_registros_salvos,
                started_at=run.started_at,
                finished_at=run.finished_at,
            )
        else:
            history.operation_status = run.status
            history.municipios_tentados = run.total_municipios_processados
            history.municipios_inseridos = run.total_municipios_sucesso
            history.total_registros_salvos = run.total_registros_salvos
            history.started_at = run.started_at
            history.finished_at = run.finished_at
        self.db.add(history)
        self.db.flush()
        return history

    def get_by_run_id(self, run_id: int) -> ScheduledForecastRunHistory | None:
        stmt = select(ScheduledForecastRunHistory).where(
            ScheduledForecastRunHistory.forecast_run_id == run_id
        )
        return self.db.scalar(stmt)
