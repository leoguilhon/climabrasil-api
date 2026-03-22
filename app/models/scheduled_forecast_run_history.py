from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class ScheduledForecastRunHistory(TimestampMixin, Base):
    __tablename__ = "scheduled_forecast_run_histories"
    __table_args__ = (
        UniqueConstraint(
            "forecast_run_id",
            name="uq_scheduled_forecast_run_histories_forecast_run_id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    forecast_run_id: Mapped[int] = mapped_column(
        ForeignKey("forecast_runs.id"),
        nullable=False,
        index=True,
    )
    operation_status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    municipios_tentados: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    municipios_inseridos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_registros_salvos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    run = relationship("ForecastRun", back_populates="scheduled_history", lazy="joined")
