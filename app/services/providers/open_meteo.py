from datetime import datetime, timezone

import httpx

from app.core.config import get_settings
from app.core.exceptions import ProviderError
from app.services.providers.base import ProviderForecastRecord, WeatherProvider


class OpenMeteoProvider(WeatherProvider):
    name = "open-meteo"

    def __init__(self) -> None:
        self.settings = get_settings()

    def fetch_daily_forecast(self, latitude: float, longitude: float, days: int) -> list[ProviderForecastRecord]:
        endpoint = f"{self.settings.open_meteo_base_url}/forecast"
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": "America/Sao_Paulo",
            "forecast_days": days,
            "daily": ",".join(
                [
                    "temperature_2m_max",
                    "temperature_2m_min",
                    "precipitation_sum",
                    "precipitation_probability_max",
                    "wind_speed_10m_max",
                    "weather_code",
                ]
            ),
        }
        try:
            timeout = httpx.Timeout(
                timeout=self.settings.request_timeout_seconds,
                connect=self.settings.request_connect_timeout_seconds,
                read=self.settings.request_read_timeout_seconds,
            )
            with httpx.Client(timeout=timeout) as client:
                response = client.get(endpoint, params=params)
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"Falha ao consultar provider Open-Meteo por timeout: {exc}",
                transient=True,
            ) from exc
        except httpx.ConnectError as exc:
            raise ProviderError(
                f"Falha ao consultar provider Open-Meteo por conexao: {exc}",
                transient=True,
            ) from exc
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            transient = status_code == 429 or status_code >= 500
            raise ProviderError(
                f"Falha ao consultar provider Open-Meteo: HTTP {status_code}",
                transient=transient,
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"Falha ao consultar provider Open-Meteo: {exc}", transient=True) from exc

        payload = response.json()
        daily = payload.get("daily")
        if not daily:
            raise ProviderError("Provider Open-Meteo retornou payload sem a chave 'daily'.")

        try:
            return [
                ProviderForecastRecord(
                    forecast_date=datetime.strptime(forecast_date, "%Y-%m-%d").date(),
                    temp_min=self._safe_float(daily.get("temperature_2m_min", []), idx),
                    temp_max=self._safe_float(daily.get("temperature_2m_max", []), idx),
                    precipitation_sum_mm=self._safe_float(daily.get("precipitation_sum", []), idx),
                    precipitation_probability_max=self._safe_int(
                        daily.get("precipitation_probability_max", []), idx
                    ),
                    wind_speed_max=self._safe_float(daily.get("wind_speed_10m_max", []), idx),
                    weather_code=self._safe_int(daily.get("weather_code", []), idx),
                    collected_at=datetime.now(timezone.utc),
                )
                for idx, forecast_date in enumerate(daily.get("time", []))
            ]
        except (ValueError, TypeError, IndexError) as exc:
            raise ProviderError(f"Falha ao normalizar resposta do Open-Meteo: {exc}") from exc

    @staticmethod
    def _safe_float(values: list, idx: int) -> float | None:
        value = values[idx] if idx < len(values) else None
        return float(value) if value is not None else None

    @staticmethod
    def _safe_int(values: list, idx: int) -> int | None:
        value = values[idx] if idx < len(values) else None
        return int(value) if value is not None else None
