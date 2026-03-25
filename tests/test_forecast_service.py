from datetime import timedelta

import pytest

from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundError, ValidationError
from app.repositories.forecast_repository import ForecastRepository
from app.repositories.municipio_repository import MunicipioRepository
from app.services.forecast_service import ForecastService
from tests.factories import (
    create_forecast,
    create_forecast_run,
    create_municipio,
    create_weather_code_legend,
    utc_now,
)


def test_forecast_service_get_forecast_by_ibge_raises_when_municipio_missing(db_session) -> None:
    service = ForecastService(ForecastRepository(db_session), MunicipioRepository(db_session))

    with pytest.raises(ResourceNotFoundError, match="Municipio nao encontrado"):
        service.get_forecast_by_ibge("0000000", days=7)


def test_forecast_service_get_latest_by_ibge_returns_latest_snapshot_only(db_session) -> None:
    municipio = create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    create_weather_code_legend(db_session, code=61, descricao="Chuva fraca")
    older_run = create_forecast_run(db_session)
    latest_run = create_forecast_run(db_session)
    older_collected_at = utc_now().replace(microsecond=0) - timedelta(hours=1)
    latest_collected_at = utc_now().replace(microsecond=0)
    create_forecast(
        db_session,
        municipio=municipio,
        run=older_run,
        collected_at=older_collected_at,
        weather_code=61,
        source_provider="legacy-provider",
    )
    create_forecast(
        db_session,
        municipio=municipio,
        run=latest_run,
        collected_at=latest_collected_at,
        weather_code=61,
    )
    service = ForecastService(ForecastRepository(db_session), MunicipioRepository(db_session))

    records = service.get_latest_by_ibge("3304557", days=7)

    assert len(records) == 1
    assert records[0].run_id == latest_run.id


def test_forecast_service_search_by_city_groups_forecasts_per_municipio(db_session) -> None:
    create_weather_code_legend(db_session, code=61, descricao="Chuva fraca")
    run = create_forecast_run(db_session)
    rio_branco = create_municipio(db_session, codigo_ibge="1200401", nome="Rio Branco", uf="AC")
    rio_janeiro = create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    create_forecast(db_session, municipio=rio_branco, run=run, weather_code=61)
    create_forecast(db_session, municipio=rio_janeiro, run=run, weather_code=61)
    create_forecast(
        db_session,
        municipio=rio_janeiro,
        run=run,
        forecast_date=utc_now().date() + timedelta(days=2),
        weather_code=61,
    )
    service = ForecastService(ForecastRepository(db_session), MunicipioRepository(db_session))

    results = service.search_by_city(nome="Rio", uf=None, days=7)

    assert len(results) == 2
    totals_by_city = {item.municipio.nome: item.total_registros for item in results}
    assert totals_by_city == {"Rio Branco": 1, "Rio de Janeiro": 2}


def test_forecast_service_validates_blank_name_and_invalid_uf(db_session) -> None:
    service = ForecastService(ForecastRepository(db_session), MunicipioRepository(db_session))

    with pytest.raises(ValidationError, match="nome"):
        service.search_by_city(nome="   ", uf=None, days=7)

    with pytest.raises(ValidationError, match="UF invalida"):
        service.list_by_uf("RIO", page=1, page_size=10)


def test_forecast_service_validates_days_against_business_limit(db_session) -> None:
    service = ForecastService(ForecastRepository(db_session), MunicipioRepository(db_session))

    with pytest.raises(ValidationError, match="nao pode ser maior que"):
        service.search_by_city(nome="Rio", uf=None, days=99)


def test_forecast_service_uses_local_today_and_public_14_day_window(db_session, monkeypatch) -> None:
    municipio = create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    run = create_forecast_run(db_session)
    create_weather_code_legend(db_session, code=61, descricao="Chuva fraca")
    monkeypatch.setenv("PUBLIC_FORECAST_DAYS_MAX", "14")
    get_settings.cache_clear()
    monkeypatch.setattr(
        ForecastRepository,
        "_get_local_today",
        staticmethod(lambda: utc_now().date() + timedelta(days=1)),
    )
    create_forecast(
        db_session,
        municipio=municipio,
        run=run,
        forecast_date=utc_now().date(),
        weather_code=61,
    )
    create_forecast(
        db_session,
        municipio=municipio,
        run=run,
        forecast_date=utc_now().date() + timedelta(days=1),
        weather_code=61,
    )
    create_forecast(
        db_session,
        municipio=municipio,
        run=run,
        forecast_date=utc_now().date() + timedelta(days=14),
        weather_code=61,
    )
    create_forecast(
        db_session,
        municipio=municipio,
        run=run,
        forecast_date=utc_now().date() + timedelta(days=15),
        weather_code=61,
    )
    service = ForecastService(ForecastRepository(db_session), MunicipioRepository(db_session))

    try:
        records = service.get_forecast_by_ibge("3304557", days=14)
    finally:
        get_settings.cache_clear()

    assert [record.forecast_date for record in records] == [
        utc_now().date() + timedelta(days=1),
        utc_now().date() + timedelta(days=14),
    ]
