from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class DailyForecast(TimestampMixin, Base):
    __tablename__ = "daily_forecasts"
    __table_args__ = (
        UniqueConstraint(
            "municipio_id",
            "forecast_date",
            "source_provider",
            name="uq_daily_forecasts_municipio_date_provider",
        ),
        Index("ix_daily_forecasts_forecast_date", "forecast_date"),
        Index("ix_daily_forecasts_municipio_forecast_date", "municipio_id", "forecast_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    municipio_id: Mapped[int] = mapped_column(ForeignKey("municipios.id"), nullable=False)
    run_id: Mapped[int] = mapped_column(ForeignKey("forecast_runs.id"), nullable=False, index=True)
    forecast_date: Mapped[date] = mapped_column(Date, nullable=False)
    temp_min: Mapped[float | None] = mapped_column(Float)
    temp_max: Mapped[float | None] = mapped_column(Float)
    precipitation_sum_mm: Mapped[float | None] = mapped_column(Float)
    precipitation_probability_max: Mapped[int | None] = mapped_column(Integer)
    wind_speed_max: Mapped[float | None] = mapped_column(Float)
    weather_code: Mapped[int | None] = mapped_column(ForeignKey("weather_code_legends.code"))
    source_provider: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    municipio = relationship("Municipio", back_populates="forecasts", lazy="joined")
    run = relationship("ForecastRun", back_populates="forecasts", lazy="joined")
    weather_code_legend = relationship("WeatherCodeLegend", back_populates="forecasts", lazy="joined")
