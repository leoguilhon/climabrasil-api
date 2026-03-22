from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class ForecastRunFailure(TimestampMixin, Base):
    __tablename__ = "forecast_run_failures"
    __table_args__ = (
        UniqueConstraint("run_id", "municipio_id", name="uq_forecast_run_failures_run_municipio"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("forecast_runs.id"), nullable=False, index=True)
    municipio_id: Mapped[int] = mapped_column(ForeignKey("municipios.id"), nullable=False, index=True)
    codigo_ibge: Mapped[str] = mapped_column(String(7), nullable=False, index=True)
    municipio_nome: Mapped[str] = mapped_column(String(120), nullable=False)
    uf: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retry_passes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    transient: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    last_error: Mapped[str] = mapped_column(Text, nullable=False)
    first_failed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_failed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    run = relationship("ForecastRun", back_populates="failures", lazy="joined")
