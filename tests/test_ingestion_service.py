from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.core.exceptions import ProviderError
from app.models.forecast import DailyForecast
from app.models.forecast_run_failure import ForecastRunFailure
from app.models.municipio import Municipio
from app.repositories.forecast_run_failure_repository import ForecastRunFailureRepository
from app.repositories.forecast_run_repository import (
    ForecastRunRepository,
    RUN_STATUS_COMPLETED,
    RUN_STATUS_COMPLETED_ERRORS,
)
from app.repositories.municipio_repository import MunicipioRepository
from app.services.ingestion_service import IngestionService
from app.services.providers.base import ProviderForecastRecord, WeatherProvider
from tests.factories import create_municipio


class SqliteForecastRepository:
    def __init__(self, db_session):
        self.db = db_session

    def upsert_many(self, forecasts_data: list[dict]) -> int:
        for item in forecasts_data:
            existing = self.db.scalar(
                select(DailyForecast).where(
                    DailyForecast.municipio_id == item["municipio_id"],
                    DailyForecast.forecast_date == item["forecast_date"],
                    DailyForecast.source_provider == item["source_provider"],
                )
            )
            if existing:
                existing.run_id = item["run_id"]
                existing.temp_min = item["temp_min"]
                existing.temp_max = item["temp_max"]
                existing.precipitation_sum_mm = item["precipitation_sum_mm"]
                existing.precipitation_probability_max = item["precipitation_probability_max"]
                existing.wind_speed_max = item["wind_speed_max"]
                existing.weather_code = item["weather_code"]
                existing.collected_at = item["collected_at"]
            else:
                self.db.add(DailyForecast(**item))
        self.db.flush()
        return len(forecasts_data)


class ScriptedProvider(WeatherProvider):
    name = "fake-provider"

    def __init__(self, scripts: dict[tuple[float, float], list[object]]) -> None:
        self.scripts = {key: list(value) for key, value in scripts.items()}
        self.call_counts = {key: 0 for key in scripts}

    def fetch_daily_forecast(self, latitude: float, longitude: float, days: int) -> list[ProviderForecastRecord]:
        key = (latitude, longitude)
        self.call_counts[key] += 1
        action = self.scripts[key].pop(0)
        if isinstance(action, Exception):
            raise action
        return action


class FakeSettings:
    ingestion_retry_attempts = 3
    ingestion_retry_backoff_seconds = 0.1


def _record(forecast_date: date, *, weather_code: int | None = None) -> ProviderForecastRecord:
    return ProviderForecastRecord(
        forecast_date=forecast_date,
        temp_min=20.0,
        temp_max=30.0,
        precipitation_sum_mm=2.0,
        precipitation_probability_max=50,
        wind_speed_max=12.0,
        weather_code=weather_code,
        collected_at=datetime.now(timezone.utc),
    )


def test_ingestion_service_persists_run_and_forecasts_without_real_network(db_session) -> None:
    municipio = create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    provider = ScriptedProvider(
        {
            (municipio.latitude, municipio.longitude): [
                [
                    _record(date.today() + timedelta(days=1)),
                    _record(date.today() + timedelta(days=2)),
                ]
            ]
        }
    )
    service = IngestionService(
        db_session,
        provider=provider,
        settings=FakeSettings(),
        sleep_fn=lambda _: None,
        municipio_repository=MunicipioRepository(db_session),
        forecast_repository=SqliteForecastRepository(db_session),
        run_repository=ForecastRunRepository(db_session),
        failure_repository=ForecastRunFailureRepository(db_session),
    )

    result = service.execute(days=2, codigo_ibge=municipio.codigo_ibge)

    saved_forecasts = db_session.scalars(select(DailyForecast).order_by(DailyForecast.forecast_date)).all()
    assert result.municipios_processados == 1
    assert result.municipios_sucesso == 1
    assert result.municipios_falha == 0
    assert result.registros_salvos == 2
    assert result.run.status == RUN_STATUS_COMPLETED
    assert len(saved_forecasts) == 2
    assert [forecast.forecast_date for forecast in saved_forecasts] == [
        date.today() + timedelta(days=1),
        date.today() + timedelta(days=2),
    ]


def test_ingestion_service_records_and_summarizes_failures_with_mocked_provider(db_session) -> None:
    municipio_ok = create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    municipio_fail = create_municipio(
        db_session,
        codigo_ibge="1200401",
        nome="Rio Branco",
        uf="AC",
        latitude=-9.97499,
        longitude=-67.8243,
    )
    provider = ScriptedProvider(
        {
            (municipio_ok.latitude, municipio_ok.longitude): [[_record(date.today() + timedelta(days=1))]],
            (municipio_fail.latitude, municipio_fail.longitude): [
                ProviderError("timeout 1", transient=True),
                ProviderError("timeout 2", transient=True),
                ProviderError("timeout 3", transient=True),
                ProviderError("timeout 4", transient=True),
                ProviderError("timeout 5", transient=True),
                ProviderError("timeout 6", transient=True),
            ],
        }
    )
    service = IngestionService(
        db_session,
        provider=provider,
        settings=FakeSettings(),
        sleep_fn=lambda _: None,
        municipio_repository=MunicipioRepository(db_session),
        forecast_repository=SqliteForecastRepository(db_session),
        run_repository=ForecastRunRepository(db_session),
        failure_repository=ForecastRunFailureRepository(db_session),
    )

    result = service.execute(days=1)

    failures = db_session.scalars(select(ForecastRunFailure)).all()
    assert result.municipios_processados == 2
    assert result.municipios_sucesso == 1
    assert result.municipios_falha == 1
    assert len(result.erros) == 1
    assert result.run.status == RUN_STATUS_COMPLETED_ERRORS
    assert "municipios_falha=1" in result.run.erro
    assert len(failures) == 1
    assert failures[0].codigo_ibge == municipio_fail.codigo_ibge
    assert failures[0].resolved is False
