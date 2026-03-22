from datetime import timedelta

from tests.factories import (
    create_forecast,
    create_forecast_run,
    create_municipio,
    create_weather_code_legend,
    utc_now,
)


def test_healthcheck_returns_service_metadata(client) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "ClimaBrasil API",
        "version": "1.0.0",
        "environment": "development",
    }


def test_list_municipios_returns_paginated_active_items(client, db_session) -> None:
    create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    create_municipio(db_session, codigo_ibge="3550308", nome="Sao Paulo", uf="SP", ativo=False)

    response = client.get("/api/v1/municipios?page=1&page_size=10")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["count"] == 1
    assert payload["total_pages"] == 1
    assert payload["items"][0]["codigo_ibge"] == "3304557"


def test_get_municipio_by_ibge_returns_404_when_missing(client) -> None:
    response = client.get("/api/v1/municipios/0000000")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Municipio nao encontrado para o codigo IBGE informado.",
        "error": "resource_not_found",
    }


def test_search_municipios_returns_empty_list_when_no_match(client, db_session) -> None:
    create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")

    response = client.get("/api/v1/municipios/buscar?nome=Curitiba")

    assert response.status_code == 200
    assert response.json() == []


def test_get_forecast_by_ibge_returns_response_model_with_legend(client, db_session) -> None:
    municipio = create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    run = create_forecast_run(db_session)
    create_weather_code_legend(db_session, code=61, descricao="Chuva fraca")
    create_forecast(db_session, municipio=municipio, run=run, weather_code=61)

    response = client.get("/api/v1/previsoes/3304557?dias=7")

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["municipio"]["codigo_ibge"] == "3304557"
    assert payload[0]["weather_code_legend"] == {"code": 61, "descricao": "Chuva fraca"}


def test_get_latest_forecast_returns_only_latest_snapshot(client, db_session) -> None:
    municipio = create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    create_weather_code_legend(db_session, code=61, descricao="Chuva fraca")
    older_run = create_forecast_run(db_session, status="completed")
    latest_run = create_forecast_run(db_session, status="completed")
    older_collected_at = utc_now() - timedelta(hours=6)
    latest_collected_at = utc_now()
    create_forecast(
        db_session,
        municipio=municipio,
        run=older_run,
        forecast_date=utc_now().date() + timedelta(days=1),
        collected_at=older_collected_at,
        weather_code=61,
        source_provider="legacy-provider",
    )
    create_forecast(
        db_session,
        municipio=municipio,
        run=latest_run,
        forecast_date=utc_now().date() + timedelta(days=1),
        collected_at=latest_collected_at,
        weather_code=61,
    )
    create_forecast(
        db_session,
        municipio=municipio,
        run=latest_run,
        forecast_date=utc_now().date() + timedelta(days=2),
        collected_at=latest_collected_at,
        weather_code=61,
    )

    response = client.get("/api/v1/previsoes/3304557/latest?dias=7")

    assert response.status_code == 200
    payload = response.json()
    assert payload["disponivel"] is True
    assert payload["total_registros"] == 2
    assert payload["source_provider"] == "open-meteo"
    assert payload["forecasts"][0]["forecast_date"] < payload["forecasts"][1]["forecast_date"]
    assert {item["forecast_date"] for item in payload["forecasts"]} == {
        str(utc_now().date() + timedelta(days=1)),
        str(utc_now().date() + timedelta(days=2)),
    }


def test_get_forecast_by_city_groups_records_by_municipio(client, db_session) -> None:
    create_weather_code_legend(db_session, code=61, descricao="Chuva fraca")
    run = create_forecast_run(db_session)
    rio_branco = create_municipio(db_session, codigo_ibge="1200401", nome="Rio Branco", uf="AC")
    rio_janeiro = create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    create_forecast(db_session, municipio=rio_branco, run=run, weather_code=61)
    create_forecast(
        db_session,
        municipio=rio_janeiro,
        run=run,
        forecast_date=utc_now().date() + timedelta(days=1),
        weather_code=61,
    )
    create_forecast(
        db_session,
        municipio=rio_janeiro,
        run=run,
        forecast_date=utc_now().date() + timedelta(days=2),
        weather_code=61,
    )

    response = client.get("/api/v1/previsoes/cidade?nome=Rio&dias=2")

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 2
    totals_by_city = {item["municipio"]["nome"]: item["total_registros"] for item in payload}
    assert totals_by_city == {"Rio Branco": 1, "Rio de Janeiro": 2}


def test_get_forecast_by_uf_returns_paginated_results(client, db_session) -> None:
    create_weather_code_legend(db_session, code=61, descricao="Chuva fraca")
    run = create_forecast_run(db_session)
    rio = create_municipio(db_session, codigo_ibge="3304557", nome="Rio de Janeiro", uf="RJ")
    niteroi = create_municipio(db_session, codigo_ibge="3303302", nome="Niteroi", uf="RJ")
    sao_paulo = create_municipio(db_session, codigo_ibge="3550308", nome="Sao Paulo", uf="SP")
    create_forecast(db_session, municipio=rio, run=run, weather_code=61)
    create_forecast(db_session, municipio=niteroi, run=run, weather_code=61)
    create_forecast(db_session, municipio=sao_paulo, run=run, weather_code=61)

    response = client.get("/api/v1/previsoes/uf/RJ?page=1&page_size=10")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    assert payload["count"] == 2
    assert {item["municipio"]["uf"] for item in payload["items"]} == {"RJ"}


def test_get_forecast_by_uf_rejects_invalid_uf(client) -> None:
    response = client.get("/api/v1/previsoes/uf/RJS")

    assert response.status_code == 400
    assert response.json() == {
        "detail": "UF invalida. Informe a sigla com 2 caracteres.",
        "error": "validation_error",
    }


def test_get_forecast_by_ibge_rejects_days_out_of_limit(client) -> None:
    response = client.get("/api/v1/previsoes/3304557?dias=99")

    assert response.status_code == 422
    payload = response.json()
    assert payload["detail"] == "Parametros invalidos."
    assert payload["error"] == "request_validation_error"
    assert payload["errors"][0]["field"] == "query.dias"
