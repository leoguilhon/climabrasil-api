from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class ForecastRun(Base):
    __tablename__ = "forecast_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    requested_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    target_scope: Mapped[str] = mapped_column(String(30), default="all", nullable=False)
    target_scope_value: Mapped[str | None] = mapped_column(String(120))
    total_municipios_alvo: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_municipios_processados: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_municipios_sucesso: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_municipios_falha: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    progress_percent: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    status_message: Mapped[str | None] = mapped_column(String(255))
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    total_registros_salvos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    erro: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    forecasts = relationship("DailyForecast", back_populates="run", lazy="selectin")
    failures = relationship("ForecastRunFailure", back_populates="run", lazy="selectin")
    scheduled_history = relationship(
        "ScheduledForecastRunHistory",
        back_populates="run",
        lazy="selectin",
        uselist=False,
    )
