from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.scheduled_cleanup_history import ScheduledCleanupHistory


class ScheduledCleanupHistoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        *,
        retention_days: int,
        cutoff_date: date,
        registros_candidatos: int,
        min_date_antes: date | None,
        max_date_antes: date | None,
    ) -> ScheduledCleanupHistory:
        history = ScheduledCleanupHistory(
            operation_status="running",
            retention_days=retention_days,
            cutoff_date=cutoff_date,
            registros_candidatos=registros_candidatos,
            registros_removidos=0,
            skipped=False,
            min_date_antes=min_date_antes,
            max_date_antes=max_date_antes,
            min_date_depois=min_date_antes,
            max_date_depois=max_date_antes,
            started_at=datetime.now(timezone.utc),
        )
        self.db.add(history)
        self.db.flush()
        return history

    def finalize(
        self,
        history: ScheduledCleanupHistory,
        *,
        operation_status: str,
        registros_removidos: int,
        skipped: bool,
        min_date_depois: date | None,
        max_date_depois: date | None,
    ) -> ScheduledCleanupHistory:
        history.operation_status = operation_status
        history.registros_removidos = registros_removidos
        history.skipped = skipped
        history.min_date_depois = min_date_depois
        history.max_date_depois = max_date_depois
        history.finished_at = datetime.now(timezone.utc)
        self.db.add(history)
        self.db.flush()
        return history

    def list_recent(self, limit: int = 10) -> list[ScheduledCleanupHistory]:
        stmt = (
            select(ScheduledCleanupHistory)
            .order_by(ScheduledCleanupHistory.started_at.desc())
            .limit(limit)
        )
        return self.db.scalars(stmt).all()
