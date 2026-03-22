from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.forecast_run_failure import ForecastRunFailure


class ForecastRunFailureRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_failure(
        self,
        *,
        run_id: int,
        municipio_id: int,
        codigo_ibge: str,
        municipio_nome: str,
        uf: str,
        attempts: int,
        retry_passes: int,
        transient: bool,
        error_message: str,
    ) -> ForecastRunFailure:
        failure = self.get_by_run_and_municipio(run_id=run_id, municipio_id=municipio_id)
        now = datetime.now(timezone.utc)
        if failure is None:
            failure = ForecastRunFailure(
                run_id=run_id,
                municipio_id=municipio_id,
                codigo_ibge=codigo_ibge,
                municipio_nome=municipio_nome,
                uf=uf,
                attempts=attempts,
                retry_passes=retry_passes,
                transient=transient,
                resolved=False,
                last_error=error_message,
                first_failed_at=now,
                last_failed_at=now,
            )
        else:
            failure.attempts = attempts
            failure.retry_passes = retry_passes
            failure.transient = transient
            failure.resolved = False
            failure.last_error = error_message
            failure.last_failed_at = now
            failure.resolved_at = None
        self.db.add(failure)
        self.db.flush()
        return failure

    def mark_resolved(self, *, run_id: int, municipio_id: int) -> ForecastRunFailure | None:
        failure = self.get_by_run_and_municipio(run_id=run_id, municipio_id=municipio_id)
        if failure is None:
            return None
        failure.resolved = True
        failure.resolved_at = datetime.now(timezone.utc)
        self.db.add(failure)
        self.db.flush()
        return failure

    def get_by_run_and_municipio(self, *, run_id: int, municipio_id: int) -> ForecastRunFailure | None:
        stmt = select(ForecastRunFailure).where(
            ForecastRunFailure.run_id == run_id,
            ForecastRunFailure.municipio_id == municipio_id,
        )
        return self.db.scalar(stmt)
