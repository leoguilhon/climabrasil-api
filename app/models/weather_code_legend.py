from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class WeatherCodeLegend(TimestampMixin, Base):
    __tablename__ = "weather_code_legends"

    code: Mapped[int] = mapped_column(Integer, primary_key=True)
    descricao: Mapped[str] = mapped_column(String(120), nullable=False)

    forecasts = relationship("DailyForecast", back_populates="weather_code_legend", lazy="selectin")
