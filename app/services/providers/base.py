from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(slots=True)
class ProviderForecastRecord:
    forecast_date: date
    temp_min: float | None
    temp_max: float | None
    precipitation_sum_mm: float | None
    precipitation_probability_max: int | None
    wind_speed_max: float | None
    weather_code: int | None
    collected_at: datetime


class WeatherProvider(ABC):
    name: str

    @abstractmethod
    def fetch_daily_forecast(self, latitude: float, longitude: float, days: int) -> list[ProviderForecastRecord]:
        raise NotImplementedError
