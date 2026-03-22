from datetime import date, datetime, timezone
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.dependencies import get_forecast_service, get_municipio_service
from app.core.exceptions import ResourceNotFoundError, ValidationError
from app.main import app


def _build_municipio(codigo_ibge: str = "3304557", nome: str = "Rio de Janeiro", uf: str = "RJ"):
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=1,
        codigo_ibge=codigo_ibge,
        nome=nome,
        uf=uf,
        latitude=-22.9068,
        longitude=-43.1729,
        ativo=True,
        created_at=now,
        updated_at=now,
    )


def _build_forecast(codigo_ibge: str = "3304557", nome: str = "Rio de Janeiro", uf: str = "RJ"):
    now = datetime.now(timezone.utc)
    municipio = _build_municipio(codigo_ibge=codigo_ibge, nome=nome, uf=uf)
    return SimpleNamespace(
        id=10,
        municipio_id=municipio.id,
        run_id=5,
        forecast_date=date(2026, 3, 22),
        temp_min=23.0,
        temp_max=29.0,
        precipitation_sum_mm=3.5,
        precipitation_probability_max=65,
        wind_speed_max=18.0,
        weather_code=61,
        source_provider="open-meteo",
        collected_at=now,
        created_at=now,
        updated_at=now,
        municipio=municipio,
        weather_code_legend=SimpleNamespace(code=61, descricao="Chuva fraca"),
    )


class FakeMunicipioService:
    def __init__(self) -> None:
        self.last_search: dict[str, object] | None = None

    def list_municipios(self, page: int, page_size: int):
        return [_build_municipio()], 1

    def search_by_nome(self, nome: str, uf: str | None = None, limit: int = 20):
        self.last_search = {"nome": nome, "uf": uf, "limit": limit}
        return [_build_municipio()]

    def get_by_codigo_ibge(self, codigo_ibge: str):
        if codigo_ibge == "0000000":
            raise ResourceNotFoundError("Municipio nao encontrado para o codigo IBGE informado.")
        return _build_municipio(codigo_ibge=codigo_ibge)


class FakeForecastService:
    def __init__(self) -> None:
        self.last_city_search: dict[str, object] | None = None
        self.municipio_repository = SimpleNamespace(get_by_codigo_ibge=lambda codigo_ibge: _build_municipio(codigo_ibge=codigo_ibge))

    def get_forecast_by_ibge(self, codigo_ibge: str, days: int):
        if codigo_ibge == "0000000":
            raise ResourceNotFoundError("Municipio nao encontrado para o codigo IBGE informado.")
        return [_build_forecast(codigo_ibge=codigo_ibge)]

    def get_latest_by_ibge(self, codigo_ibge: str, days: int):
        if codigo_ibge == "0000000":
            raise ResourceNotFoundError("Municipio nao encontrado para o codigo IBGE informado.")
        return [_build_forecast(codigo_ibge=codigo_ibge)]

    def search_by_city(self, nome: str, uf: str | None, days: int):
        self.last_city_search = {"nome": nome, "uf": uf, "days": days}
        if uf == "XX":
            raise ValidationError("UF invalida. Informe a sigla com 2 caracteres.")
        return [
            SimpleNamespace(
                municipio=_build_municipio(),
                collected_at=datetime.now(timezone.utc),
                source_provider="open-meteo",
                total_registros=1,
                forecasts=[_build_forecast()],
            )
        ]

    def list_by_uf(self, uf: str, page: int, page_size: int):
        if uf == "XXY":
            raise ValidationError("UF invalida. Informe a sigla com 2 caracteres.")
        return [_build_forecast(uf=uf.upper())], 1


client = TestClient(app)


def test_list_municipios_returns_pagination_metadata() -> None:
    app.dependency_overrides[get_municipio_service] = lambda: FakeMunicipioService()
    try:
        response = client.get("/api/v1/municipios?page=1&page_size=20")
    finally:
        app.dependency_overrides.pop(get_municipio_service, None)

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["count"] == 1
    assert payload["total_pages"] == 1
    assert payload["has_next"] is False
    assert payload["has_previous"] is False
    assert payload["items"][0]["codigo_ibge"] == "3304557"


def test_search_municipios_accepts_limit_parameter() -> None:
    service = FakeMunicipioService()
    app.dependency_overrides[get_municipio_service] = lambda: service
    try:
        response = client.get("/api/v1/municipios/buscar?nome=Rio&uf=RJ&limit=10")
    finally:
        app.dependency_overrides.pop(get_municipio_service, None)

    assert response.status_code == 200
    assert response.json()[0]["nome"] == "Rio de Janeiro"
    assert service.last_search == {"nome": "Rio", "uf": "RJ", "limit": 10}


def test_latest_forecast_returns_dashboard_friendly_metadata() -> None:
    app.dependency_overrides[get_forecast_service] = lambda: FakeForecastService()
    try:
        response = client.get("/api/v1/previsoes/3304557/latest?dias=7")
    finally:
        app.dependency_overrides.pop(get_forecast_service, None)

    assert response.status_code == 200
    payload = response.json()
    assert payload["municipio"]["codigo_ibge"] == "3304557"
    assert payload["disponivel"] is True
    assert payload["dias_solicitados"] == 7
    assert payload["total_registros"] == 1
    assert payload["source_provider"] == "open-meteo"


def test_forecast_city_returns_group_metadata() -> None:
    service = FakeForecastService()
    app.dependency_overrides[get_forecast_service] = lambda: service
    try:
        response = client.get("/api/v1/previsoes/cidade?nome=Rio&uf=RJ&dias=7")
    finally:
        app.dependency_overrides.pop(get_forecast_service, None)

    assert response.status_code == 200
    payload = response.json()
    assert payload[0]["municipio"]["nome"] == "Rio de Janeiro"
    assert payload[0]["source_provider"] == "open-meteo"
    assert payload[0]["total_registros"] == 1
    assert service.last_city_search == {"nome": "Rio", "uf": "RJ", "days": 7}


def test_not_found_error_is_standardized() -> None:
    app.dependency_overrides[get_forecast_service] = lambda: FakeForecastService()
    try:
        response = client.get("/api/v1/previsoes/0000000")
    finally:
        app.dependency_overrides.pop(get_forecast_service, None)

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Municipio nao encontrado para o codigo IBGE informado.",
        "error": "resource_not_found",
    }


def test_request_validation_error_is_clear() -> None:
    response = client.get("/api/v1/previsoes/3304557?dias=99")

    assert response.status_code == 422
    payload = response.json()
    assert payload["detail"] == "Parametros invalidos."
    assert payload["error"] == "request_validation_error"
    assert payload["errors"][0]["field"] == "query.dias"
