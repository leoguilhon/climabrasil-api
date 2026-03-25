from app.models.base import Base
from app.models.forecast import DailyForecast
from app.models.forecast_run import ForecastRun
from app.models.forecast_run_failure import ForecastRunFailure
from app.models.municipio import Municipio
from app.models.scheduled_cleanup_history import ScheduledCleanupHistory
from app.models.scheduled_forecast_run_history import ScheduledForecastRunHistory
from app.models.weather_code_legend import WeatherCodeLegend

__all__ = [
    "Base",
    "Municipio",
    "ForecastRun",
    "ForecastRunFailure",
    "DailyForecast",
    "WeatherCodeLegend",
    "ScheduledCleanupHistory",
    "ScheduledForecastRunHistory",
]
