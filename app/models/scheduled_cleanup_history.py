from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class ScheduledCleanupHistory(TimestampMixin, Base):
    __tablename__ = "scheduled_cleanup_histories"

    id: Mapped[int] = mapped_column(primary_key=True)
    operation_status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    retention_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cutoff_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    registros_candidatos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    registros_removidos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    min_date_antes: Mapped[date | None] = mapped_column(Date)
    max_date_antes: Mapped[date | None] = mapped_column(Date)
    min_date_depois: Mapped[date | None] = mapped_column(Date)
    max_date_depois: Mapped[date | None] = mapped_column(Date)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
